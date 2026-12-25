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

class DashboardUI:


    def load_stock_filter_options(self):
        """โหลดตัวเลือกตัวกรองสำหรับหน้าแจ้งเตือนสต็อก"""
        if hasattr(self, 'stock_filter_item_combo') and self.stock_filter_item_combo:
            if not self.df.empty:
                values = ['ทั้งหมด'] + sorted(self.df['item_no'].dropna().unique().tolist())
                self.stock_filter_item_combo['values'] = values
                if self.stock_filter_item_var.get() not in values:
                    self.stock_filter_item_var.set('ทั้งหมด')
       
        if hasattr(self, 'stock_filter_type_combo') and self.stock_filter_type_combo:
            if not self.df.empty:
                values = ['ทั้งหมด'] + sorted(self.df['sub_component'].dropna().unique().tolist())
                self.stock_filter_type_combo['values'] = values
                if self.stock_filter_type_var.get() not in values:
                    self.stock_filter_type_var.set('ทั้งหมด')
       
        if hasattr(self, 'stock_filter_brand_combo') and self.stock_filter_brand_combo:
            if not self.df.empty:
                values = ['ทั้งหมด'] + sorted(self.df['brand'].dropna().unique().tolist())
                self.stock_filter_brand_combo['values'] = values
                if self.stock_filter_brand_var.get() not in values:
                    self.stock_filter_brand_var.set('ทั้งหมด')


    def apply_stock_search_filter(self, silent=False):
        """ใช้ตัวกรองและค้นหาในหน้าแจ้งเตือนสต็อก"""
        filtered_df = self.df.copy()
        if filtered_df.empty:
            self.display_stock_data(filtered_df)
            return

        filter_item = self.stock_filter_item_var.get()
        if filter_item != 'ทั้งหมด':
            filtered_df = filtered_df[filtered_df['item_no'] == filter_item]

        filter_type = self.stock_filter_type_var.get()
        if filter_type != 'ทั้งหมด':
            filtered_df = filtered_df[filtered_df['sub_component'] == filter_type]

        filter_brand = self.stock_filter_brand_var.get()
        if filter_brand != 'ทั้งหมด':
            filtered_df = filtered_df[filtered_df['brand'].str.lower() == filter_brand.lower()]

        keyword = self.stock_search_var.get().strip()
        if keyword:
            mask = filtered_df['descriptions'].astype(str).str.contains(keyword, case=False, na=False, regex=False)
            filtered_df = filtered_df[mask]
            if filtered_df.empty and not silent:
                messagebox.showinfo("ผลการค้นหา", "ไม่พบสินค้าที่ค้นหา", master=self.root)

        if self.current_stock_filter == 'normal':
            filtered_df = filtered_df[(filtered_df['balance'] > 0) &
                                    (filtered_df['balance'] >= filtered_df['min_stock']) &
                                    ((filtered_df['balance'] <= filtered_df['max_stock']) | (filtered_df['max_stock'] == 0))]
        elif self.current_stock_filter == 'low':
            filtered_df = filtered_df[(filtered_df['balance'] < filtered_df['min_stock']) & (filtered_df['balance'] > 0)]
        elif self.current_stock_filter == 'out':
            filtered_df = filtered_df[filtered_df['balance'] <= 0]

        if self.current_stock_filter == 'over':
            filtered_df = filtered_df[(filtered_df.max_stock>0)&(filtered_df.balance>filtered_df.max_stock)]
        self.display_stock_data(filtered_df)


    def reset_stock_search_filter(self):
        """รีเซ็ตตัวกรองในหน้าแจ้งเตือนสต็อก"""
        self.stock_filter_item_var.set('ทั้งหมด')
        self.stock_filter_type_var.set('ทั้งหมด')
        self.stock_filter_brand_var.set('ทั้งหมด')
        self.stock_search_var.set("")
        self.current_stock_filter = 'all'
        self.display_stock_data(self.df)
        self.update_stock_summary()


    def filter_stock_by_status(self, status):
        """กรองตามสถานะสต็อก"""
        self.current_stock_filter = status
        self.apply_stock_search_filter()
        self.update_stock_summary()


    def update_stock_summary(self):
        """อัปเดตปุ่มสรุปสถานะ"""
        if not hasattr(self, 'total_stock_btn') or not self.total_stock_btn:
            return
        stats = self.db.get_stock_status_summary()
        for key,button in getattr(self,"stock_status_buttons",{}).items():
            button.configure(style="ActiveNav.TButton" if key==self.current_stock_filter else "TButton")
        self.total_stock_btn.config(text=f"ทั้งหมด: {stats['total']}")
        self.normal_stock_btn.config(text=f"ปกติ: {stats['normal']}")
        self.low_stock_btn.config(text=f"ต่ำกว่า Min: {stats['low']}")
        self.out_stock_btn.config(text=f"หมดสต็อก: {stats['out']}")
        self.over_stock_btn.config(text=f"Over max: {stats['over']}")


    def display_stock_data(self, data):
        """แสดงข้อมูลสต็อกในตาราง (ไม่เปลี่ยนหน้า)"""
        if not hasattr(self, 'tree3') or not self.tree3:
            return
       
        selection=self.tree3.selection()
        for item in self.tree3.get_children():
            self.tree3.delete(item)
       
        if data.empty:
            self.tree3.insert('', 'end', values=('', '', '', '', '', '', '', '📭 ไม่มีข้อมูล'), tags=('empty',))
            self.tree3.tag_configure('empty', background='#F1F8E9')
            return
       
        for idx, row in data.iterrows():
            try:
                stock = int(row.get('balance', 0))
            except (ValueError, TypeError):
                stock = 0
            try:
                min_stock = int(row.get('min_stock', 0))
            except (ValueError, TypeError):
                min_stock = 0
            try:
                max_stock = int(row.get('max_stock', 0))
            except (ValueError, TypeError):
                max_stock = 0
           
            if stock <= 0:
                status = "หมดสต็อก"
                color = 'out_of_stock'
            elif stock < min_stock:
                status = "ต่ำกว่า Min"
                color = 'low_stock'
            elif max_stock > 0 and stock > max_stock:
                status = "เกิน Max"
                color = 'over_stock'
            else:
                status = "ปกติ"
                color = 'normal'
           
            values = [
                row.get('item_no', ''),
                row.get('sub_component', ''),
                row.get('brand', ''),
                row.get('descriptions', ''),
                stock,
                min_stock,
                max_stock,
                status
            ]
            self.tree3.insert('', 'end', iid="sku:"+str(row["item_no"]), values=values, tags=(color,))
       
        self.tree3.tag_configure('out_of_stock', background='#FCE7E3')
        self.tree3.tag_configure('low_stock', background='#FFF3D9')
        self.tree3.tag_configure('yellow', background='#FFF9C4')
        self.tree3.tag_configure('normal', background='#F3F8F4')
        self.tree3.tag_configure('over_stock', background='#E8EFF5')
        if selection and self.tree3.exists(selection[0]):
            self.tree3.selection_set(selection[0])
            self.tree3.focus(selection[0])


    def check_stock(self):
        """รีเฟรชข้อมูลสต็อก (เฉพาะ Tab 3)"""
        self.stock_filter_item_var.set('ทั้งหมด')
        self.stock_filter_type_var.set('ทั้งหมด')
        self.stock_filter_brand_var.set('ทั้งหมด')
        self.stock_search_var.set("")
        self.current_stock_filter = 'all'
        self.load_stock_filter_options()
        self.display_stock_data(self.df)
        self.update_stock_summary()






    def update_dashboard(self):
        stats = self.db.get_dashboard_stats()
       
        if hasattr(self, 'metric_cards'):
            if 'total' in self.metric_cards and hasattr(self.metric_cards['total'], 'value_label'):
                self.metric_cards['total'].value_label.config(text=str(stats['total_items']))
            if 'value' in self.metric_cards and hasattr(self.metric_cards['value'], 'value_label'):
                self.metric_cards['value'].value_label.config(text=f"{stats['total_value']:,.2f} บาท")
            if 'below_min' in self.metric_cards and hasattr(self.metric_cards['below_min'], 'value_label'):
                self.metric_cards['below_min'].value_label.config(text=str(stats['items_below_min']))
            if 'out_stock' in self.metric_cards and hasattr(self.metric_cards['out_stock'], 'value_label'):
                self.metric_cards['out_stock'].value_label.config(text=str(stats['items_out_of_stock']))
            if 'pending' in self.metric_cards and hasattr(self.metric_cards['pending'], 'value_label'):
                self.metric_cards['pending'].value_label.config(text=str(stats['pending_requests']))
            if 'monthly' in self.metric_cards and hasattr(self.metric_cards['monthly'], 'value_label'):
                self.metric_cards['monthly'].value_label.config(text=str(stats['monthly_issues']))
       
        self.update_urgent_stock()
        self.load_activity_feed()
        self.draw_charts()


    def update_urgent_stock(self):
        if not hasattr(self, 'urgent_tree') or not self.urgent_tree:
            return
        for item in self.urgent_tree.get_children():
            self.urgent_tree.delete(item)
       
        urgent_items = self.db.get_urgent_stock_items()
       
        if self.df.empty:
            self.urgent_tree.insert('', 'end', values=('', '', '', '', '📭 ไม่มีสินค้า', ''), tags=('normal',))
            self.urgent_tree.tag_configure('normal', background='#F3F8F4')
            return
       
        if urgent_items.empty:
            self.urgent_tree.insert('', 'end', values=('', '', '', '', '✅ ไม่มีสินค้าที่ต้องสั่งซื้อด่วน', ''), tags=('normal',))
            self.urgent_tree.tag_configure('normal', background='#F3F8F4')
            return
       
        for idx, row in urgent_items.iterrows():
            status_text = "หมดสต็อก" if row['balance'] <= 0 else ("เกิน Max" if row["max_stock"] and row["balance"] > row["max_stock"] else "ต่ำกว่า Min")
            self.urgent_tree.insert('', 'end', values=(row['item_no'], row['descriptions'], row['balance'],
                                                    row['min_stock'], row['brand'], status_text), tags=("out_of_stock" if row["balance"]<=0 else ("over_stock" if row["max_stock"] and row["balance"]>row["max_stock"] else "low_stock"),))
        self.urgent_tree.tag_configure('out_of_stock', background='#FCE7E3', foreground='#9B3D34')
        self.urgent_tree.tag_configure('low_stock', background='#FFF3D9', foreground='#80541F')
        self.urgent_tree.tag_configure('over_stock', background='#E8EFF5', foreground='#395B70')


    def load_activity_feed(self):
        if not hasattr(self, 'tree_activity') or not self.tree_activity:
            return
       
        for item in self.tree_activity.get_children():
            self.tree_activity.delete(item)
       
        if self.history_df.empty:
            self.tree_activity.insert('', 'end', values=('', '', '📋 ยังไม่มีประวัติการทำรายการ', ''), tags=('empty',))
            self.tree_activity.tag_configure('empty', background='#F1F8E9')
            return
       
        try:
            for idx, row in self.history_df.head(10).iterrows():
                time_str = f"{row.get('date', '')} {row.get('time', '')}"
                self.tree_activity.insert('', 'end', values=[
                    time_str,
                    row.get('operator', ''),
                    row.get('action', ''),
                    row.get('detail', '')
                ])
        except Exception as e:
            print(f"Error loading activity feed: {e}")





    def edit_order_status(self):
        selected = self.tree3.selection()
        if len(selected) != 1 or not selected[0].startswith("sku:"):
            messagebox.showinfo("Order status", "Select one part first.", master=self.root)
            return
        sku = selected[0][4:]
        dialog = tk.Toplevel(self.root)
        dialog.title("Order status")
        dialog.transient(self.root)
        ttk.Label(dialog, text=sku).pack(padx=16, pady=8)
        combo = ttk.Combobox(dialog, state="readonly", values=["Not ordered", "Requested", "Ordered", "Received"])
        combo.set(self.db.get_order_status(sku) or "Not ordered")
        combo.pack(padx=16, pady=8)
        def save():
            if self.db.update_order_status(sku, combo.get()):
                dialog.destroy()
            else:
                messagebox.showerror("Error", self.db.last_error, master=dialog)
        ttk.Button(dialog, text="Save", command=save).pack(padx=16, pady=8)
        ttk.Label(dialog, text="Order status is tracking only; it does not change stock.").pack(padx=16, pady=8)
        dialog.grab_set()
