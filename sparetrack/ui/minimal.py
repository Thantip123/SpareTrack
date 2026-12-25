"""Minimal Clean layout. Existing repository and workflow methods remain unchanged."""
import tkinter as tk
from tkinter import ttk, font
from pathlib import Path
import json
import logging
from datetime import datetime
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from .shared import *
from ..config import app_dir
from ..database import MACHINES, PRICES, FIELDS, COUNTS, ValidationError
from .polish import allocate_widths, sort_key, period_transactions, withdrawal_preview, PERIODS

# Point sizes are scaled using the OS-reported Tk DPI. Named fonts update live.
FONT_SIZES = {
    THAI_FONT_NORMAL: (12, "normal"), THAI_FONT_BOLD: (12, "bold"),
    THAI_FONT_SMALL: (10, "normal"), THAI_FONT_HEADER: (14, "bold"),
    THAI_FONT_LARGE: (17, "bold"), THAI_FONT_XLARGE: (21, "bold"),
    THAI_FONT_TITLE: (21, "bold"),
}
ZOOMS = (85, 100, 115, 130, 150)
CORE_COLUMNS = ("item_no","sub_component","brand","descriptions","balance","min_stock","max_stock")
TABLE_COLUMNS = CORE_COLUMNS + tuple(MACHINES) + ("total_usage","has_spare","note") + tuple(PRICES)
COLUMN_GROUPS = {
    "Overview": CORE_COLUMNS,
    "Machines": ("item_no","descriptions") + tuple(MACHINES) + ("total_usage","has_spare"),
    "Supplier quotes": ("item_no","descriptions") + tuple(PRICES),
    "All fields": TABLE_COLUMNS,
}
COLUMN_LABELS = {
    "item_no":"SKU", "sub_component":"ส่วนประกอบ", "brand":"Brand",
    "descriptions":"รายละเอียด / Description", "balance":"คงเหลือ", "min_stock":"Min",
    "max_stock":"Max", "total_usage":"รวม", "has_spare":"มี Spare", "note":"หมายเหตุ",
    **{k:f"M{i:02}" for i,k in enumerate(MACHINES,1)},
    **{k:f"New · S{i}" for i,k in enumerate(PRICES[:4],1)},
    **{k:f"Used · S{i}" for i,k in enumerate(PRICES[4:8],1)},
    **{k:f"Repair · S{i}" for i,k in enumerate(PRICES[8:],1)},
}
def load_zoom(path):
    try:
        n = int(json.loads(Path(path).read_text(encoding="utf-8")).get("zoom",100))
        return n if n in ZOOMS else 100
    except (OSError, TypeError, ValueError, AttributeError):
        return 100

def save_zoom(path, zoom):
    if zoom not in ZOOMS:
        raise ValueError("Unsupported zoom")
    path = Path(path)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"zoom":zoom}),encoding="utf-8")
    tmp.replace(path)

class ScrollCard(ttk.Frame):
    """A vertically scrollable page, with horizontal fallback at large zoom."""
    def __init__(self, parent, bg="#FFFFFF"):
        super().__init__(parent, style="Card.TFrame")
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, width=1, height=1)
        self.canvas.grid(row=0,column=0,sticky="nsew")
        vertical=ttk.Scrollbar(self,orient="vertical",command=self.canvas.yview)
        vertical.grid(row=0,column=1,sticky="ns")
        horizontal=ttk.Scrollbar(self,orient="horizontal",command=self.canvas.xview)
        horizontal.grid(row=1,column=0,sticky="ew")
        self.canvas.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
        self.columnconfigure(0,weight=1)
        self.rowconfigure(0,weight=1)
        self.inner=ttk.Frame(self.canvas,style="Card.TFrame",padding=12)
        self.item=self.canvas.create_window(0,0,anchor="nw",window=self.inner)
        self.canvas.bind("<Configure>",self._resize)
        self.inner.bind("<Configure>",self._resize)
        self.canvas.bind("<MouseWheel>",self._wheel)
        self.bind_all("<MouseWheel>",self._route_wheel,add="+")
        self.bind_all("<Button-4>",self._route_wheel,add="+")
        self.bind_all("<Button-5>",self._route_wheel,add="+")
        self.inner.bind("<MouseWheel>",self._wheel)
        self.canvas.bind("<Button-4>",lambda _: self.canvas.yview_scroll(-3,"units"))
        self.canvas.bind("<Button-5>",lambda _: self.canvas.yview_scroll(3,"units"))

    def _resize(self,event=None):
        width=max(self.canvas.winfo_width(),self.inner.winfo_reqwidth())
        if int(float(self.canvas.itemcget(self.item,"width") or 0)) != width:
            self.canvas.itemconfigure(self.item,width=width)
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _route_wheel(self,event):
        widget=event.widget
        if isinstance(widget,(ttk.Treeview,tk.Text,tk.Listbox,ttk.Combobox)):
            return
        # Only the nearest ScrollCard handles a wheel gesture.
        while widget is not None and not isinstance(widget,ScrollCard):
            widget=getattr(widget,"master",None)
        if widget is not self:return
        direction=-1 if getattr(event,"num",0)==4 or getattr(event,"delta",0)>0 else 1
        self.canvas.yview_scroll(direction*3,"units")
        return "break"

    def _wheel(self,event):
        self.canvas.yview_scroll(-1 if event.delta>0 else 1,"units")
        return "break"

class MinimalLayout:
    """Views and layout, independent of SQLite operations."""
    def setup_styles(self):
        self.zoom_path=app_dir()/"ui_preferences.json"
        self.zoom=load_zoom(self.zoom_path)
        families={x.casefold():x for x in font.families(self.root)}
        self.font_family=next((families[x.casefold()] for x in ("Tahoma","Segoe UI","Noto Sans Thai","Noto Sans","DejaVu Sans") if x.casefold() in families), "TkDefaultFont")
        self.ui_fonts={}
        for name,(size,weight) in FONT_SIZES.items():
            self.ui_fonts[name]=font.Font(root=self.root,name=name,family=self.font_family,size=size,weight=weight)
        self.style=ttk.Style(self.root)
        self.style.theme_use("clam")
        self._table_specs=[]
        self._table_sorts={}
        self._responsive=[]
        self._apply_zoom()
        c=self.colors
        s=self.style
        self.root.configure(bg=c["bg"])
        s.configure(".", background=c["bg"], foreground=c["text"], font=THAI_FONT_NORMAL)
        s.configure("TFrame",background=c["bg"])
        s.configure("Card.TFrame",background=c["card_bg"])
        s.configure("Canvas.TFrame",background=c["bg"])
        s.configure("Outline.TFrame",background="white",borderwidth=1,relief="solid",bordercolor=c["border"])
        s.configure("Side.TFrame",background="#EAF1EB")
        s.configure("TLabel",background=c["bg"],foreground=c["text"],font=THAI_FONT_NORMAL)
        s.configure("Card.TLabel",background="white",foreground=c["text"],font=THAI_FONT_NORMAL)
        s.configure("Muted.TLabel",background=c["bg"],foreground=c["muted"],font=THAI_FONT_SMALL)
        s.configure("CardMuted.TLabel",background="white",foreground=c["muted"],font=THAI_FONT_SMALL)
        s.configure("Title.TLabel",background=c["bg"],foreground=c["text"],font=THAI_FONT_TITLE)
        s.configure("Header.TLabel",background=c["bg"],foreground=c["text"],font=THAI_FONT_HEADER)
        s.configure("Section.TLabel",background="white",foreground=c["header_bg"],font=THAI_FONT_HEADER)
        s.configure("TLabelframe",background=c["bg"],bordercolor=c["border"],relief="solid")
        s.configure("TLabelframe.Label",background=c["bg"],foreground=c["header_bg"],font=THAI_FONT_BOLD)
        s.configure("TEntry",fieldbackground="white",foreground=c["text"],bordercolor=c["border"],padding=5)
        s.configure("Invalid.TEntry",fieldbackground="#FCE7E3",foreground=c["warning"])
        s.configure("TCombobox",fieldbackground="white",foreground=c["text"],padding=5,arrowsize=14)
        s.map("TCombobox",fieldbackground=[("readonly","white")],foreground=[("readonly",c["text"])])
        s.configure("TButton",background="white",foreground=c["text"],bordercolor=c["border"],relief="flat",padding=(12,8),font=THAI_FONT_NORMAL)
        s.map("TButton",background=[("disabled","#EDF1EE"),("pressed","#CFE2D5"),("active","#E1EDE5")],foreground=[("disabled","#87968D")])
        s.configure("Primary.TButton",background=c["button_bg"],foreground="white",bordercolor=c["button_bg"],font=THAI_FONT_BOLD)
        s.map("Primary.TButton",background=[("disabled","#DCE5DE"),("pressed","#265640"),("active","#2D654E")],foreground=[("disabled","#87968D"),("!disabled","white")])
        s.configure("Danger.TButton",foreground="#A44436")
        s.configure("Filter.TButton",background="#F1F5F2",bordercolor=c["border"])
        s.configure("Nav.TButton",background="#EAF1EB",foreground=c["text"],bordercolor="#EAF1EB",anchor="w",padding=(14,10),font=THAI_FONT_BOLD)
        s.map("Nav.TButton",background=[("active","#DDE9DF")])
        s.configure("ActiveNav.TButton",background="#D1E5D7",foreground="#214C38",bordercolor="#D1E5D7",anchor="w",padding=(14,10),font=THAI_FONT_BOLD)
        s.map("ActiveNav.TButton",background=[("active","#C5DECF")])
        s.configure("Treeview",background="white",fieldbackground="white",foreground=c["text"],bordercolor=c["border"],relief="flat",font=THAI_FONT_NORMAL)
        s.configure("Treeview.Heading",background="#EAF1EB",foreground=c["header_bg"],font=THAI_FONT_BOLD,relief="flat",padding=(6,7))
        s.map("Treeview",background=[("selected",c["tree_selected"])],foreground=[("selected",c["text"])])
        s.configure("TNotebook",background=c["bg"],borderwidth=0,tabmargins=0)
        s.configure("TNotebook.Tab",background="#E6EDE7",foreground=c["text"],padding=(10,7),font=THAI_FONT_BOLD)
        s.map("TNotebook.Tab",background=[("selected","white"),("active","#DCE9DF")])
        s.layout("Sidebar.TNotebook.Tab",[])
        s.configure("Sidebar.TNotebook",borderwidth=0,tabmargins=0)
        s.configure("TScrollbar",background="#E7EEE8",troughcolor="#F4F6F4",bordercolor="#F4F6F4",arrowsize=12)
        self.root.option_add("*TCombobox*Listbox.font",THAI_FONT_NORMAL)
        
        self._apply_zoom()

    def _apply_zoom(self):
        for name,(size,weight) in FONT_SIZES.items():
            self.ui_fonts[name].configure(size=max(8,round(size*self.zoom/100)),weight=weight)
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
            font.nametofont(name,root=self.root).configure(family=self.font_family,size=max(8,round(12*self.zoom/100)))
        self.row_px=self.ui_fonts[THAI_FONT_NORMAL].metrics("linespace")
        self.scale=max(.85,self.row_px/19)
        self.style.configure("Treeview",rowheight=max(30,round(self.row_px*1.55)))
        # Windows high DPI: width follows actual font metrics, not fixed pixels.
        for tree,columns in self._table_specs:
            if tree.winfo_exists():
                self._size_table(tree,columns)
        for callback in self._responsive:
            callback()
        if getattr(self,"fig",None) is not None:
            self.draw_charts()

    def set_zoom(self,value):
        n=int(str(value).replace("%",""))
        if n not in ZOOMS:
            return
        self.zoom=n
        if hasattr(self,"zoom_var"): self.zoom_var.set(f"{n}%")
        self._apply_zoom()
        try:
            save_zoom(self.zoom_path,n)
        except OSError:
            logging.warning("UI preferences could not be saved")

    def create_header(self):
        header=ttk.Frame(self.root,padding=(16,6,16,6))
        header.pack(fill="x")
        brand=ttk.Frame(header)
        brand.pack(side="left")
        ttk.Label(brand,text="SpareTrack",style="Title.TLabel",font=THAI_FONT_TITLE).pack(anchor="w")
        self.source_label=ttk.Label(brand,text="Maintenance inventory · Portfolio demo",style="Muted.TLabel")
        self.source_label.pack(anchor="w")
        tools=ttk.Frame(header)
        tools.pack(side="right",anchor="e")
        self.zoom_var=tk.StringVar(value=f"{self.zoom}%")
        ttk.Label(tools,text="Text size",style="Muted.TLabel").grid(row=0,column=0,padx=(0,5),sticky="e")
        zoom=ttk.Combobox(tools,textvariable=self.zoom_var,values=[f"{z}%" for z in ZOOMS],state="readonly",width=5,font=THAI_FONT_SMALL)
        zoom.grid(row=0,column=1,sticky="e")
        zoom.bind("<<ComboboxSelected>>",lambda _: self.set_zoom(self.zoom_var.get()))
        self.refresh_toggle_var=tk.BooleanVar(value=True)
        self.refresh_toggle_btn=ttk.Button(tools,text="Auto refresh: ON",command=self.toggle_auto_refresh)
        self.refresh_toggle_btn.grid(row=1,column=0,pady=(5,0),padx=(0,5))
        ttk.Button(tools,text="Sync Excel",command=self.sync_to_excel).grid(row=1,column=1,pady=(5,0),sticky="ew")
        self.count_label=ttk.Label(brand,text=f"{len(self.df)} รายการ",style="Muted.TLabel")
        # Kept as an update target, shown in footer instead of squeezing header.
        self.count_label.pack(anchor="w")
        self._page_headings=[]
        self.root.bind("<Configure>",lambda e:self._compact_header() if e.widget is self.root else None,add="+")
        self._responsive.append(self._compact_header)
        ttk.Separator(self.root).pack(fill="x")

    def _compact_header(self):
        compact=self.root.winfo_height()<720
        if getattr(self,"_compact_mode",None)==compact:return
        self._compact_mode=compact
        if compact:self.count_label.pack_forget()
        else:self.count_label.pack(anchor="w")
        for title,subtitle in self._page_headings:
            title.configure(font=THAI_FONT_HEADER if compact else THAI_FONT_TITLE)
            if compact:subtitle.pack_forget()
            else:subtitle.pack(anchor="w")

    def create_notebook(self):
        self.workspace=ttk.Frame(self.root,padding=(10,10))
        self.workspace.pack(fill="both",expand=True)
        self.sidebar=ttk.Frame(self.workspace,style="Side.TFrame",padding=10)
        self.notebook=ttk.Notebook(self.workspace,style="Sidebar.TNotebook")
        self.nav_buttons=[]
        self.create_tab1()
        self.create_tab2()
        self.create_tab3()
        self.create_tab4()
        self.create_advanced_pages()
        for label,target in [("Dashboard",self.tab4),("Inventory",self.tab1),("Withdrawal",self.tab2),("Stock control",self.tab3),("Stock in",self.movement_tab),("Analytics",self.analytics_tab),("Data tools",self.tools_tab)]:
            b=ttk.Button(self.sidebar,text=label,style="Nav.TButton",command=lambda t=target:self.notebook.select(t))
            self.nav_buttons.append((b,target))
        self.notebook.bind("<<NotebookTabChanged>>",self._nav_selected)
        self.workspace.bind("<Configure>",lambda _: self._layout_shell())
        self._responsive.append(self._layout_shell)
        self._layout_shell()
        # Existing program opened Inventory; redesign starts with the overview.
        self.notebook.select(self.tab4)
        self._nav_selected()

    def _nav_selected(self,event=None):
        selected=self.notebook.select()
        for button,tab in self.nav_buttons:
            button.configure(style="ActiveNav.TButton" if str(tab)==selected else "Nav.TButton")

    def _layout_shell(self):
        if not hasattr(self,"workspace"):
            return
        width=max(self.workspace.winfo_width(),self.root.winfo_width())
        horizontal=width<round(940*self.scale)
        mode="horizontal" if horizontal else "vertical"
        if getattr(self,"_shell_mode",None)==mode:
            return
        self._shell_mode=mode
        for w,_ in self.nav_buttons: w.grid_forget()
        self.sidebar.grid_forget()
        self.notebook.grid_forget()
        for col in range(7):
            self.sidebar.columnconfigure(col,weight=0)
            self.workspace.columnconfigure(col,weight=0)
        self.workspace.rowconfigure(0,weight=0)
        self.workspace.rowconfigure(1,weight=0)
        if horizontal:
            self.sidebar.grid(row=0,column=0,sticky="ew",pady=(0,8))
            self.notebook.grid(row=1,column=0,sticky="nsew")
            self.workspace.rowconfigure(1,weight=1)
            self.workspace.columnconfigure(0,weight=1)
            for i,(b,_) in enumerate(self.nav_buttons):
                self.sidebar.columnconfigure(i%4,weight=1)
                b.grid(row=i//4,column=i%4,sticky="ew",padx=2,pady=2)
        else:
            self.sidebar.grid(row=0,column=0,sticky="ns",padx=(0,10))
            self.notebook.grid(row=0,column=1,sticky="nsew")
            self.workspace.rowconfigure(0,weight=1)
            self.workspace.columnconfigure(1,weight=1)
            self.sidebar.columnconfigure(0,weight=1)
            for i,(b,_) in enumerate(self.nav_buttons):
                b.grid(row=i,column=0,sticky="ew",pady=3)

    def _page(self,title,subtitle):
        outer=ttk.Frame(self.notebook,padding=(4,2))
        self.notebook.add(outer,text=title)
        header=ttk.Frame(outer)
        header.pack(fill="x",pady=(0,10))
        title_label=ttk.Label(header,text=title,style="Title.TLabel",font=THAI_FONT_TITLE)
        title_label.pack(anchor="w")
        sub_label=ttk.Label(header,text=subtitle,style="Muted.TLabel")
        sub_label.pack(anchor="w")
        self._page_headings.append((title_label,sub_label))
        self._compact_mode=None
        return outer

    def _size_table(self,tree,cols):
        visible=tree["displaycolumns"]
        visible=tuple(tree["columns"]) if visible==("#all",) else tuple(visible)
        specs={key:max(round(width*self.scale),self.ui_fonts[THAI_FONT_BOLD].measure(label)+24) for key,label,width in cols}
        minimums={key:specs[key] for key in visible}
        weights={key:(4 if key in ("descriptions","detail","reason") else 2 if key in ("brand","sub_component","withdraw_by") else 1) for key in visible}
        widths=allocate_widths(minimums,weights,max(0,tree.winfo_width()-4))
        for key in specs:
            tree.column(key,width=widths.get(key,specs[key]),minwidth=specs[key],stretch=False)

    def _sort_table(self, tree, key, toggle=True):
        previous=self._table_sorts.get(tree)
        reverse=not previous[1] if toggle and previous and previous[0]==key else (previous[1] if not toggle and previous else False)
        self._table_sorts[tree]=(key,reverse)
        numeric_columns=set(COUNTS)|set(PRICES)|{"quantity","price","total_price","min","max","delta","before_qty","after_qty","unit_cost","usage_value","share","forecast","reorder_point","suggested_qty"}
        children=tree.get_children("")
        if not children:return
        ordered=sorted(children,key=lambda item:sort_key(tree.set(item,key),key in numeric_columns),reverse=reverse)
        for i,item in enumerate(ordered):tree.move(item,"",i)

    def _restore_sort(self, tree):
        if tree in self._table_sorts:self._sort_table(tree,self._table_sorts[tree][0],False)

    def refresh_tree1(self,*args,**kwargs):
        super().refresh_tree1(*args,**kwargs)
        if getattr(self,"tree1",None):self._restore_sort(self.tree1)

    def refresh_tree2(self,*args,**kwargs):
        super().refresh_tree2(*args,**kwargs)
        if getattr(self,"tree2",None):self._restore_sort(self.tree2)

    def display_stock_data(self,*args,**kwargs):
        super().display_stock_data(*args,**kwargs)
        if getattr(self,"tree3",None):self._restore_sort(self.tree3)

    def _select_column_group(self):
        self.tree1.configure(displaycolumns=COLUMN_GROUPS[self.column_group.get()])
        self._size_table(self.tree1,next(cols for tree,cols in self._table_specs if tree is self.tree1))

    def _table(self,parent,cols,height=6,fill_view=None):
        frame=ttk.Frame(parent,style="Card.TFrame")
        frame.pack(fill="both",expand=True)
        tree=ttk.Treeview(frame,columns=[key for key,_,_ in cols],show="headings",height=height,selectmode="browse")
        vertical=ttk.Scrollbar(frame,orient="vertical",command=tree.yview)
        horizontal=ttk.Scrollbar(frame,orient="horizontal",command=tree.xview)
        tree.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
        tree.grid(row=0,column=0,sticky="nsew")
        vertical.grid(row=0,column=1,sticky="ns")
        horizontal.grid(row=1,column=0,sticky="ew")
        frame.rowconfigure(0,weight=1)
        frame.columnconfigure(0,weight=1)
        frame.configure(width=400)
        # The tree is constrained by the viewport, not by sum of column widths.
        frame.grid_propagate(False)
        def size_frame():
            minimum=round(self.style.lookup("Treeview","rowheight") or 30)*(height+1)+34
            if fill_view is not None and fill_view.winfo_height()>100:
                minimum=max(minimum,fill_view.winfo_height()-round(210*self.scale))
            frame.configure(height=minimum)
        self._responsive.append(size_frame)
        if fill_view is not None:fill_view.bind("<Configure>",lambda _:size_frame(),add="+")
        size_frame()
        for key,label,width in cols:
            tree.heading(key,text=label,command=lambda k=key:self._sort_table(tree,k))
            tree.column(key,anchor="w" if key in ("item_no","descriptions","sub_component","brand","note","reason","detail","action") else "center")
        self._table_specs.append((tree,cols))
        tree.bind("<Configure>",lambda _:self._size_table(tree,cols),add="+")
        self._size_table(tree,cols)
        return tree

    def _field_grid(self,parent,fields,limit=4):
        """Move field widgets between columns on resize, retaining input values."""
        boxes=[]
        for label,key in fields:
            box=ttk.Frame(parent,style="Card.TFrame")
            ttk.Label(box,text=label,style="Card.TLabel",font=THAI_FONT_SMALL).pack(anchor="w",pady=(0,3))
            e=ttk.Entry(box,width=12,font=THAI_FONT_NORMAL)
            e.pack(fill="x")
            self.entries[key]=e
            boxes.append(box)
        def reflow(event=None):
            width=max(parent.winfo_width(),100)
            n=max(1,min(limit,int(width/max(140*self.scale,130))))
            if getattr(parent,"_field_columns",None)==n:
                return
            parent._field_columns=n
            for j in range(limit): parent.columnconfigure(j,weight=0)
            for j in range(n): parent.columnconfigure(j,weight=1,uniform="fields")
            for i,box in enumerate(boxes):
                box.grid(row=i//n,column=i%n,sticky="ew",padx=5,pady=6)
        parent.bind("<Configure>",reflow)
        self._responsive.append(reflow)
        reflow()
        return boxes

    def _filters(self,parent,stock=False):
        top=ttk.Frame(parent,style="Card.TFrame")
        top.pack(fill="x",pady=(0,7))
        prefix="stock_" if stock else ""
        callback=self.apply_stock_search_filter if stock else self.apply_search_filter
        if stock:
            for key in ("item","type","brand"):
                setattr(self,f"stock_filter_{key}_var",tk.StringVar(value="ทั้งหมด"))
            self.stock_search_var=tk.StringVar()
        for i,(key,label) in enumerate([("item","SKU"),("type","ส่วนประกอบ"),("brand","Brand")]):
            group=ttk.Frame(top,style="Card.TFrame")
            group.grid(row=0,column=i,padx=4,sticky="ew")
            top.columnconfigure(i,weight=1)
            ttk.Label(group,text=label,style="CardMuted.TLabel").pack(anchor="w")
            var=getattr(self,prefix+"filter_"+key+"_var")
            combo=ttk.Combobox(group,textvariable=var,values=["ทั้งหมด"],width=7,state="readonly")
            combo.pack(fill="x")
            combo.bind("<<ComboboxSelected>>",lambda _:callback())
            setattr(self,prefix+"filter_"+key+"_combo",combo)
        line=ttk.Frame(parent,style="Card.TFrame")
        line.pack(fill="x",pady=(0,7))
        var=getattr(self,prefix+"search_var")
        field=ttk.Entry(line,textvariable=var,width=12,font=THAI_FONT_NORMAL)
        field.pack(side="left",fill="x",expand=True,padx=(0,5))
        field.bind("<Return>",lambda _:callback())
        setattr(self,prefix+"search_entry",field)
        ttk.Button(line,text="ค้นหา",command=callback,style="Primary.TButton").pack(side="left",padx=3)
        ttk.Button(line,text="Reset",command=self.reset_stock_search_filter if stock else self.reset_search_filter).pack(side="left")

    def create_tab1(self):
        self.tab1=self._page("Inventory","ทะเบียนอะไหล่ • ค้นหาและจัดการข้อมูล")
        # A page-level scrollbar keeps every control reachable even at 150% zoom.
        self.inventory_page=ScrollCard(self.tab1,bg=self.colors["bg"])
        self.inventory_page.pack(fill="both",expand=True)
        card=ttk.Frame(self.inventory_page.inner,style="Card.TFrame",padding=8)
        card.pack(fill="x")
        self.editor_window=tk.Toplevel(self.root)
        self.editor_window.withdraw()
        self.editor_window.title("SpareTrack · Part editor")
        self.editor_window.transient(self.root)
        self.editor_window.protocol("WM_DELETE_WINDOW",self._hide_editor)
        self.editor_window.bind("<Escape>",lambda _:self._hide_editor())
        editor=ttk.Frame(self.editor_window,style="Card.TFrame",padding=14)
        editor.pack(fill="both",expand=True)
        self._filters(card)
        toolbar=ttk.Frame(card,style="Card.TFrame")
        toolbar.pack(fill="x",pady=(0,7))
        ttk.Label(toolbar,text="Table view",style="CardMuted.TLabel").pack(side="left",padx=(0,6))
        self.column_group=tk.StringVar(value="Overview")
        view=ttk.Combobox(toolbar,textvariable=self.column_group,values=list(COLUMN_GROUPS),state="readonly",width=14)
        view.pack(side="left")
        view.bind("<<ComboboxSelected>>",lambda _:self._select_column_group())
        ttk.Button(toolbar,text="Edit / View",command=self._jump_to_editor,style="Primary.TButton").pack(side="right",padx=(5,0))
        ttk.Button(toolbar,text="+ New part",command=self._new_editor,style="Primary.TButton").pack(side="right",padx=(5,0))
        ttk.Button(toolbar,text="Import Excel",command=self.import_excel).pack(side="right",padx=(5,0))
        ttk.Button(toolbar,text="Export",command=self.export_to_excel).pack(side="right")
        widths={"item_no":100,"sub_component":110,"brand":145,"descriptions":200,"balance":75,"min_stock":55,"max_stock":55,"note":200}
        cols=[(key,COLUMN_LABELS[key],widths.get(key,105 if key in PRICES else 65)) for key in TABLE_COLUMNS]
        self.tree1=self._table(card,cols,height=8,fill_view=self.inventory_page.canvas)
        self.tree1.configure(displaycolumns=CORE_COLUMNS)
        self.tree1.bind("<<TreeviewSelect>>",self.on_tree_select)
        self.tree1.bind("<Double-1>",lambda _:self._jump_to_editor())
        self.inventory_editor=editor
        heading=ttk.Frame(editor,style="Card.TFrame")
        heading.pack(fill="x",pady=(0,5))
        self.edit_title=ttk.Label(heading,text="Part editor · New",style="Section.TLabel")
        self.edit_title.pack(side="left")
        ttk.Button(heading,text="New / Clear",command=self.cancel_edit).pack(side="right")
        ttk.Button(heading,text="Back to list",command=self._hide_editor).pack(side="right",padx=5)
        buttons=ttk.Frame(editor,style="Card.TFrame")
        buttons.pack(side="bottom",fill="x",pady=(6,0))
        self.btn_add=ttk.Button(buttons,text="Add part",command=self.add_item_from_form,style="Primary.TButton")
        self.btn_add.pack(side="left",padx=(0,6))
        self.btn_update=ttk.Button(buttons,text="Save changes",command=self.update_item_from_form,style="Primary.TButton",state="disabled")
        self.btn_update.pack(side="left",padx=4)
        self.btn_cancel_edit=ttk.Button(buttons,text="Cancel",command=self.cancel_edit,state="disabled")
        self.btn_cancel_edit.pack(side="left",padx=4)
        ttk.Button(buttons,text="Delete",command=self.delete_item,style="Danger.TButton").pack(side="right")
        self.entries={}
        book=ttk.Notebook(editor,height=round(215*self.scale))
        book.pack(fill="both",expand=True)
        
        groups=[("General",[(COLUMN_LABELS[k],k) for k in CORE_COLUMNS+("note",)]),
                ("Machines",[(COLUMN_LABELS[k],k) for k in tuple(MACHINES)+("total_usage","has_spare")]),
                ("Supplier quotes",[(COLUMN_LABELS[k],k) for k in PRICES])]
        for title,fields in groups:
            panel=ScrollCard(book)
            book.add(panel,text=title)
            self._field_grid(panel.inner,fields,limit=4)
            if title=="General":
                self.desc_entry=self.entries["descriptions"]
                ttk.Button(panel.inner,text="Copy description",command=self.copy_description).grid(row=99,column=0,sticky="w",pady=4)
        images=ScrollCard(book)
        book.add(images,text="Photos")
        line=ttk.Frame(images.inner,style="Card.TFrame")
        line.pack(fill="x")
        for label,cmd in [("Add photo",self.add_image),("Open",lambda:self.view_image_slider(0)),("Remove",self.delete_selected_image)]:
            ttk.Button(line,text=label,command=cmd).pack(side="left",padx=3)
        self.image_listbox=tk.Listbox(images.inner,height=4,font=THAI_FONT_NORMAL,bg="white",fg=self.colors["text"],selectbackground=self.colors["tree_selected"],highlightthickness=1,highlightbackground=self.colors["border"])
        self.image_listbox.pack(fill="both",expand=True,pady=8)
        self.refresh_tree1()
        self.load_filter_options()

    def _jump_to_editor(self):
        if self.editor_window.state()=="withdrawn":
            w=min(round(900*self.scale),self.root.winfo_screenwidth()-60)
            h=min(round(620*self.scale),self.root.winfo_screenheight()-100)
            self.editor_window.geometry(f"{w}x{h}+{max(0,min(self.root.winfo_x()+30,self.root.winfo_screenwidth()-w-20))}+{max(0,min(self.root.winfo_y()+30,self.root.winfo_screenheight()-h-60))}")
        self.editor_window.deiconify()
        self.editor_window.lift()
        self.editor_window.focus_set()
        self.editor_window.update_idletasks()
        self.editor_window.grab_set()

    def _hide_editor(self):
        # Closing the window leaves its input widgets and draft intact.
        if self.editor_window.grab_current()==self.editor_window:self.editor_window.grab_release()
        self.editor_window.withdraw()

    def _new_editor(self):
        self.cancel_edit()
        self._jump_to_editor()

    def create_tab2(self):
        self.tab2=self._page("Withdrawal","เบิกอะไหล่ • ประวัติและเอกสาร")
        self.withdraw_page=ScrollCard(self.tab2,bg=self.colors["bg"])
        self.withdraw_page.pack(fill="both",expand=True)
        upper=ttk.Frame(self.withdraw_page.inner,padding=8,style="Card.TFrame")
        lower=ttk.Frame(self.withdraw_page.inner,padding=8,style="Card.TFrame")
        upper.pack(fill="x")
        lower.pack(fill="x",pady=(12,0))
        actions=ttk.Frame(upper,style="Card.TFrame")
        actions.pack(fill="x")
        ttk.Label(actions,text="New withdrawal",style="Section.TLabel",font=THAI_FONT_HEADER).pack(side="left")
        for label,cmd in [("Schedule",self.setup_auto_round),("Close period",self.close_period),("Report",self.generate_period_report)]:
            ttk.Button(actions,text=label,command=cmd).pack(side="right",padx=3)
        form=ttk.Frame(upper,style="Card.TFrame",padding=6)
        form.pack(fill="x",pady=5)
        ttk.Label(form,text="SKU / Description",style="CardMuted.TLabel").grid(row=0,column=0,sticky="w",padx=4)
        self.withdraw_search_var=tk.StringVar()
        line=ttk.Frame(form,style="Card.TFrame")
        line.grid(row=1,column=0,columnspan=2,sticky="ew",padx=4,pady=(0,8))
        self.withdraw_search_entry=ttk.Entry(line,textvariable=self.withdraw_search_var,width=12)
        self.withdraw_search_entry.pack(side="left",expand=True,fill="x")
        self.withdraw_search_entry.bind("<KeyRelease>",self.on_search_description)
        self.withdraw_search_entry.bind("<Return>",self.on_search_enter)
        ttk.Button(line,text="Paste",command=self.paste_to_search).pack(side="left",padx=4)
        ttk.Button(line,text="Clear",command=self.clear_search).pack(side="left")
        for i,(key,label,val) in enumerate([("quantity","จำนวน", ""),("price","ราคาต่อหน่วย (THB)",""),("user","ผู้เบิก",self.current_user),("reason","เหตุผล","")]):
            r=2+i//2*2;c=i%2
            ttk.Label(form,text=label,style="CardMuted.TLabel").grid(row=r,column=c,sticky="w",padx=4)
            var=tk.StringVar(value=val)
            setattr(self,f"withdraw_{key}_var",var)
            entry=ttk.Entry(form,textvariable=var,width=12)
            entry.grid(row=r+1,column=c,sticky="ew",padx=4,pady=(0,7))
            setattr(self,f"withdraw_{key}_entry",entry)
        self.withdraw_quantity_entry.bind("<KeyRelease>",self.validate_quantity)
        form.columnconfigure(0,weight=1);form.columnconfigure(1,weight=1)
        controls=ttk.Frame(form,style="Card.TFrame")
        controls.grid(row=7,column=0,columnspan=2,sticky="ew",pady=3)
        ttk.Button(controls,text="Withdraw + PDF",style="Primary.TButton",command=self.confirm_withdraw).pack(side="left",padx=4)
        ttk.Button(controls,text="Reset form",command=self.clear_withdraw_form).pack(side="left",padx=4)
        summary=ttk.Frame(form,style="Outline.TFrame",padding=10)
        summary.grid(row=6,column=0,columnspan=2,sticky="ew",padx=4,pady=7)
        ttk.Label(summary,text="Withdrawal summary",style="Section.TLabel").pack(anchor="w")
        self.preview_text=tk.StringVar(value="Search for one part and enter a quantity.")
        ttk.Label(summary,textvariable=self.preview_text,style="Card.TLabel",wraplength=500).pack(anchor="w",pady=(5,0))
        for var in (self.selected_item_var,self.withdraw_quantity_var,self.withdraw_price_var):
            var.trace_add("write",lambda *_:self._update_withdrawal_preview())
        ttk.Label(form,textvariable=self.selected_item_var,style="CardMuted.TLabel",wraplength=380).grid(row=8,column=0,columnspan=2,sticky="w",padx=4,pady=5)
        detail=ttk.Frame(form,style="Card.TFrame")
        detail.grid(row=9,column=0,columnspan=2,sticky="ew",padx=4)
        self.detail_text=tk.Text(detail,height=4,width=20,font=THAI_FONT_NORMAL,wrap="word",state="disabled",bg="#F3F6F3",fg=self.colors["text"],relief="flat",padx=8,pady=8)
        self.detail_text.pack(side="left",fill="both",expand=True)
        ds=ttk.Scrollbar(detail,orient="vertical",command=self.detail_text.yview);ds.pack(side="right",fill="y")
        self.detail_text.configure(yscrollcommand=ds.set)
        hist=ttk.Frame(lower,style="Card.TFrame");hist.pack(fill="x",pady=(0,7))
        ttk.Label(hist,text="Withdrawal history",style="Section.TLabel",font=THAI_FONT_HEADER).pack(side="left")
        for label,cmd in [("Reprint PDF",self.reprint_requisition),("Export",self.export_history_to_excel),("Refresh",lambda:(self.load_data(),self.refresh_tree2()))]:
            ttk.Button(hist,text=label,command=cmd).pack(side="right",padx=3)
        cols=[("item_no","SKU",115),("sub_component","ส่วนประกอบ",120),("brand","Brand",160),("descriptions","Description",205),("quantity","Qty",65),("withdraw_date","Date",165),("withdraw_by","ผู้เบิก",125),("reason","เหตุผล",175),("status","Status",85),("price","Unit price",105),("total_price","Total",105)]
        self.tree2=self._table(lower,cols,height=5)
        self.tree2.bind("<<TreeviewSelect>>",self.on_tree2_select)
        self.refresh_tree2()
        self.clear_withdraw_form()
        self._update_withdrawal_preview()

    def _update_withdrawal_preview(self):
        if not hasattr(self,"preview_text"):return
        selected=self.selected_item_var.get()
        if " - " not in selected:
            self.preview_text.set("Search for one part and enter a quantity.")
            return
        sku=selected.split(" - ",1)[0]
        rows=self.df[self.df["item_no"]==sku] if not self.df.empty else self.df
        if rows.empty:
            self.preview_text.set("Part no longer exists. Search again.")
            return
        balance=int(rows.iloc[0]["balance"])
        try:
            preview=withdrawal_preview(balance,self.withdraw_quantity_var.get(),self.withdraw_price_var.get())
            self.preview_text.set(f"{sku}  •  Balance: {balance:,}   →   After withdrawal: {preview['after']:,}\nQuantity: {preview['quantity']:,}   ×   ฿{preview['price']:,.2f}    |    Total ฿{preview['total']:,.2f} (estimate)")
        except ValidationError as e:
            self.preview_text.set(f"{sku}  •  Available: {balance:,} units\n{e}")

    def refresh_all(self):
        super().refresh_all()
        self._update_withdrawal_preview()
        self.refresh_advanced()

    def create_tab3(self):
        self.tab3=self._page("Stock control","ตรวจสอบยอดคงเหลือ • ติดตามสถานะการสั่งซื้อ")
        self.stock_page=ScrollCard(self.tab3,bg=self.colors["bg"])
        self.stock_page.pack(fill="both",expand=True)
        card=ttk.Frame(self.stock_page.inner,style="Card.TFrame",padding=8)
        card.pack(fill="x")
        self._filters(card,stock=True)
        row=ttk.Frame(card,style="Card.TFrame");row.pack(fill="x",pady=(0,8))
        self.current_stock_filter="all"
        for i,(attr,label,key) in enumerate([("total_stock_btn","ทั้งหมด","all"),("normal_stock_btn","ปกติ","normal"),("low_stock_btn","ต่ำกว่า Min","low"),("out_stock_btn","หมดสต็อก","out"),("over_stock_btn","เกิน Max","over")]):
            b=ttk.Button(row,text=label,command=lambda k=key:self.filter_stock_by_status(k))
            b.grid(row=i//3,column=i%3,sticky="ew",padx=3,pady=3)
            row.columnconfigure(i%3,weight=1)
            setattr(self,attr,b)
            if not hasattr(self,"stock_status_buttons"):self.stock_status_buttons={}
            self.stock_status_buttons[key]=b
        order_btn=ttk.Button(row,text="Order status",command=self.edit_order_status,style="Primary.TButton")
        def layout_status(event=None):
            n=6 if row.winfo_width()>=round(850*self.scale) else 3
            if getattr(row,"_num",None)==n:return
            row._num=n
            for i in range(6):row.columnconfigure(i,weight=0)
            for i in range(n):row.columnconfigure(i,weight=1,uniform="status")
            for i,b in enumerate([*self.stock_status_buttons.values(),order_btn]):
                b.grid(row=i//n,column=i%n,sticky="ew",padx=3,pady=3)
        row.bind("<Configure>",layout_status)
        self._responsive.append(layout_status)
        layout_status()
        cols=[("item_no","SKU",100),("sub_component","ส่วนประกอบ",110),("brand","Brand",145),("descriptions","Description",190),("balance","คงเหลือ",75),("min_stock","Min",55),("max_stock","Max",55),("status","Status",115)]
        self.tree3=self._table(card,cols,height=8,fill_view=self.stock_page.canvas)
        self.check_stock()

    def create_tab4(self):
        self.tab4=self._page("Overview","ภาพรวมสต็อกและกิจกรรมล่าสุด")
        self.main_container=ScrollCard(self.tab4,bg=self.colors["bg"])
        self.main_container.pack(fill="both",expand=True)
        content=self.main_container.inner
        content.configure(style="Canvas.TFrame")
        self.kpi_frame=ttk.Frame(content,style="Canvas.TFrame");self.kpi_frame.pack(fill="x")
        self.metric_cards={}
        metrics=[("total","อะไหล่ทั้งหมด","SKU",self.colors["accent"]),("value","มูลค่าสต็อก","THB",self.colors["accent"]),("below_min","ต่ำกว่า Min","SKU",self.colors["pending"]),("out_stock","หมดสต็อก","SKU",self.colors["warning"]),("pending","รายการเบิก Active","Transactions",self.colors["pending"]),("monthly","การเบิกเดือนนี้","Transactions",self.colors["accent"])]
        for key,title,unit,color in metrics:
            card=tk.Frame(self.kpi_frame,bg="white",highlightbackground=self.colors["border"],highlightthickness=1,padx=13,pady=11)
            tk.Label(card,text=title,font=THAI_FONT_NORMAL,bg="white",fg=self.colors["muted"]).pack(anchor="w")
            card.value_label=tk.Label(card,text="0",font=THAI_FONT_XLARGE,bg="white",fg=color)
            card.value_label.pack(anchor="w")
            tk.Label(card,text=unit,font=THAI_FONT_SMALL,bg="white",fg=self.colors["muted"]).pack(anchor="w")
            self.metric_cards[key]=card
        def reflow(event=None):
            w=max(self.kpi_frame.winfo_width(),100)
            n=6 if w>=round(1230*self.scale) else (3 if w>=round(730*self.scale) else (2 if w>=round(400*self.scale) else 1))
            if getattr(self,"_metric_columns",None)==n:return
            self._metric_columns=n
            for j in range(6):self.kpi_frame.columnconfigure(j,weight=0)
            for j in range(n):self.kpi_frame.columnconfigure(j,weight=1,uniform="metric")
            for i,card in enumerate(self.metric_cards.values()):card.grid(row=i//n,column=i%n,padx=6,pady=6,sticky="nsew")
        self.kpi_frame.bind("<Configure>",reflow)
        self._responsive.append(reflow)
        reflow()
        analytics=ttk.Frame(content,style="Canvas.TFrame")
        analytics.pack(fill="x",pady=(12,4))
        ttk.Label(analytics,text="Stock & usage analytics",style="Header.TLabel").pack(side="left")
        self.chart_period=tk.StringVar(value="All time")
        period=ttk.Combobox(analytics,textvariable=self.chart_period,values=PERIODS,state="readonly",width=15)
        period.pack(side="right")
        ttk.Label(analytics,text="Withdrawal charts:",style="Muted.TLabel").pack(side="right",padx=8)
        period.bind("<<ComboboxSelected>>",lambda _:self.draw_charts())
        self.left_panel=ttk.Frame(content,style="Canvas.TFrame")
        self.left_panel.pack(fill="x")
        self.chart_canvases=[]
        axes=[]
        for i in range(4):
            frame=tk.Frame(self.left_panel,bg="white",highlightbackground=self.colors["border"],highlightthickness=1,padx=6,pady=5)
            figure=Figure(figsize=(4,2.5),dpi=100,facecolor="white")
            figure.subplots_adjust(left=.23,right=.92,bottom=.24,top=.86)
            ax=figure.subplots()
            canvas=FigureCanvasTkAgg(figure,master=frame)
            canvas.get_tk_widget().configure(width=220,height=200,highlightthickness=0)
            canvas.get_tk_widget().pack(fill="both",expand=True)
            self.chart_canvases.append((frame,figure,canvas))
            axes.append(ax)
        self.ax1,self.ax2,self.ax3,self.ax4=axes
        self.fig=self.chart_canvases[0][1]
        self.canvas=self.chart_canvases[0][2]
        def layout_charts(event=None):
            w=self.left_panel.winfo_width()
            n=2 if w>=round(620*self.scale) else 1
            if getattr(self.left_panel,"_num",None)==n:return
            self.left_panel._num=n
            for j in range(4):self.left_panel.columnconfigure(j,weight=0)
            for j in range(n):self.left_panel.columnconfigure(j,weight=1,uniform="charts")
            for i,(frame,_,_) in enumerate(self.chart_canvases):
                frame.grid(row=i//n,column=i%n,sticky="nsew",padx=6,pady=6)
        self.left_panel.bind("<Configure>",layout_charts)
        self._responsive.append(layout_charts)
        layout_charts()
        ttk.Label(content,text="Stock alerts",style="Header.TLabel",font=THAI_FONT_HEADER).pack(anchor="w",pady=(12,6))
        urgent=ttk.Frame(content,style="Card.TFrame");urgent.pack(fill="x")
        self.urgent_tree=self._table(urgent,[("item_no","SKU",115),("descriptions","Description",220),("balance","Balance",75),("min_stock","Min",65),("brand","Brand",125),("status","Status",140)],height=4)
        ttk.Label(content,text="Recent activity",style="Header.TLabel",font=THAI_FONT_HEADER).pack(anchor="w",pady=(12,6))
        activity=ttk.Frame(content,style="Card.TFrame");activity.pack(fill="x")
        self.tree_activity=self._table(activity,[("time","Time",170),("operator","Operator",130),("action","Action",150),("detail","Detail",280)],height=5)
        self.update_dashboard()

    def draw_charts(self):
        if self.fig is None:return
        stats=self.db.get_stock_status_summary()
        tx=period_transactions(self.transaction_df,self.chart_period.get())
        palette=["#5B9479","#D5A35B","#C96C60","#9EAAA0"]
        fs=max(8,round(10*self.zoom/100))
        for ax in [self.ax1,self.ax2,self.ax3,self.ax4]:
            ax.clear()
            ax.spines[["top","right"]].set_visible(False)
            ax.spines[["bottom","left"]].set_color("#DCE5DE")
            ax.tick_params(axis="both",labelsize=fs-1,colors="#63766C")
        a=self.ax1
        values=[stats[k] for k in ("normal","low","out","over")]
        if sum(values):
            a.pie(values,colors=palette,startangle=90,wedgeprops={"width":.37,"edgecolor":"white"},
                  labels=[f"{k} {v}" for k,v in zip(("Normal","Low","Out","Over"),values)],textprops={"fontsize":fs-1})
            a.text(0,0,str(sum(values)),ha="center",va="center",fontsize=fs+5,fontweight="bold",color="#203F35")
        else:
            a.text(.5,.5,"No parts",transform=a.transAxes,ha="center",va="center")
            a.set_axis_off()
        a.set_title("Stock status",loc="left",fontsize=fs+1,fontweight="bold",color="#203F35")
        
        self.ax2.set_title("Most withdrawn",loc="left",fontsize=fs+1,fontweight="bold",color="#203F35")
        self.ax3.set_title("Parts by category",loc="left",fontsize=fs+1,fontweight="bold",color="#203F35")
        self.ax4.set_title("Recent withdrawals",loc="left",fontsize=fs+1,fontweight="bold",color="#203F35")
        if not tx.empty:
            top=tx.groupby("item_no")["quantity"].sum().nlargest(5).sort_values()
            bars=self.ax2.barh(top.index,top.values,color=palette[0])
            self.ax2.bar_label(bars,padding=2,fontsize=fs-1)
            self.ax2.xaxis.set_major_locator(MaxNLocator(integer=True))
            self.ax2.margins(x=.15)
            recent=tx.sort_values("id",ascending=False).head(5).iloc[::-1]
            self.ax4.bar(range(len(recent)),recent.quantity,color="#A5C6AE")
            self.ax4.set_xticks(range(len(recent)),recent.item_no,rotation=25,ha="right",fontsize=fs-2)
        else:
            for ax in (self.ax2,self.ax4):
                ax.text(.5,.5,"No withdrawals",ha="center",va="center",transform=ax.transAxes,color="#63766C")
        if not self.df.empty:
            counts=self.df.sub_component.value_counts().head(15).sort_values()
            self.ax3.barh(counts.index,counts.values,color="#83AD95")
            self.ax3.xaxis.set_major_locator(MaxNLocator(integer=True))
        else:
            self.ax3.text(.5,.5,"No parts",ha="center",va="center",transform=self.ax3.transAxes)
        for ax in (self.ax2,self.ax3,self.ax4):
            ax.set_axisbelow(True)
            ax.grid(axis="y" if ax in (self.ax1,self.ax4) else "x",color="#E8EEE9",linewidth=.6)
        n_categories=min(15,self.df.sub_component.nunique()) if not self.df.empty else 0
        for i,(_,figure,canvas) in enumerate(self.chart_canvases):
            w=canvas.get_tk_widget()
            w.configure(height=max(190,round(max(200,23*n_categories if i==2 else 200)*self.scale)))
            if w.winfo_width()>200:
                canvas.draw_idle()
