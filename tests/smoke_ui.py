"""Real-window smoke test, with disposable demo data and no production access."""
import os
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

with tempfile.TemporaryDirectory() as tmp:
    os.environ["SPARETRACK_DATA_DIR"] = tmp
    import tkinter as tk
    from main import SparePartsApp
    from sparetrack.ui.minimal import COLUMN_GROUPS, FIELDS, ZOOMS, load_zoom
    root = tk.Tk()
    errors = []
    root.report_callback_exception = lambda *args: errors.append(args[1])
    app = SparePartsApp(root)
    app.stop_auto_refresh()
    root.update()
    assert len(app.notebook.tabs()) == 7
    assert len(app.df) == 8
    assert set(app.entries) == set(FIELDS)
    root.state("normal")
    # Geometry change is bounded by the physical display on Windows.
    sizes=[(min(w,root.winfo_screenwidth()),min(h,root.winfo_screenheight()-60))
           for w,h in [(1920,1000),(1320,820),(1024,700),(900,600)]]
    for (w,h),zoom in zip(sizes,[85,100,115,150]):
        root.geometry(f"{w}x{h}+0+0")
        app.set_zoom(zoom)
        root.update()
        assert app.zoom_var.get()==f"{zoom}%"
        assert load_zoom(app.zoom_path)==zoom
        for tab in app.notebook.tabs():
            app.notebook.select(tab)
            root.update()
            assert app.notebook.winfo_height()>0
        app.notebook.select(app.tab1)
        root.update()
        assert app.inventory_page.canvas.bbox("all")[3]>0
        # Scroll to reach editor at compact size and large zoom.
        app._jump_to_editor()
        root.update()
        assert app.editor_window.state() != "withdrawn"
        assert app.editor_window.winfo_viewable()
        app._hide_editor()
        root.update()
        print(f"Responsive layout: requested {w}x{h}, actual {root.winfo_width()}x{root.winfo_height()}, text {zoom}%, {app._shell_mode}")

    app.set_zoom(100)
    root.update()
    for label,cols in COLUMN_GROUPS.items():
        app.column_group.set(label)
        app._select_column_group()
        assert tuple(app.tree1["displaycolumns"])==cols
    app.tree1.selection_set("sku:DEMO-001")
    root.update()
    assert app.entries["item_no"].get()=="DEMO-001"
    app.entries["note"].delete(0,tk.END)
    app.entries["note"].insert(0,"Unsaved draft")
    app.load_data()
    app.refresh_all()
    root.update()
    assert app.entries["note"].get()=="Unsaved draft"
    app._jump_to_editor()
    root.update()
    assert app.entries["note"].get()=="Unsaved draft"
    from PIL import Image
    photo=Path(tmp)/"sample.png"
    Image.new("RGB",(20,20),"#39765D").save(photo)
    app.part_images["DEMO-001"]=[str(photo)]
    app.update_image_listbox("DEMO-001")
    app.view_image_slider()
    root.update()
    assert app.view_window.winfo_viewable()
    app.close_view_window()
    assert app.editor_window.grab_current()==app.editor_window
    app._hide_editor()
    app.cancel_edit()
    assert app.entries["item_no"].get()==""
    app.search_var.set("Bearing")
    app.apply_search_filter()
    root.update()
    assert len(app.tree1.get_children())==1
    app.reset_search_filter()
    app.notebook.select(app.tab2)
    app.withdraw_search_var.set("DEMO-001")
    app.on_search_description(None)
    assert app.selected_item_var.get().startswith("DEMO-001")
    app.withdraw_quantity_var.set("2")
    app.withdraw_price_var.set("180")
    assert "After withdrawal: 16" in app.preview_text.get()
    assert "360.00" in app.preview_text.get()
    app.withdraw_quantity_var.set("999")
    assert "Insufficient stock" in app.preview_text.get()
    assert app.db.get_part_by_item("DEMO-001")["balance"]==18
    app.withdraw_search_var.set("NOT-FOUND")
    app.on_search_description(None)
    assert " - " not in app.selected_item_var.get()
    app.notebook.select(app.tab3)
    app.filter_stock_by_status("out")
    root.update()
    assert len(app.tree3.get_children())==1
    app.reset_stock_search_filter()
    app._sort_table(app.tree3,"balance")
    assert app.tree3.set(app.tree3.get_children()[0],"balance")=="0"
    app._sort_table(app.tree3,"balance")
    assert app.tree3.set(app.tree3.get_children()[0],"balance")=="40"
    app.display_stock_data(app.df)
    assert app.tree3.set(app.tree3.get_children()[0],"balance")=="40"
    app.notebook.select(app.tab4)
    app.chart_period.set("This month")
    app.draw_charts()
    root.update()
    assert len(app.chart_canvases)==4
    # Phase 3: use real controller, patched dialogs only.
    from unittest.mock import patch
    app.notebook.select(app.movement_tab)
    app.receive_vars["sku"].set("DEMO-001")
    app.receive_vars["quantity"].set("4")
    app.receive_vars["price"].set("100")
    app.receive_vars["reason"].set("Smoke test")
    assert "18 → 22" in app.receive_summary.get()
    with patch("sparetrack.ui.advanced.messagebox.askyesno",return_value=True), patch("sparetrack.ui.advanced.messagebox.showinfo"):
        app.confirm_receive()
    root.update()
    assert app.db.get_part_by_item("DEMO-001")["balance"]==22
    app.movement_kind.set("Stock in");app.refresh_movements()
    assert len(app.movement_tree.get_children())==1
    app.notebook.select(app.analytics_tab)
    app.refresh_analytics()
    assert len(app.analytics_tree.get_children())==8
    app.notebook.select(app.tools_tab);app.create_backup_ui()
    assert "Backup saved" in app.tools_result.get()
    root.update()
    assert not errors, errors
    root.destroy()
    print("GUI smoke passed: seven pages, responsive layout, zoom persistence, field groups, draft preservation, search, stock filters, sorting, preview, period charts, popup editor, stock-in, movement ledger, analytics and backup.")
