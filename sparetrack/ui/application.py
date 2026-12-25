import tkinter as tk
from tkinter import ttk, filedialog
import pandas as pd
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import json, os, shutil, time, traceback, logging
from pathlib import Path
from uuid import uuid4
from PIL import Image, ImageTk
from ..config import app_dir, output_path
from ..database import DatabaseManager, ValidationError, normalize
from ..demo import seed_demo
from ..reports import ReportGenerator
from .shared import *

class ApplicationUI:
    def __init__(self, root):
        self.root = root
        self.root.title("SpareTrack | Inventory Management")
        try:
            self.root.state("zoomed")
        except tk.TclError:
            self.root.geometry(f"{min(1440, self.root.winfo_screenwidth()-80)}x{min(900, self.root.winfo_screenheight()-80)}")
        self.root.minsize(min(800, self.root.winfo_screenwidth()-60), min(540, self.root.winfo_screenheight()-80))
        self.auto_round_running = False
        self.last_stock_refresh = datetime.now()
        self.stock_refresh_interval = 30  # วินาที
        
        self.colors = {
            'bg': '#F3F6F3', 'header_bg': '#203F35', 'header_fg': '#FFFFFF',
            'button_bg': '#39765D', 'button_fg': '#FFFFFF', 'button_hover': '#E1EDE5',
            'frame_bg': '#EDF4EF', 'tree_bg': '#FFFFFF', 'tree_selected': '#DCECE2',
            'accent': '#39765D', 'border': '#DCE5DE', 'card_bg': '#FFFFFF',
            'warning': '#A84A35', 'success': '#39765D', 'info': '#41726A',
            'pending': '#A06A27', 'yellow_light': '#FFF3D9', 'red_light': '#FCE7E3',
            'orange_light': '#FBEBD9', 'text': '#20342D', 'muted': '#63766C'
        }

        self.excel_file = str(app_dir() / "inventory_snapshot.xlsx")  # กลับไปใช้ชื่อเดิม
        self.db = DatabaseManager()
        self.current_user = "Demo operator"
        
        self.df = pd.DataFrame()
        self.history_df = pd.DataFrame()
        self.transaction_df = pd.DataFrame()
        self.order_status = {}
        
        self.data_source = "กำลังโหลด..."
        
        self.image_folder = str(app_dir() / "part_images")
        if not os.path.exists(self.image_folder):
            os.makedirs(self.image_folder)
        self.part_images = {}
        
        self.view_window = None
        self.view_images = []
        self.current_image_index = 0
        self.view_label = None
        self.view_image_tk = None
        
        self.auto_refresh_id = None
        self.refresh_interval = 15000
        
        self.fig = None
        self.canvas = None
        self.left_panel = None
        self.ax1 = None
        self.ax2 = self.ax3 = self.ax4 = None
        
        self.metric_cards = {}
        self.barcode_buffer = ""
        self.barcode_timer = None
        
        self.entries = {}
        self.form_mode = "add"
        self.editing_item = None
        self.filter_type_combo = None
        self.filter_brand_combo = None
        self.filter_item_combo = None
        self.filter_machine_combo = None
        
        self.auto_round_id = None
        self.auto_round_setting = None
        self.auto_round_target = None
        
        try:
            if os.path.exists((app_dir() / "auto_round_setting.json")):
                with open((app_dir() / "auto_round_setting.json"), 'r', encoding='utf-8') as f:
                    setting = json.load(f)
                    if setting.get('enabled', False):
                        self.auto_round_setting = setting
                        print("✅ โหลดการตั้งค่าตัดรอบอัตโนมัติสำเร็จ")
        except Exception as e:
            print(f"⚠️ ไม่สามารถโหลดการตั้งค่าตัดรอบอัตโนมัติ: {e}")

        
        self.filter_type_var = tk.StringVar(value='ทั้งหมด')
        self.filter_brand_var = tk.StringVar(value='ทั้งหมด')
        self.filter_item_var = tk.StringVar(value='ทั้งหมด')
        self.search_var = tk.StringVar()
        self.selected_item_var = tk.StringVar()
        self.withdraw_price_var = tk.StringVar()
        
        self.filtered_df = None
        
        self.withdraw_item_combo = None
        self.withdraw_quantity_entry = None
        self.withdraw_reason_entry = None
        self.withdraw_user_entry = None
        self.detail_text = None
        self.tree1 = None
        self.tree2 = None
        self.tree3 = None
        
        self.tree_activity = None
        self.urgent_tree = None
        
        self.total_btn = self.normal_btn = self.low_btn = self.out_btn = None
        
        self.source_label = None
        self.count_label = None
        
        self.init_database_from_excel()
        self.load_images_info()
        self.setup_styles()
        self.create_header()
        self.create_notebook()
        
        self.start_auto_refresh()
        if self.auto_round_setting:
            self.start_auto_round_timer(self.auto_round_setting)
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)


    def load_data(self):
            try:
                self.df = self.db.get_all_parts()
                print(f"📊 โหลดข้อมูลจาก SQLite: {len(self.df)} รายการ")
                
                self.history_df = self.db.get_history(100)
                print(f"📋 โหลดประวัติ: {len(self.history_df)} รายการ")
                
                self.transaction_df = self.db.get_transactions()
                print(f"💰 โหลดธุรกรรม: {len(self.transaction_df)} รายการ")
                
                if not self.df.empty:
                    int_cols = [
                        'balance', 'min_stock', 'max_stock', 'total_usage', 'has_spare',
                        'machine_01', 'machine_02', 'machine_03', 'machine_04', 'machine_05', 'machine_06',
                        'machine_07', 'machine_08', 'machine_09', 'machine_10', 'machine_11', 'machine_12',
                        'machine_13', 'machine_14', 'machine_15', 'machine_16'
                    ]
                    
                    float_cols = [
                        'price_1_supplier_1', 'price_1_supplier_2', 'price_1_supplier_3', 'price_1_supplier_4',
                        'price_2_supplier_1', 'price_2_supplier_2', 'price_2_supplier_3', 'price_2_supplier_4',
                        'repair_supplier_1', 'repair_supplier_2', 'repair_supplier_3', 'repair_supplier_4'
                    ]
                    
                    exist_int_cols = list(set(int_cols).intersection(self.df.columns))
                    exist_float_cols = list(set(float_cols).intersection(self.df.columns))
                    
                    if exist_int_cols:
                        self.df[exist_int_cols] = self.df[exist_int_cols].apply(pd.to_numeric, errors='coerce').fillna(0).astype(int)
                    if exist_float_cols:
                        self.df[exist_float_cols] = self.df[exist_float_cols].apply(pd.to_numeric, errors='coerce').fillna(0.0).astype(float)

                if hasattr(self, 'count_label') and self.count_label:
                    self.count_label.config(text=f"จำนวนสินค้า: {len(self.df)} รายการ")
                    
                if hasattr(self, 'source_label') and self.source_label:
                    if not getattr(self, 'data_source', None) or self.data_source == "กำลังโหลด...":
                        self.data_source = "SQLite"
                    self.source_label.config(text=f"Portfolio demo · Local SQLite")
                    
            except Exception as e:
                print(f"❌ Error loading data: {e}")
                traceback.print_exc()


    def add_history(self, item_no, sub_component, action, details=""):
        now = datetime.now()
        history_data = {
            'item_no': item_no,
            'sub_component': sub_component,
            'action': action,
            'operator': self.current_user,
            'date': now.strftime('%Y-%m-%d'),
            'time': now.strftime('%H:%M:%S'),
            'detail': details
        }
        self.db.add_history(history_data)




    def load_images_info(self):
        try:
            info_file = os.path.join(self.image_folder, "images_info.json")
            if os.path.exists(info_file):
                with open(info_file, 'r', encoding='utf-8') as f:
                    raw = json.load(f)
                    base = Path(self.image_folder).resolve()
                    self.part_images = {str(k): [str(Path(v).resolve()) for v in paths if Path(v).resolve().parent == base] for k, paths in raw.items() if isinstance(paths, list)}
            else:
                self.part_images = {}
        except:
            self.part_images = {}


    def save_images_info(self):
        try:
            info_file = os.path.join(self.image_folder, "images_info.json")
            temp = Path(info_file).with_suffix('.tmp')
            temp.write_text(json.dumps(self.part_images, ensure_ascii=False, indent=2), encoding='utf-8')
            os.replace(temp, info_file)
        except:
            pass




    def toggle_auto_refresh(self):
        current = self.refresh_toggle_var.get()
        self.refresh_toggle_var.set(not current)
        if self.refresh_toggle_var.get():
            self.refresh_toggle_btn.config(text="Auto refresh: ON")
            self.start_auto_refresh()
        else:
            self.refresh_toggle_btn.config(text="Auto refresh: OFF")
            self.stop_auto_refresh()


    def start_auto_refresh(self):
        if self.auto_refresh_id:
            self.root.after_cancel(self.auto_refresh_id)
            self.auto_refresh_id = None
        if self.refresh_toggle_var.get():
            self.auto_refresh()
            self.auto_refresh_id = self.root.after(self.refresh_interval, self.start_auto_refresh)


    def stop_auto_refresh(self):
        if self.auto_refresh_id:
            self.root.after_cancel(self.auto_refresh_id)
            self.auto_refresh_id = None


    def start_auto_round_timer(self, setting):
        """เริ่ม timer ตัดรอบ โดยตรวจสอบทุก 60 วินาที"""
        self.stop_auto_round_timer()
        self.auto_round_setting = setting
        self._check_round_time()   # ตรวจสอบครั้งแรก


    def auto_refresh(self):
        if not self.refresh_toggle_var.get():
            return
        try:
            self.load_data()
            self.refresh_all()
        except Exception as e:
            print(f"Auto Refresh error: {e}")


    def refresh_all(self):
        print(f"🔄 Refresh All - จำนวนข้อมูล: {len(self.df)}")
        self.load_filter_options()
        self.apply_search_filter(silent=True)
        if getattr(self, "tree3", None):
            self.load_stock_filter_options()
            self.apply_stock_search_filter(silent=True)
            self.update_stock_summary()
        self.refresh_tree2()
        self.update_dashboard()
        if not self.df.empty:
            try:
                if hasattr(self, 'filter_item_combo') and self.filter_item_combo:
                    values = ['ทั้งหมด'] + sorted(self.df['item_no'].unique().tolist())
                    self.filter_item_combo['values'] = values
                    if self.filter_item_var.get() not in values:
                        self.filter_item_var.set('ทั้งหมด')
                        
                if hasattr(self, 'filter_type_combo') and self.filter_type_combo:
                    values = ['ทั้งหมด'] + sorted(self.df['sub_component'].unique().tolist())
                    self.filter_type_combo['values'] = values
                    if self.filter_type_var.get() not in values:
                        self.filter_type_var.set('ทั้งหมด')
                        
                if hasattr(self, 'filter_brand_combo') and self.filter_brand_combo:
                    values = ['ทั้งหมด'] + sorted(self.df['brand'].unique().tolist())
                    self.filter_brand_combo['values'] = values
                    if self.filter_brand_var.get() not in values:
                        self.filter_brand_var.set('ทั้งหมด')
                        
                if hasattr(self, 'withdraw_item_combo') and self.withdraw_item_combo:
                    current_value = self.withdraw_item_var.get() if hasattr(self, 'withdraw_item_var') else ""
                    self.withdraw_item_combo['values'] = self.df['item_no'].tolist()
                    if current_value and current_value in self.df['item_no'].tolist():
                        self.withdraw_item_var.set(current_value)
            except Exception as e:
                print(f"⚠️ Error in refresh_all: {e}")



    def init_database_from_excel(self):
        seed_demo(self.db)
        self.data_source = "SQLite • local portfolio edition"
        self.load_data()

    def sync_to_excel(self):
        success, msg = self.db.export_to_excel(self.excel_file)
        if not success:
            messagebox.showwarning("Excel snapshot", "SQLite changes are saved. Excel export failed: " + msg, master=self._inventory_dialog_parent())
        return success

    def save_to_excel(self):
        self.export_to_excel()

    def on_closing(self):
        self.stop_auto_refresh()
        self.stop_auto_round_timer()
        if messagebox.askyesno("Export", "Save an Excel snapshot before closing?", master=self.root):
            self.sync_to_excel()
        self.root.destroy()

