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

class InventoryUI:
    def _inventory_dialog_parent(self):
        editor=getattr(self,"editor_window",None)
        if editor is not None and editor.winfo_exists() and editor.state()!="withdrawn":
            return editor
        return self.root



    def copy_description(self):
        """คัดลอกข้อความในกล่อง Descriptions ไปยังคลิปบอร์ด"""
        text = self.desc_entry.get().strip()
        if text:
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(text)
                self.root.update()
                messagebox.showinfo("สำเร็จ", f"คัดลอก Descriptions เรียบร้อย:\n{text[:50]}{'...' if len(text) > 50 else ''}", master=self._inventory_dialog_parent())
            except Exception as e:
                messagebox.showerror("Error", f"ไม่สามารถคัดลอกข้อความได้: {str(e)}", master=self._inventory_dialog_parent())
        else:
            messagebox.showwarning("Warning", "ไม่มีข้อความให้คัดลอก", master=self._inventory_dialog_parent())


    def load_filter_options(self):
        """โหลดตัวเลือกตัวกรอง"""
        if hasattr(self, 'filter_item_combo') and self.filter_item_combo:
            if not self.df.empty:
                values = ['ทั้งหมด'] + sorted(self.df['item_no'].dropna().unique().tolist())
                self.filter_item_combo['values'] = values
                if self.filter_item_var.get() not in values:
                    self.filter_item_var.set('ทั้งหมด')
        
        if hasattr(self, 'filter_type_combo') and self.filter_type_combo:
            if not self.df.empty:
                values = ['ทั้งหมด'] + sorted(self.df['sub_component'].dropna().unique().tolist())
                self.filter_type_combo['values'] = values
                if self.filter_type_var.get() not in values:
                    self.filter_type_var.set('ทั้งหมด')
        
        if hasattr(self, 'filter_brand_combo') and self.filter_brand_combo:
            if not self.df.empty:
                values = ['ทั้งหมด'] + sorted(self.df['brand'].dropna().unique().tolist())
                self.filter_brand_combo['values'] = values
                if self.filter_brand_var.get() not in values:
                    self.filter_brand_var.set('ทั้งหมด')


    def apply_search_filter(self, silent=False):
        """ใช้ตัวกรองและค้นหา"""
        filtered_df = self.df.copy()
        if filtered_df.empty:
            self.filtered_df = filtered_df
            self.refresh_tree1(filtered_df)
            return
        
        filter_item = self.filter_item_var.get()
        if filter_item != 'ทั้งหมด':
            filtered_df = filtered_df[filtered_df['item_no'] == filter_item]
        
        filter_type = self.filter_type_var.get()
        if filter_type != 'ทั้งหมด':
            filtered_df = filtered_df[filtered_df['sub_component'] == filter_type]
        
        filter_brand = self.filter_brand_var.get()
        if filter_brand != 'ทั้งหมด':
            filtered_df = filtered_df[filtered_df['brand'].str.lower() == filter_brand.lower()]
        
        keyword = self.search_var.get().strip()
        if keyword:
            mask = filtered_df['descriptions'].astype(str).str.contains(keyword, case=False, na=False, regex=False)
            filtered_df = filtered_df[mask]
            if filtered_df.empty and not silent:
                messagebox.showinfo("ผลการค้นหา", "ไม่พบสินค้าที่ค้นหา", master=self._inventory_dialog_parent())
        
        if not filtered_df.empty:
            int_cols = ['machine_01', 'machine_02', 'machine_03', 'machine_04', 'machine_05', 'machine_06',
                        'machine_07', 'machine_08', 'machine_09', 'machine_10', 'machine_11', 'machine_12',
                        'machine_13', 'machine_14', 'machine_15', 'machine_16', 'total_usage', 'has_spare',
                        'min_stock', 'max_stock', 'balance']
            float_cols = ['price_1_supplier_1', 'price_1_supplier_2', 'price_1_supplier_3', 'price_1_supplier_4',
                        'price_2_supplier_1', 'price_2_supplier_2', 'price_2_supplier_3', 'price_2_supplier_4',
                        'repair_supplier_1', 'repair_supplier_2', 'repair_supplier_3', 'repair_supplier_4']
            
            for col in int_cols:
                if col in filtered_df.columns:
                    filtered_df[col] = pd.to_numeric(filtered_df[col], errors='coerce').fillna(0).astype(int)
            for col in float_cols:
                if col in filtered_df.columns:
                    filtered_df[col] = pd.to_numeric(filtered_df[col], errors='coerce').fillna(0.0).astype(float)
        
        self.filtered_df = filtered_df
        self.refresh_tree1(filtered_df)


    def reset_search_filter(self):
        """รีเซ็ตตัวกรอง"""
        self.filter_item_var.set('ทั้งหมด')
        self.filter_type_var.set('ทั้งหมด')
        self.filter_brand_var.set('ทั้งหมด')
        self.search_var.set("")
        self.filtered_df = None
        self.refresh_tree1(self.df)


    def refresh_tree1(self, data=None):
            if not hasattr(self, 'tree1') or not self.tree1:
                return
            selection = self.tree1.selection()
            for item in self.tree1.get_children():
                self.tree1.delete(item)
            
            if data is None:
                if self.filtered_df is not None:
                    data = self.filtered_df
                else:
                    data = self.df
            
            if data.empty:
                values = [''] * len(self.tree1['columns'])
                self.tree1.insert('', 'end', values=values, tags=('empty',))
                self.tree1.tag_configure('empty', background='#FFF3D9')
                return
            
            data = data.copy()
            
            numeric_cols = ['machine_01', 'machine_02', 'machine_03', 'machine_04', 'machine_05', 'machine_06',
                            'machine_07', 'machine_08', 'machine_09', 'machine_10', 'machine_11', 'machine_12',
                            'machine_13', 'machine_14', 'machine_15', 'machine_16', 'total_usage', 'has_spare',
                            'min_stock', 'max_stock', 'balance']
            
            price_cols = ['price_1_supplier_1', 'price_1_supplier_2', 'price_1_supplier_3', 'price_1_supplier_4',
                        'price_2_supplier_1', 'price_2_supplier_2', 'price_2_supplier_3', 'price_2_supplier_4',
                        'repair_supplier_1', 'repair_supplier_2', 'repair_supplier_3', 'repair_supplier_4']
            
            columns = self.tree1['columns']
            
            for idx, row in data.iterrows():
                values = []
                for col in columns:
                    val = row.get(col, '')
                    
                    val_str = str(val).strip().lower()
                    if pd.isna(val) or val_str in ['nan', 'none', 'null', '<na>', '-', '']:
                        if col in numeric_cols:
                            val = 0
                        elif col in price_cols:
                            val = 0.0
                        else:
                            val = ''
                    else:
                        if col in numeric_cols:
                            try:
                                val = int(float(str(val).replace(',', '')))
                            except:
                                val = 0
                        elif col in price_cols:
                            try:
                                val = float(str(val).replace(',', ''))
                            except:
                                val = 0.0
                        else:
                            val = str(val).strip()

                    values.append(val)
                
                try:
                    stock = int(values[columns.index('balance')]) if 'balance' in columns else 0
                except:
                    stock = 0
                try:
                    min_stock = int(values[columns.index('min_stock')]) if 'min_stock' in columns else 0
                except:
                    min_stock = 0
                try:
                    max_stock = int(values[columns.index('max_stock')]) if 'max_stock' in columns else 0
                except:
                    max_stock = 0

                if stock <= 0:
                    tag = 'out_of_stock'
                elif stock < min_stock:
                    tag = 'low_stock'
                elif max_stock > 0 and stock > max_stock:
                    tag = 'over_stock'
                else:
                    tag = 'even' if idx % 2 == 0 else 'odd'

                self.tree1.insert('', 'end', iid='sku:'+str(row['item_no']), values=values, tags=(tag,))
            
            self.tree1.tag_configure('even', background='#F5F8F6')
            self.tree1.tag_configure('odd', background='#FFFFFF')
            self.tree1.tag_configure('low_stock', background='#FFF3D9')
            self.tree1.tag_configure('out_of_stock', background='#FCE7E3')
            self.tree1.tag_configure('over_stock', background='#E8EFF5')
            if selection and self.tree1.exists(selection[0]):
                self.tree1.selection_set(selection[0])
                self.tree1.focus(selection[0])


    def add_image(self):

        item_no = self.entries['item_no'].get().strip().upper().upper()

        if not self.db.get_part_by_item(item_no):

            messagebox.showwarning("Warning", "กรุณากรอกรหัสสินค้าก่อนเพิ่มรูปภาพ", master=self._inventory_dialog_parent())

            return

        file_paths = filedialog.askopenfilenames(parent=self._inventory_dialog_parent(),title="เลือกไฟล์รูปภาพ", filetypes=[("Image files", "*.jpg *.jpeg *.png *.gif *.bmp")])

        if file_paths:

            if item_no not in self.part_images:

                self.part_images[item_no] = []

            for file_path in file_paths:

                try:

                    with Image.open(file_path) as check:
                        check.verify()
                    filename = os.path.basename(file_path)

                    dest_path = os.path.join(self.image_folder, f"{item_no}_{uuid4().hex}_{filename}")

                    shutil.copy2(file_path, dest_path)

                    self.part_images[item_no].append(dest_path)

                except Exception as e:

                    messagebox.showerror("Error", f"ไม่สามารถบันทึกรูปได้: {str(e)}", master=self._inventory_dialog_parent())

            self.save_images_info()

            self.update_image_listbox(item_no)

            self.add_history(item_no, "", "เพิ่มรูปภาพ", f"เพิ่มรูปภาพ {len(file_paths)} รูป")

            messagebox.showinfo("สำเร็จ", f"เพิ่มรูปภาพ {len(file_paths)} รูป เรียบร้อยแล้ว", master=self._inventory_dialog_parent())


    def delete_selected_image(self):

        item_no = self.entries['item_no'].get().strip().upper()

        if not item_no:

            messagebox.showwarning("Warning", "กรุณากรอกรหัสสินค้า", master=self._inventory_dialog_parent())

            return

        selection = self.image_listbox.curselection()

        if not selection:

            messagebox.showwarning("Warning", "กรุณาเลือกรูปที่ต้องการลบ", master=self._inventory_dialog_parent())

            return

        if messagebox.askyesno("ยืนยัน", "คุณต้องการลบรูปภาพนี้ใช่หรือไม่?", master=self._inventory_dialog_parent()):

            idx = selection[0]

            if item_no in self.part_images and idx < len(self.part_images[item_no]):

                img_path = self.part_images[item_no][idx]

                try:

                    if os.path.exists(img_path):

                        os.remove(img_path)

                except:

                    pass

                self.part_images[item_no].pop(idx)

                if not self.part_images[item_no]:

                    del self.part_images[item_no]

                self.save_images_info()

                self.update_image_listbox(item_no)

                self.add_history(item_no, "", "ลบรูปภาพ", "ลบรูปภาพ 1 รูป")

                messagebox.showinfo("สำเร็จ", "ลบรูปภาพเรียบร้อยแล้ว", master=self._inventory_dialog_parent())


    def view_image_slider(self, start_index=0):
        item_no = self.entries['item_no'].get().strip().upper()
        if not item_no or item_no not in self.part_images or not self.part_images[item_no]:
            messagebox.showwarning("Warning", "ไม่มีรูปภาพสำหรับสินค้ารหัสนี้", master=self._inventory_dialog_parent())
            return
        if self.view_window and self.view_window.winfo_exists():
            self.view_window.destroy()
        self.view_images = self.part_images[item_no]
        self.current_image_index = start_index
        self.view_window = tk.Toplevel(self._inventory_dialog_parent())
        self.view_window.transient(self._inventory_dialog_parent())
        self.view_window.protocol("WM_DELETE_WINDOW",self.close_view_window)
        self.view_window.title(f"ดูรูปภาพ - {item_no}")
        self.view_window.configure(bg='black')
        try:
            self.view_window.state('zoomed')
        except tk.TclError:
            self.view_window.geometry('1000x700')
        main_frame = ttk.Frame(self.view_window, style='TFrame')
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)
        image_frame = ttk.Frame(main_frame, style='TFrame')
        image_frame.pack(fill='both', expand=True)
        self.view_label = ttk.Label(image_frame, background='white')
        self.view_label.pack(expand=True)
        control_frame = ttk.Frame(main_frame, style='TFrame')
        control_frame.pack(fill='x', pady=10)
        
        ttk.Button(control_frame, text="◀ ก่อนหน้า", command=self.prev_image, style='TButton').pack(side='left', padx=10)
        self.position_label = ttk.Label(control_frame, text=f"1/{len(self.view_images)}", font=THAI_FONT_BOLD)
        self.position_label.pack(side='left', expand=True)
        ttk.Button(control_frame, text="ถัดไป ▶", command=self.next_image, style='TButton').pack(side='right', padx=10)
        
        ttk.Button(control_frame, text="🗑️ ลบรูปนี้", command=self.delete_current_view_image, style='TButton').pack(side='right', padx=10)
        
        ttk.Button(main_frame, text="❌ ปิด", command=self.close_view_window, style='TButton').pack(pady=5)
        self.view_window.bind('<Left>', lambda e: self.prev_image())
        self.view_window.bind('<Right>', lambda e: self.next_image())
        self.view_window.bind('<Escape>', lambda e: self.close_view_window())
        self.view_window.bind('<Configure>', lambda e: self.display_current_image() if e.widget is self.view_window else None)
        self.view_window.update_idletasks()
        self.view_window.grab_set()
        self.display_current_image()


    def delete_current_view_image(self):
        """ลบรูปที่กำลังดูอยู่"""
        if not self.view_images or not self.view_window:
            return
        if messagebox.askyesno("ยืนยัน", "คุณต้องการลบรูปภาพนี้ใช่หรือไม่?", master=self.view_window):
            img_path = self.view_images[self.current_image_index]
            try:
                if os.path.exists(img_path):
                    os.remove(img_path)
            except:
                pass
            
            item_no = self.entries['item_no'].get().strip().upper()
            if item_no in self.part_images:
                self.part_images[item_no].pop(self.current_image_index)
                if not self.part_images[item_no]:
                    del self.part_images[item_no]
                self.save_images_info()
                self.update_image_listbox(item_no)
                self.add_history(item_no, "", "ลบรูปภาพ", "ลบรูปภาพ 1 รูป")
            
            self.view_images = self.part_images.get(item_no, [])
            if self.view_images:
                if self.current_image_index >= len(self.view_images):
                    self.current_image_index = len(self.view_images) - 1
                self.display_current_image()
                self.position_label.config(text=f"รูปที่ {self.current_image_index + 1} จาก {len(self.view_images)}")
            else:
                self.close_view_window()
                messagebox.showinfo("สำเร็จ", "ลบรูปภาพเรียบร้อยแล้ว", master=self._inventory_dialog_parent())


    def display_current_image(self):

        if not self.view_images or not self.view_window:

            return

        try:

            img_path = self.view_images[self.current_image_index]

            original_img = Image.open(img_path)

            self.view_window.update_idletasks()

            win_width = self.view_window.winfo_width()

            win_height = self.view_window.winfo_height()

            target_width = win_width - 40

            target_height = win_height - 120

            if target_width > 0 and target_height > 0:

                img_w, img_h = original_img.size

                ratio = min(target_width / img_w, target_height / img_h)

                new_size = (int(img_w * ratio), int(img_h * ratio))

                img = original_img.resize(new_size, Image.Resampling.LANCZOS)

                self.view_image_tk = ImageTk.PhotoImage(img)

                self.view_label.configure(image=self.view_image_tk)

                self.view_label.image = self.view_image_tk

            self.position_label.config(text=f"รูปที่ {self.current_image_index + 1} จาก {len(self.view_images)}")

        except Exception as e:

            print(f"Error loading image: {e}")


    def next_image(self):

        if self.view_images:

            self.current_image_index = (self.current_image_index + 1) % len(self.view_images)

            self.display_current_image()


    def prev_image(self):

        if self.view_images:

            self.current_image_index = (self.current_image_index - 1) % len(self.view_images)

            self.display_current_image()


    def close_view_window(self):

        if self.view_window and self.view_window.winfo_exists():

            self.view_window.destroy()

            self.view_window = None

            self.view_images = []

            self.current_image_index = 0

            self.view_label = None

            self.view_image_tk = None
            editor=getattr(self,"editor_window",None)
            if editor is not None and editor.winfo_exists() and editor.state()!="withdrawn":editor.grab_set()


    def update_image_listbox(self, item_no):
        self.image_listbox.delete(0, tk.END)
        if item_no in self.part_images and self.part_images[item_no]:
            for img_path in self.part_images[item_no]:
                self.image_listbox.insert(tk.END, os.path.basename(img_path))

        else:
            self.image_listbox.insert(0, "ไม่มีรูปภาพ")


    def on_tree_select(self, event):
        selected = self.tree1.selection()
        if not selected:
            return
        values = self.tree1.item(selected[0])["values"]
        if not values or not values[0]:
            return
        row = self.db.get_part_by_item(selected[0][4:]) if selected[0].startswith("sku:") else None
        if not row:
            return
        if self.form_mode == "edit" and self.editing_item == row["item_no"]:
            return  # Keep unsaved edits through automatic refresh.
        for field, entry in self.entries.items():
            entry.delete(0, tk.END)
            entry.insert(0, str(row.get(field, "")))
        self.editing_item = row["item_no"]
        self.editing_balance = row["balance"]
        self.update_image_listbox(self.editing_item)
        self.form_mode = "edit"
        if hasattr(self,"edit_title"): self.edit_title.configure(text=f"Part editor · {self.editing_item}")
        self.btn_update.config(state="normal")
        if hasattr(self,"btn_add"):self.btn_add.config(state="disabled")
        self.btn_cancel_edit.config(state="normal")


    def get_form_data(self):
        try:
            return normalize({key: entry.get() for key, entry in self.entries.items()})
        except ValidationError as e:
            messagebox.showerror("Validation", str(e), master=self._inventory_dialog_parent())
            return None

    def clear_form(self):

        for entry in self.entries.values():

            entry.delete(0, tk.END)

        self.image_listbox.delete(0, tk.END)


    def cancel_edit(self):
        """ยกเลิกการแก้ไขและเคลียร์ฟอร์ม"""
        self.form_mode = "add"
        if hasattr(self,"edit_title"): self.edit_title.configure(text="Part editor · New")
        self.editing_item = None
        self.clear_form()
        self.btn_update.config(state='disabled')
        if hasattr(self,"btn_add"):self.btn_add.config(state='normal')
        self.btn_cancel_edit.config(state='disabled')
        for item in self.tree1.selection():
            self.tree1.selection_remove(item)


    def add_item_from_form(self):
        data = self.get_form_data()
        if not data:
            return
        
        if data['item_no'] in self.df['item_no'].values:
            messagebox.showerror("Error", f"มีรหัส {data['item_no']} อยู่ในระบบแล้ว", master=self._inventory_dialog_parent())
            return
        
        if data['balance'] < data['min_stock']:
            messagebox.showwarning("คำเตือน", f"จำนวนคงเหลือ ({data['balance']}) ต่ำกว่าค่า Min ({data['min_stock']}) กรุณาสั่งซื้อเพิ่ม!", master=self._inventory_dialog_parent())
        
        now = datetime.now()
        data['created_by'] = self.current_user
        data['created_date'] = now.strftime('%Y-%m-%d')
        data['created_time'] = now.strftime('%H:%M:%S')
        
        if self.db.add_part(data):
            self.load_data()
            self.refresh_all()
            self.check_stock()          # ✅ เพิ่มบรรทัดนี้
            self.clear_form()
            self.cancel_edit()
            self.sync_to_excel()
            messagebox.showinfo("สำเร็จ", f"เพิ่มสินค้า {data['item_no']} เรียบร้อยแล้ว", master=self._inventory_dialog_parent())
        else:
            messagebox.showerror("Error", self.db.last_error, master=self._inventory_dialog_parent())


    def update_item_from_form(self):
        if self.form_mode != "edit" or not self.editing_item:
            messagebox.showwarning("Warning", "กรุณาเลือกรายการที่ต้องการแก้ไขก่อน", master=self._inventory_dialog_parent())
            return
        
        data = self.get_form_data()
        if not data:
            return
        
        if data['item_no'] != self.editing_item and data['item_no'] in self.df['item_no'].values:
            messagebox.showerror("Error", f"มีรหัส {data['item_no']} อยู่ในระบบแล้ว", master=self._inventory_dialog_parent())
            return
        
        if data['balance'] < data['min_stock']:
            messagebox.showwarning("คำเตือน", f"จำนวนคงเหลือ ({data['balance']}) ต่ำกว่าค่า Min ({data['min_stock']}) กรุณาสั่งซื้อเพิ่ม!", master=self._inventory_dialog_parent())
        
        now = datetime.now()
        data['created_by'] = self.current_user
        data['created_date'] = now.strftime('%Y-%m-%d')
        data['created_time'] = now.strftime('%H:%M:%S')
        
        if self.db.update_part(self.editing_item, data, self.editing_balance):
            if data['item_no'] != self.editing_item and self.editing_item in self.part_images:
                self.part_images[data['item_no']] = self.part_images.pop(self.editing_item)
                self.save_images_info()
            
            self.load_data()
            self.refresh_all()
            self.check_stock()          # ✅ เพิ่มบรรทัดนี้
            self.clear_form()
            self.cancel_edit()
            self.sync_to_excel()
            messagebox.showinfo("สำเร็จ", f"แก้ไขสินค้า {data['item_no']} เรียบร้อยแล้ว", master=self._inventory_dialog_parent())
        else:
            messagebox.showerror("Error", self.db.last_error, master=self._inventory_dialog_parent())


    def delete_item(self):
        selected = self.tree1.selection()
        if len(selected) != 1:
            return
        sku = selected[0][4:] if selected[0].startswith("sku:") else ""
        if sku and messagebox.askyesno("Confirm", f"Delete {sku}?", master=self._inventory_dialog_parent()):
            if not self.db.delete_part(sku):
                messagebox.showerror("Error", self.db.last_error, master=self._inventory_dialog_parent())
                return
            for path in self.part_images.pop(sku, []):
                Path(path).unlink(missing_ok=True)
            self.save_images_info()
            self.load_data()
            self.cancel_edit()
            self.refresh_all()
            self.sync_to_excel()

    def import_excel(self):
        path = filedialog.askopenfilename(title="Import inventory", filetypes=[("Excel", "*.xlsx *.xls")])
        if not path:
            return
        try:
            from ..excel import read_import
            df = read_import(path)
            if not messagebox.askyesno("Import preview", f"{len(df)} rows. Matching SKUs will be updated; remaining parts are kept. Imported balances may replace current balances. A database backup is created. Continue?", master=self._inventory_dialog_parent()):
                return
            if not self.db.import_dataframe(df):
                raise ValidationError(self.db.last_error)
            self.load_data()
            self.cancel_edit()
            self.refresh_all()
            self.sync_to_excel()
            messagebox.showinfo("Import", "Import completed.", master=self._inventory_dialog_parent())
        except Exception as e:
            messagebox.showerror("Import failed", str(e), master=self._inventory_dialog_parent())

    def export_to_excel(self):
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")])
        if path:
            success, msg = self.db.export_to_excel(path)
            (messagebox.showinfo if success else messagebox.showerror)("Export", path if success else msg, master=self._inventory_dialog_parent())

