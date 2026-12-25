"""Phase 3 stock movements, analytics and safe database tools."""
import tkinter as tk
from tkinter import ttk, filedialog
from .shared import messagebox, THAI_FONT_HEADER
from .minimal import ScrollCard
from ..analytics import inventory_analytics
from ..backup import backup_database, restore_copy
from ..database import ValidationError, numeric
from ..config import app_dir
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.ticker import MaxNLocator
import pandas as pd

class AdvancedUI:
    def create_advanced_pages(self):
        self.movement_tab=self._page("Stock movements","รับอะไหล่เข้าคลัง • บันทึกการเปลี่ยนยอด")
        page=ScrollCard(self.movement_tab,bg=self.colors["bg"])
        page.pack(fill="both",expand=True)
        content=page.inner
        form=ttk.Frame(content,style="Card.TFrame",padding=12);form.pack(fill="x",pady=(0,12))
        ttk.Label(form,text="Receive stock",style="Section.TLabel",font=THAI_FONT_HEADER).pack(anchor="w")
        fields=ttk.Frame(form,style="Card.TFrame");fields.pack(fill="x",pady=6)
        self.receive_vars={}
        specs=[("sku","SKU",""),("quantity","Quantity",""),("price","Unit cost (THB)","0"),
               ("user","Operator",self.current_user),("reason","Reason",""),("supplier","Supplier",""),("reference","Reference / PO","")]
        boxes=[]
        for key,label,val in specs:
            box=ttk.Frame(fields,style="Card.TFrame")
            ttk.Label(box,text=label,style="CardMuted.TLabel").pack(anchor="w")
            var=tk.StringVar(value=val);self.receive_vars[key]=var
            if key=="sku":
                field=ttk.Combobox(box,textvariable=var,state="readonly",width=12)
                self.receive_sku=field
                field.bind("<<ComboboxSelected>>",lambda _:self._receive_preview())
            else:
                field=ttk.Entry(box,textvariable=var,width=12)
            field.pack(fill="x")
            boxes.append(box)
        def reflow(event=None):
            n=4 if fields.winfo_width()>=round(720*self.scale) else 2
            if getattr(fields,"_n",None)==n:return
            fields._n=n
            for i in range(4):fields.columnconfigure(i,weight=0)
            for i in range(n):fields.columnconfigure(i,weight=1,uniform="recv")
            for i,box in enumerate(boxes):box.grid(row=i//n,column=i%n,sticky="ew",padx=5,pady=5)
        fields.bind("<Configure>",reflow);self._responsive.append(reflow);reflow()
        self.receive_summary=tk.StringVar(value="Select a SKU and enter a positive quantity.")
        ttk.Label(form,textvariable=self.receive_summary,style="Card.TLabel",wraplength=600).pack(anchor="w",pady=5)
        for k in ("sku","quantity","price"):
            self.receive_vars[k].trace_add("write",lambda *_:self._receive_preview())
        actions=ttk.Frame(form,style="Card.TFrame");actions.pack(fill="x")
        ttk.Button(actions,text="Receive stock",style="Primary.TButton",command=self.confirm_receive).pack(side="left",padx=(0,6))
        ttk.Button(actions,text="Clear",command=self._clear_receive).pack(side="left")
        heading=ttk.Frame(content,style="Card.TFrame");heading.pack(fill="x",pady=(4,4))
        ttk.Label(heading,text="Movement ledger",style="Section.TLabel").pack(side="left")
        self.movement_kind=tk.StringVar(value="All")
        kind=ttk.Combobox(heading,textvariable=self.movement_kind,values=["All","Opening","Stock in","Withdrawal","Adjustment"],state="readonly",width=14)
        kind.pack(side="right")
        kind.bind("<<ComboboxSelected>>",lambda _:self.refresh_movements())
        ttk.Label(content,text="Ledger starts at Phase 3 opening balance; earlier withdrawals remain in Withdrawal history.",style="CardMuted.TLabel",wraplength=550).pack(anchor="w",pady=4)
        self.movement_tree=self._table(content,[("occurred_at","Time",165),("item_no","SKU",100),("kind","Type",110),("delta","Change",70),("before_qty","Before",70),("after_qty","After",70),("unit_cost","Unit cost",95),("operator","Operator",100),("reason","Reason",180),("supplier","Supplier",120),("reference","Reference",100)],height=10)
        self.analytics_tab=self._page("Inventory analytics","ABC • Demand forecast • Reorder recommendations")
        analytic_page=ScrollCard(self.analytics_tab,bg=self.colors["bg"])
        analytic_page.pack(fill="both",expand=True)
        body=analytic_page.inner
        settings=ttk.Frame(body,style="Card.TFrame",padding=10)
        settings.pack(fill="x")
        ttk.Label(settings,text="Lead time (days)",style="Card.TLabel").pack(side="left")
        self.lead_days=tk.StringVar(value="14")
        ttk.Entry(settings,textvariable=self.lead_days,width=6).pack(side="left",padx=6)
        ttk.Button(settings,text="Calculate",style="Primary.TButton",command=self._refresh_analytics_click).pack(side="left")
        self.analytics_summary=tk.StringVar()
        ttk.Label(body,textvariable=self.analytics_summary,style="Section.TLabel",wraplength=600).pack(anchor="w",pady=10)
        ttk.Label(body,text="ABC: last 365 days withdrawal value. Forecast: average of last 3 complete months, if enough observed history. Reorder: recommendation only, not automatic purchasing.",style="CardMuted.TLabel",wraplength=650).pack(anchor="w",pady=(0,10))
        chart_card=ttk.Frame(body,style="Outline.TFrame",padding=8)
        chart_card.pack(fill="x",pady=(0,8))
        self.analytics_figure=Figure(figsize=(7,2.5),dpi=100,facecolor="white")
        self.analytics_figure.subplots_adjust(left=.12,right=.96,bottom=.22,top=.82,wspace=.44)
        self.usage_ax,self.abc_ax=self.analytics_figure.subplots(1,2)
        self.analytics_canvas=FigureCanvasTkAgg(self.analytics_figure,master=chart_card)
        self.analytics_canvas.get_tk_widget().configure(width=400,height=210,highlightthickness=0)
        self.analytics_canvas.get_tk_widget().pack(fill="x")
        self._responsive.append(lambda:self.analytics_canvas.get_tk_widget().configure(height=round(200*self.scale)))
        self.analytics_tree=self._table(body,[("item_no","SKU",100),("descriptions","Description",190),("abc","ABC",60),("usage_value","Usage THB",100),("share","Share %",80),("balance","Balance",75),("forecast","Next month*",115),("reorder_point","Reorder point",120),("suggested_qty","Suggest qty",110),("status","Status",220)],height=11)
        ttk.Label(body,text="* N/A means insufficient history; min/max rules still apply. Forecast is a simple estimate, not ML.",style="CardMuted.TLabel",wraplength=650).pack(anchor="w",pady=8)
        self.tools_tab=self._page("Data tools","สำรองและกู้คืนฐานข้อมูลแบบไม่เขียนทับ")
        tools=ScrollCard(self.tools_tab,bg=self.colors["bg"]);tools.pack(fill="both",expand=True)
        for title,description,button,cmd in [
            ("Backup database","Save a verified SQLite snapshot under backups/ in the current data folder. Photos, settings and exported files are not included.","Create backup",self.create_backup_ui),
            ("Restore to a new folder","Select a Phase 3 backup. A new restored folder is created. Current data is not overwritten; restart using SPARETRACK_DATA_DIR to open the copy.","Restore copy",self.restore_copy_ui)]:
            card=ttk.Frame(tools.inner,style="Card.TFrame",padding=14);card.pack(fill="x",pady=8)
            ttk.Label(card,text=title,style="Section.TLabel").pack(anchor="w")
            ttk.Label(card,text=description,style="CardMuted.TLabel",wraplength=560).pack(anchor="w",pady=8)
            ttk.Button(card,text=button,style="Primary.TButton",command=cmd).pack(anchor="w")
        self.tools_result=tk.StringVar(value=f"Current data folder: {app_dir()}")
        ttk.Label(tools.inner,textvariable=self.tools_result,style="Card.TLabel",wraplength=650).pack(anchor="w",pady=8)
        self.refresh_advanced()

    def _receive_preview(self):
        v=self.receive_vars
        row=self.db.get_part_by_item(v["sku"].get())
        if not row:
            self.receive_summary.set("Select a SKU and enter a positive quantity.");return
        try:
            qty=numeric(v["quantity"].get(),True);price=numeric(v["price"].get())
            if qty<=0:raise ValidationError("Enter a positive quantity.")
            after=row["balance"]+qty
            note=" | Above Max (review)" if row["max_stock"] and after>row["max_stock"] else ""
            self.receive_summary.set(f"{row['descriptions']}  |  {row['balance']} → {after} units  |  THB {qty*price:,.2f}{note}")
        except ValidationError as e:
            self.receive_summary.set(f"Available: {row['balance']} units | {e}")

    def _clear_receive(self):
        for k,var in self.receive_vars.items():
            var.set(self.current_user if k=="user" else "0" if k=="price" else "")

    def confirm_receive(self):
        v={k:var.get() for k,var in self.receive_vars.items()}
        try:
            qty=numeric(v["quantity"],True);price=numeric(v["price"])
            if qty<=0 or not v["user"].strip() or not v["reason"].strip() or not v["sku"]:
                raise ValidationError("Select a SKU and enter quantity, operator and reason.")
            if not messagebox.askyesno("Confirm stock in",f"Receive {qty} units of {v['sku']}?",master=self.root):return
            result=self.db.receive(v["sku"],qty,v["user"],v["reason"],price,v["supplier"],v["reference"])
        except Exception as e:
            messagebox.showerror("Stock in failed",str(e),master=self.root);return
        self._clear_receive()
        self.load_data();self.refresh_all();self.sync_to_excel()
        messagebox.showinfo("Stock received",f"Saved movement #{result['movement_id']} | {result['before']} → {result['after']}",master=self.root)

    def refresh_movements(self):
        tree=self.movement_tree
        tree.delete(*tree.get_children())
        data=self.db.get_movements()
        kind=self.movement_kind.get()
        if kind!="All":data=data[data["kind"]==kind]
        for row in data.to_dict("records"):
            tree.insert("","end",iid=str(row["id"]),values=(row["occurred_at"],row["item_no"],row["kind"],row["delta"],row["before_qty"],row["after_qty"],
                        "" if row["unit_cost"] is None or row["unit_cost"]!=row["unit_cost"] else f'{row["unit_cost"]:.2f}',row["operator"],row["reason"],row["supplier"],row["reference"]))
        self._restore_sort(tree)

    def _refresh_analytics_click(self):
        try:self.refresh_analytics()
        except ValueError as e:messagebox.showwarning("Lead time",str(e),master=self.root)

    def refresh_analytics(self):
        rows=inventory_analytics(self.df,self.transaction_df,int(self.lead_days.get()))
        self.analytics_summary.set(f"{len(rows)} SKUs  |  A: {sum(r['abc']=='A' for r in rows)}  |  Reorder suggested: {sum(r['suggested_qty']>0 for r in rows)}  |  Forecast available: {sum(r['forecast'] is not None for r in rows)}")
        t=self.analytics_tree;t.delete(*t.get_children())
        for r in rows:
            t.insert("","end",iid=r["sku"],values=(r["sku"],r["description"],r["abc"],f"{r['usage_value']:.2f}",f"{r['share']:.1f}",r["balance"],"N/A" if r["forecast"] is None else f"{r['forecast']:.1f}",r["reorder_point"],r["suggested_qty"],r["status"]),tags=("reorder",) if r["suggested_qty"] else ())
        t.tag_configure("reorder",background="#FFF3D9")
        self._restore_sort(t)
        self.draw_analytics_charts(rows)

    def draw_analytics_charts(self,rows):
        ax,bx=self.usage_ax,self.abc_ax
        for a in (ax,bx):
            a.clear();a.spines[["top","right"]].set_visible(False);a.tick_params(labelsize=max(7,round(9*self.zoom/100)))
        now=pd.Timestamp.now();tx=self.transaction_df
        if not tx.empty:
            dates=pd.to_datetime(tx.withdraw_date,errors="coerce")
            complete=tx.loc[(dates>= (now.to_period("M")-6).start_time)&(dates<now.to_period("M").start_time)]
            if not complete.empty:
                monthly=complete.groupby(dates.loc[complete.index].dt.to_period("M")).quantity.sum().sort_index()
                ax.bar([str(m)[5:] for m in monthly.index],monthly.values,color="#5B9479")
                ax.yaxis.set_major_locator(MaxNLocator(integer=True))
            else:ax.text(.5,.5,"No complete-month issues",ha="center",va="center",transform=ax.transAxes,fontsize=8)
        else:ax.text(.5,.5,"No issues",ha="center",va="center",transform=ax.transAxes,fontsize=8)
        ax.set_title("Observed monthly units",fontsize=10,fontweight="bold",loc="left")
        groups=["A","B","C","N/A"]
        bx.bar(groups,[sum(r["abc"]==g for r in rows) for g in groups],color=["#39765D","#D5A35B","#9EAAA0","#DCE5DE"])
        bx.yaxis.set_major_locator(MaxNLocator(integer=True));bx.set_title("ABC · SKU count",fontsize=10,fontweight="bold",loc="left")
        if self.analytics_canvas.get_tk_widget().winfo_width()>100:self.analytics_canvas.draw_idle()

    def refresh_advanced(self):
        if not hasattr(self,"analytics_tree"):return
        self.receive_sku.configure(values=list(self.df.item_no))
        self._receive_preview()
        self.refresh_movements()
        try:self.refresh_analytics()
        except ValueError:pass # Keep last result while a user is editing lead time.

    def create_backup_ui(self):
        try:self.tools_result.set(f"Backup saved: {backup_database(self.db)}")
        except Exception as e:messagebox.showerror("Backup failed",str(e),master=self.root)

    def restore_copy_ui(self):
        source=filedialog.askopenfilename(parent=self.root,filetypes=[("SQLite backup","*.db"),("All files","*")])
        if not source:return
        try:
            folder=restore_copy(source,app_dir()/"restores")
            self.tools_result.set(f"Restored safely to: {folder}\nClose program; in PowerShell set SPARETRACK_DATA_DIR to this folder before running main.py.")
        except Exception as e:messagebox.showerror("Restore failed",str(e),master=self.root)
