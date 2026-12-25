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

class WithdrawalUI:


    def setup_auto_round(self):
        """ตั้งเวลาตัดรอบอัตโนมัติ (Popup Modal)"""
        try:
            print("🔍 เริ่มสร้าง Popup ตั้งเวลาตัดรอบ...")
            
            dialog = tk.Toplevel(self.root)
            dialog.title("ตั้งเวลาตัดรอบอัตโนมัติ")
            dialog.configure(bg='#E8F5E9')
            dialog.geometry("600x750")
            dialog.resizable(False, False)

            CustomMessageBox._center_window(dialog, self.root, 700, 1000)
            print("✅ สร้างหน้าต่างหลักสำเร็จ")

            header_label = tk.Label(dialog, text="⏰ ตั้งเวลาตัดรอบอัตโนมัติ",
                                    font=THAI_FONT_LARGE, bg='#E8F5E9', fg=self.colors['header_bg'])
            header_label.pack(pady=15)
            print("✅ สร้างหัวข้อหลักสำเร็จ")

            setting_frame = tk.LabelFrame(dialog, text="ตั้งค่าระยะเวลา", 
                                        font=THAI_FONT_BOLD, bg='#E8F5E9', fg='#2E7D32',
                                        padx=15, pady=15)
            setting_frame.pack(fill='x', padx=20, pady=10)
            print("✅ สร้างกรอบตั้งค่าระยะเวลาสำเร็จ")

            tk.Label(setting_frame, text="ตัดรอบทุก:", font=THAI_FONT_BOLD, 
                    bg='#E8F5E9', fg='#333333').pack(anchor='w', pady=(0, 10))
            print("✅ สร้าง Label ตัดรอบทุกสำเร็จ")

            interval_var = tk.StringVar(value='weekly')

            rb_daily = tk.Radiobutton(setting_frame, text="ทุกวัน", variable=interval_var,
                                    value='daily', font=THAI_FONT_NORMAL, bg='#E8F5E9',
                                    selectcolor='#E8F5E9', activebackground='#E8F5E9')
            rb_daily.pack(anchor='w', padx=20, pady=3)
            print("✅ สร้าง Radiobutton ทุกวันสำเร็จ")

            rb_weekly = tk.Radiobutton(setting_frame, text="ทุกสัปดาห์ (แนะนำ)", variable=interval_var,
                                    value='weekly', font=THAI_FONT_NORMAL, bg='#E8F5E9',
                                    selectcolor='#E8F5E9', activebackground='#E8F5E9')
            rb_weekly.pack(anchor='w', padx=20, pady=3)
            print("✅ สร้าง Radiobutton ทุกสัปดาห์สำเร็จ")

            rb_monthly = tk.Radiobutton(setting_frame, text="ทุกเดือน", variable=interval_var,
                                        value='monthly', font=THAI_FONT_NORMAL, bg='#E8F5E9',
                                        selectcolor='#E8F5E9', activebackground='#E8F5E9')
            rb_monthly.pack(anchor='w', padx=20, pady=3)
            print("✅ สร้าง Radiobutton ทุกเดือนสำเร็จ")

            rb_off = tk.Radiobutton(setting_frame, text="ปิดอัตโนมัติ", variable=interval_var,
                                    value='off', font=THAI_FONT_NORMAL, bg='#E8F5E9',
                                    selectcolor='#E8F5E9', activebackground='#E8F5E9')
            rb_off.pack(anchor='w', padx=20, pady=3)
            print("✅ สร้าง Radiobutton ปิดอัตโนมัติสำเร็จ")

            day_frame = tk.Frame(setting_frame, bg='#E8F5E9')
            day_frame.pack(anchor='w', pady=10)
            print("✅ สร้างกรอบเลือกวันสำเร็จ")

            tk.Label(day_frame, text="วันในสัปดาห์:", font=THAI_FONT_NORMAL, 
                    bg='#E8F5E9').pack(side='left', padx=5)

            day_var = tk.StringVar(value='Sunday')
            days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            thai_days = {'Monday': 'วันจันทร์', 'Tuesday': 'วันอังคาร', 'Wednesday': 'วันพุธ',
                        'Thursday': 'วันพฤหัสบดี', 'Friday': 'วันศุกร์', 'Saturday': 'วันเสาร์', 'Sunday': 'วันอาทิตย์'}

            day_combo = ttk.Combobox(day_frame, textvariable=day_var, values=days,
                                    width=16, font=THAI_FONT_NORMAL, state='readonly')
            day_combo.pack(side='left', padx=5)
            day_combo.set('Sunday')
            print("✅ สร้าง Combobox วันสำเร็จ")

            day_display_label = tk.Label(day_frame, text="", font=THAI_FONT_SMALL, 
                                        bg='#E8F5E9', fg='blue')
            day_display_label.pack(side='left', padx=5)

            def update_day_display(*args):
                day = day_var.get()
                thai_name = thai_days.get(day, day)
                day_display_label.config(text=f"({thai_name})")

            day_var.trace('w', update_day_display)
            update_day_display()

            time_frame = tk.Frame(setting_frame, bg='#E8F5E9')
            time_frame.pack(anchor='w', pady=10)
            print("✅ สร้างกรอบเลือกเวลาสำเร็จ")

            tk.Label(time_frame, text="เวลาที่ตัดรอบ (HH:MM):", font=THAI_FONT_NORMAL,
                    bg='#E8F5E9').pack(side='left', padx=5)

            hour_var = tk.StringVar(value='23')
            minute_var = tk.StringVar(value='59')

            hour_spin = ttk.Spinbox(time_frame, from_=0, to=23, width=3,
                                    textvariable=hour_var, font=THAI_FONT_NORMAL)
            hour_spin.pack(side='left', padx=2)
            print("✅ สร้าง Spinbox ชั่วโมงสำเร็จ")

            tk.Label(time_frame, text=":", font=THAI_FONT_NORMAL, bg='#E8F5E9').pack(side='left')

            minute_spin = ttk.Spinbox(time_frame, from_=0, to=59, width=3,
                                    textvariable=minute_var, font=THAI_FONT_NORMAL)
            minute_spin.pack(side='left', padx=2)
            print("✅ สร้าง Spinbox นาทีสำเร็จ")

            current_time_label = tk.Label(setting_frame, text="", font=THAI_FONT_BOLD,
                                        bg='#E8F5E9', fg='blue')
            current_time_label.pack(anchor='w', pady=5)
            print("✅ สร้าง Label สถานะปัจจุบันสำเร็จ")

            def update_current_time_label(*args):
                try:
                    h = int(hour_var.get())
                    m = int(minute_var.get())
                except:
                    h, m = 0, 0
                day = day_var.get()
                thai_days_short = {'Monday': 'จันทร์', 'Tuesday': 'อังคาร', 'Wednesday': 'พุธ',
                                'Thursday': 'พฤหัสบดี', 'Friday': 'ศุกร์', 'Saturday': 'เสาร์', 'Sunday': 'อาทิตย์'}
                interval = interval_var.get()
                if interval == 'off':
                    current_time_label.config(text="⏹️ ปิดการตัดรอบ")
                else:
                    day_th = thai_days_short.get(day, day)
                    current_time_label.config(text=f"⏰ ตัดรอบทุก {interval} (วัน{day_th}) เวลา {h:02d}:{m:02d}")

            interval_var.trace('w', update_current_time_label)
            hour_var.trace('w', update_current_time_label)
            minute_var.trace('w', update_current_time_label)
            day_var.trace('w', update_current_time_label)
            update_current_time_label()

            status_frame = tk.LabelFrame(dialog, text="สถานะ", font=THAI_FONT_BOLD,
                                        bg='#E8F5E9', fg='#2E7D32', padx=10, pady=10)
            status_frame.pack(fill='x', padx=20, pady=10)
            print("✅ สร้างกรอบสถานะสำเร็จ")

            status_label = tk.Label(status_frame, text="⏹️ ปิดการทำงาน", font=THAI_FONT_NORMAL,
                                    bg='#E8F5E9')
            status_label.pack()
            print("✅ สร้าง Label สถานะสำเร็จ")

            next_round_label = tk.Label(status_frame, text="", font=THAI_FONT_SMALL,
                                        bg='#E8F5E9', fg='blue')
            next_round_label.pack()
            print("✅ สร้าง Label ตัดรอบถัดไปสำเร็จ")

            preview_frame = tk.LabelFrame(dialog, text="📋 ตัวอย่างการตั้งค่า", font=THAI_FONT_BOLD,
                                        bg='#E8F5E9', fg='#2E7D32', padx=10, pady=10)
            preview_frame.pack(fill='x', padx=20, pady=10)
            print("✅ สร้างกรอบตัวอย่างสำเร็จ")

            preview_label = tk.Label(preview_frame, text="", font=THAI_FONT_NORMAL,
                                    bg='#E8F5E9', fg='#2E7D32')
            preview_label.pack()
            print("✅ สร้าง Label ตัวอย่างสำเร็จ")

            def update_preview(*args):
                try:
                    h = int(hour_var.get())
                    m = int(minute_var.get())
                except:
                    h, m = 0, 0
                interval = interval_var.get()
                day = day_var.get()
                thai_days_short = {'Monday': 'จันทร์', 'Tuesday': 'อังคาร', 'Wednesday': 'พุธ',
                                'Thursday': 'พฤหัสบดี', 'Friday': 'ศุกร์', 'Saturday': 'เสาร์', 'Sunday': 'อาทิตย์'}
                if interval == 'off':
                    preview_label.config(text="⏹️ ปิดการตัดรอบอัตโนมัติ")
                elif interval == 'daily':
                    preview_label.config(text=f"⏰ ตัดรอบทุกวัน เวลา {h:02d}:{m:02d}")
                elif interval == 'weekly':
                    day_th = thai_days_short.get(day, day)
                    preview_label.config(text=f"⏰ ตัดรอบทุกสัปดาห์ (วัน{day_th}) เวลา {h:02d}:{m:02d}")
                elif interval == 'monthly':
                    preview_label.config(text=f"⏰ ตัดรอบทุกเดือน เวลา {h:02d}:{m:02d}")

            interval_var.trace('w', update_preview)
            hour_var.trace('w', update_preview)
            minute_var.trace('w', update_preview)
            day_var.trace('w', update_preview)
            update_preview()

            def close_dialog():
                try:
                    dialog.grab_release()
                    dialog.destroy()
                except:
                    pass

            dialog.protocol("WM_DELETE_WINDOW", close_dialog)

            def save_setting():
                interval = interval_var.get()
                try:
                    h = int(hour_var.get())
                    m = int(minute_var.get())
                    if h < 0 or h > 23 or m < 0 or m > 59:
                        CustomMessageBox.showerror("Error", "กรุณากรอกเวลาที่ถูกต้อง", master=dialog)
                        return
                except:
                    CustomMessageBox.showerror("Error", "กรุณากรอกเวลาเป็นตัวเลข", master=dialog)
                    return

                setting = {
                    'interval': interval,
                    'hour': h,
                    'minute': m,
                    'day': day_var.get(),
                    'enabled': interval != 'off'
                }

                try:
                    with open((app_dir() / "auto_round_setting.json"), 'w', encoding='utf-8') as f:
                        json.dump(setting, f, ensure_ascii=False, indent=2)
                except Exception as e:
                    print(f"Error saving setting: {e}")

                if interval != 'off':
                    self.stop_auto_round_timer()
                    self.start_auto_round_timer(setting)
                    status_label.config(text=f"✅ เปิดใช้งาน - {interval} เวลา {h:02d}:{m:02d}")
                    CustomMessageBox.showinfo("สำเร็จ", f"ตั้งเวลาตัดรอบอัตโนมัติเรียบร้อย\n{interval} เวลา {h:02d}:{m:02d}", master=dialog)
                else:
                    self.stop_auto_round_timer()
                    status_label.config(text="⏹️ ปิดการทำงาน")
                    CustomMessageBox.showinfo("สำเร็จ", "ปิดการตัดรอบอัตโนมัติเรียบร้อย", master=dialog)

                close_dialog()

            btn_frame = tk.Frame(dialog, bg='#E8F5E9')
            btn_frame.pack(pady=15)
            print("✅ สร้างกรอบปุ่มสำเร็จ")

            tk.Button(btn_frame, text="💾 บันทึก", command=save_setting,
                    font=THAI_FONT_BOLD, bg='#43A047', fg='white', padx=30, pady=8,
                    relief='raised', bd=2).pack(side='left', padx=10)
            print("✅ สร้างปุ่มบันทึกสำเร็จ")

            tk.Button(btn_frame, text="❌ ยกเลิก", command=close_dialog,
                    font=THAI_FONT_BOLD, bg='#FF6B6B', fg='white', padx=30, pady=8,
                    relief='raised', bd=2).pack(side='left', padx=10)
            print("✅ สร้างปุ่มยกเลิกสำเร็จ")

            try:
                if os.path.exists((app_dir() / "auto_round_setting.json")):
                    with open((app_dir() / "auto_round_setting.json"), 'r', encoding='utf-8') as f:
                        old = json.load(f)
                        interval_var.set(old.get('interval', 'weekly'))
                        hour_var.set(str(old.get('hour', 23)))
                        minute_var.set(str(old.get('minute', 59)))
                        if 'day' in old:
                            day_var.set(old['day'])
                        if old.get('enabled', False):
                            status_label.config(text=f"✅ กำลังทำงาน - {old.get('interval')} เวลา {old.get('hour', 23):02d}:{old.get('minute', 59):02d}")
                            if hasattr(self, 'auto_round_target') and self.auto_round_target:
                                next_round_label.config(text=f"⏰ ครั้งถัดไป: {self.auto_round_target.strftime('%Y-%m-%d %H:%M:%S')}")
                        update_preview()
                        update_current_time_label()
            except:
                pass

            dialog.transient(self.root)
            dialog.grab_set()
            dialog.lift()
            dialog.after(100, lambda: day_combo.focus_set())
            
            print("🎉 สร้าง Popup ตั้งเวลาตัดรอบสำเร็จ!")
            
        except Exception as e:
            print(f"❌ เกิดข้อผิดพลาดใน setup_auto_round: {e}")
            import traceback
            traceback.print_exc()
            CustomMessageBox.showerror("Error", f"เกิดข้อผิดพลาด: {str(e)}", master=self.root)


    def _check_round_time(self):
        """ตรวจสอบทุกนาทีว่าถึงเวลาตัดรอบหรือยัง"""
        if not self.auto_round_setting or not self.auto_round_setting.get('enabled', False):
            return

        now = datetime.now()
        h = self.auto_round_setting.get('hour', 23)
        m = self.auto_round_setting.get('minute', 59)
        interval = self.auto_round_setting.get('interval', 'weekly')
        day = self.auto_round_setting.get('day', 'Sunday')

        due_key = now.strftime('%Y-%m-%d %H:%M')
        if now.hour == h and now.minute == m and getattr(self, '_last_round_minute', None) != due_key:
            self._last_round_minute = due_key
            if interval == 'weekly':
                days_map = {'Monday': 0, 'Tuesday': 1, 'Wednesday': 2,
                            'Thursday': 3, 'Friday': 4, 'Saturday': 5, 'Sunday': 6}
                if now.weekday() == days_map.get(day, 6):
                    self.execute_auto_round()
            elif interval == 'daily':
                self.execute_auto_round()
            elif interval == 'monthly':
                if now.day == 1:
                    self.execute_auto_round()

        if self.root and self.root.winfo_exists():
            self.auto_round_id = self.root.after(30000, self._check_round_time)


    def stop_auto_round_timer(self):
        if hasattr(self, 'auto_round_id') and self.auto_round_id:
            try:
                self.root.after_cancel(self.auto_round_id)
            except:
                pass
            self.auto_round_id = None
        self.auto_round_setting = None
        self.auto_round_running = False


    def on_search_description(self, event):
        """ค้นหา Descriptions แบบเรียลไทม์"""
        search_text = self.withdraw_search_var.get().strip()
        if not search_text:
            self.selected_item_var.set("")
            self.detail_text.config(state='normal')
            self.detail_text.delete('1.0', tk.END)
            self.detail_text.config(state='disabled')
            return
        
        self.selected_item_var.set('')
        if not self.df.empty:
            mask = self.df['descriptions'].astype(str).str.contains(search_text, case=False, na=False, regex=False) | self.df['item_no'].str.contains(search_text, case=False, na=False, regex=False)
            exact = self.df[self.df['item_no'].str.casefold() == search_text.casefold()]
            results = exact if not exact.empty else self.df[mask]
            
            if len(results) == 1:
                row = results.iloc[0]
                item_no = row['item_no']
                self.selected_item_var.set(f"{item_no} - {row['descriptions']}")
                self.show_item_detail(item_no)
            elif len(results) > 1:
                self.selected_item_var.set(f"พบ {len(results)} รายการ (กรอกให้ละเอียดขึ้น)")
                detail = f"พบ {len(results)} รายการที่ตรงกับการค้นหา:\n"
                detail += "=" * 60 + "\n"
                for idx, row in results.iterrows():
                    detail += f"  🔹 {row['item_no']} - {row['descriptions']}\n"
                detail += "=" * 60 + "\n"
                detail += "💡 กรุณาพิมพ์ให้ละเอียดขึ้นเพื่อเลือกสินค้า"
                self.detail_text.config(state='normal')
                self.detail_text.delete('1.0', tk.END)
                self.detail_text.insert('1.0', detail)
                self.detail_text.config(state='disabled')
            else:
                self.selected_item_var.set("ไม่พบรายการ")
                self.detail_text.config(state='normal')
                self.detail_text.delete('1.0', tk.END)
                self.detail_text.config(state='disabled')


    def on_search_enter(self, event):
        """เมื่อกด Enter ในการค้นหา"""
        if self.selected_item_var.get() and "พบ" not in self.selected_item_var.get():
            self.withdraw_quantity_entry.focus_set()


    def paste_to_search(self):
        """วางข้อความจากคลิปบอร์ดลงในช่องค้นหา"""
        try:
            text = self.root.clipboard_get()
            if text:
                self.withdraw_search_var.set(text.strip())
                self.on_search_description(None)
                messagebox.showinfo("สำเร็จ", f"วางข้อความเรียบร้อย:\n{text[:50]}{'...' if len(text) > 50 else ''}", master=self.root)
            else:
                messagebox.showwarning("แจ้งเตือน", "ไม่มีข้อความในคลิปบอร์ด", master=self.root)
        except tk.TclError:
            messagebox.showwarning("แจ้งเตือน", "ไม่มีข้อความในคลิปบอร์ด", master=self.root)
        except Exception as e:
            messagebox.showerror("Error", f"ไม่สามารถวางข้อความได้: {str(e)}", master=self.root)


    def clear_search(self):
        """เคลียร์ช่องค้นหาและล้างผลการค้นหา"""
        self.withdraw_search_var.set("")
        self.selected_item_var.set("")
        self.withdraw_quantity_var.set("")
        self.withdraw_reason_var.set("")
        self.detail_text.config(state='normal')
        self.detail_text.delete('1.0', tk.END)
        self.detail_text.config(state='disabled')
        self.withdraw_quantity_entry.configure(style='TEntry')


    def clear_withdraw_form(self):
        self.withdraw_search_var.set("")
        self.withdraw_quantity_var.set("")
        self.withdraw_reason_var.set("")
        self.withdraw_user_var.set(self.current_user)
        self.selected_item_var.set("")
        if hasattr(self, 'withdraw_price_var'):
            self.withdraw_price_var.set("")
        self.withdraw_quantity_entry.configure(style='TEntry')
        self.detail_text.config(state='normal')
        self.detail_text.delete('1.0', tk.END)
        self.detail_text.config(state='disabled')


    def show_item_detail(self, item_no):
        """แสดงรายละเอียดสินค้า (ปรับปรุงให้แสดงราคาครบทุกช่อง)"""
        if not item_no or self.df.empty:
            return
        
        stock_row = self.df[self.df['item_no'] == item_no]
        if len(stock_row) == 0:
            return
        
        row = stock_row.iloc[0]
        self.withdraw_price_var.set(str(row.get('price_1_supplier_1', 0)))
        
        new_a = row.get('price_1_supplier_1', 0)
        new_b = row.get('price_1_supplier_2', 0)
        new_c = row.get('price_1_supplier_3', 0)
        new_d = row.get('price_1_supplier_4', 0)
        
        used_a = row.get('price_2_supplier_1', 0)
        used_b = row.get('price_2_supplier_2', 0)
        used_c = row.get('price_2_supplier_3', 0)
        used_d = row.get('price_2_supplier_4', 0)
        
        repair_supplier_1 = row.get('repair_supplier_1', 0)
        repair_supplier_2 = row.get('repair_supplier_2', 0)
        repair_supplier_3 = row.get('repair_supplier_3', 0)
        repair_supplier_4 = row.get('repair_supplier_4', 0)
        
        detail = (
            f"{row['item_no']}  ·  {row['descriptions']}\n"
            f"Category: {row['sub_component']}   |   Brand: {row['brand']}\n"
            f"Balance: {row['balance']}   |   Min: {row['min_stock']}   |   Max: {row['max_stock']}\n"
            f"New (THB): S1 {new_a:,.2f}  ·  S2 {new_b:,.2f}  ·  S3 {new_c:,.2f}  ·  S4 {new_d:,.2f}\n"
            f"Used (THB): S1 {used_a:,.2f}  ·  S2 {used_b:,.2f}  ·  S3 {used_c:,.2f}  ·  S4 {used_d:,.2f}\n"
            f"Repair (THB): S1 {repair_supplier_1:,.2f}  ·  S2 {repair_supplier_2:,.2f}  ·  "
            f"S3 {repair_supplier_3:,.2f}  ·  S4 {repair_supplier_4:,.2f}\n"
            f"Notes: {row.get('note', '')}"
        )
        self.detail_text.config(state='normal')
        self.detail_text.delete('1.0', tk.END)
        self.detail_text.insert('1.0', detail)
        self.detail_text.config(state='disabled')


    def validate_quantity(self, event=None):
        """ตรวจสอบช่องกรอกจำนวนตัวเลขแบบเรียลไทม์"""
        if not hasattr(self, 'withdraw_quantity_entry') or not self.withdraw_quantity_entry:
            return
        val = self.withdraw_quantity_var.get().strip()
        if val and not val.isdigit():
            self.withdraw_quantity_entry.configure(style='Invalid.TEntry')
        else:
            self.withdraw_quantity_entry.configure(style='TEntry')


    def on_tree2_select(self, event):
        pass


    def refresh_tree2(self):
        """อัปเดตตารางประวัติการเบิกจ่ายใน Tab 2"""
        if not hasattr(self, 'tree2') or not self.tree2:
            return
        selected = self.tree2.selection()
        for item in self.tree2.get_children():
            self.tree2.delete(item)

        if self.transaction_df.empty:
            return

        for idx, row in self.transaction_df.iterrows():
            try:
                price_val = float(row.get('price', 0))
                total_val = float(row.get('total_price', 0))
            except:
                price_val = 0.0
                total_val = 0.0

            values = [
                str(row.get('item_no', '')),
                str(row.get('sub_component', '')),
                str(row.get('brand', '')),
                str(row.get('descriptions', '')),
                str(row.get('quantity', 0)),
                str(row.get('withdraw_date', '')),
                str(row.get('withdraw_by', '')),
                str(row.get('reason', '')),
                str(row.get('status', '')),
                f"{price_val:,.2f}",
                f"{total_val:,.2f}"
            ]
            self.tree2.insert('', 'end', iid=str(row['id']), values=values)
        if selected and self.tree2.exists(selected[0]):
            self.tree2.selection_set(selected[0])

    def confirm_withdraw(self):
        selected = self.selected_item_var.get().strip()
        if " - " not in selected:
            messagebox.showerror("Error", "Search and select one part first.", master=self.root)
            return
        sku = selected.split(" - ", 1)[0]
        try:
            quantity = int(self.withdraw_quantity_var.get())
            user = self.withdraw_user_var.get()
            reason = self.withdraw_reason_var.get()
            price = self.withdraw_price_var.get() or "0"
            if not messagebox.askyesno("Confirm", f"Withdraw {quantity} units of {sku}?", master=self.root):
                return
            receipt = self.db.withdraw(sku, quantity, user, reason, price)
        except Exception as e:
            messagebox.showerror("Withdrawal failed", str(e), master=self.root)
            return
        self.clear_withdraw_form()
        self.load_data()
        self.refresh_all()
        self.sync_to_excel()
        self._show_receipt(receipt)

    def _show_receipt(self, receipt):
        try:
            filename = ReportGenerator.generate_requisition(receipt)
            if messagebox.askyesno("Saved", f"Transaction committed. PDF: {filename}\nOpen PDF?", master=self.root):
                if hasattr(os, "startfile"):
                    os.startfile(filename)
        except Exception as e:
            messagebox.showwarning("Saved", "Transaction is saved. PDF failed; select history to reprint. " + str(e), master=self.root)

    def reprint_requisition(self):
        selected = self.tree2.selection()
        if len(selected) != 1:
            messagebox.showinfo("Reprint", "Select one transaction.", master=self.root)
            return
        data = self.db.get_transactions()
        row = data[data.id == int(selected[0])]
        if not row.empty:
            receipt = row.iloc[0].to_dict()
            receipt["transaction_id"] = receipt["id"]
            receipt["balance"] = receipt["balance_after"]
            self._show_receipt(receipt)

    def generate_period_report(self):
        try:
            path = ReportGenerator.generate_period_report(self.db.get_transactions(), self.db.get_all_parts())
            messagebox.showinfo("Report", str(path), master=self.root)
            if hasattr(os, "startfile"):
                os.startfile(path)
        except Exception as e:
            messagebox.showerror("Report", str(e), master=self.root)

    def close_period(self):
        if messagebox.askyesno("Close period", "Close all Active withdrawals?", master=self.root):
            self.execute_auto_round()

    def execute_auto_round(self):
        try:
            count = self.db.close_transactions()
            self.load_data()
            self.refresh_all()
            if count:
                self.generate_period_report()
        except Exception as e:
            messagebox.showerror("Close period", str(e), master=self.root)

    def export_history_to_excel(self):
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")])
        if path:
            try:
                with pd.ExcelWriter(path, engine="openpyxl") as writer:
                    self.db.get_transactions().to_excel(writer, index=False, sheet_name="Withdrawals")
                    for row in writer.sheets["Withdrawals"].iter_rows():
                        for cell in row:
                            if cell.data_type == "f":
                                cell.data_type = "s"
                messagebox.showinfo("Export", path, master=self.root)
            except Exception as e:
                messagebox.showerror("Export", str(e), master=self.root)

