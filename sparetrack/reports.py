"""PDF reports with complete transaction rows and no stock side effects."""
from xml.sax.saxutils import escape
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pathlib import Path
import os
from .config import output_path
from .database import inventory_value

def styles():
    st = getSampleStyleSheet()
    for folder in [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"]:
        for name in ["tahoma.ttf", "THSarabun.ttf"]:
            p = folder / name
            if p.exists():
                try:
                    pdfmetrics.registerFont(TTFont("LocalThai", str(p)))
                    for s in st.byName.values():
                        s.fontName = "LocalThai"
                    return st
                except Exception:
                    pass
    return st

def para(value, style):
    return Paragraph(escape(str(value)), style)

class ReportGenerator:
    @staticmethod
    def generate_requisition(data, filename=None):
        path = str(filename or output_path("reports", "requisition", ".pdf"))
        st = styles()
        story = [para("SpareTrack | Withdrawal receipt", st["Title"]), Spacer(1, 16)]
        for label,key in [("Transaction","transaction_id"),("Date","withdraw_date"),("SKU","item_no"),("Category","sub_component"),("Brand","brand"),("Description","descriptions"),("Quantity","quantity"),("Operator","withdraw_by"),("Reason","reason"),("Remaining stock","balance"),("Unit price (THB)","price"),("Total (THB)","total_price")]:
            story += [para(f"{label}: {data.get(key,'')}", st["Normal"]), Spacer(1, 8)]
        story += [Spacer(1, 32), para("Issued by: __________________    Received by: __________________", st["Normal"])]
        SimpleDocTemplate(path, pagesize=A4).build(story)
        return path

    @staticmethod
    def generate_period_report(transactions, parts, filename=None):
        path = str(filename or output_path("reports", "withdrawals", ".pdf"))
        st = styles()
        story = [para("SpareTrack | Withdrawal summary (all history)", st["Title"]),
                 para(f"Records: {len(transactions)} | Inventory value (Supplier 1): THB {inventory_value(parts):,.2f}", st["Normal"]),
                 Spacer(1, 16)]
        headers = ["SKU","Date","Quantity","Operator","Reason","Status","Total THB"]
        rows = [[para(x,st["Normal"]) for x in headers]]
        for r in transactions.to_dict("records"):
            rows.append([para(r.get(k,""),st["Normal"]) for k in ["item_no","withdraw_date","quantity","withdraw_by","reason","status","total_price"]])
        table = LongTable(rows, repeatRows=1, colWidths=[85,110,50,100,180,60,80])
        table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#bbd7ca")),("GRID",(0,0),(-1,-1),0.4,colors.grey),("VALIGN",(0,0),(-1,-1),"TOP")]))
        story.append(table)
        SimpleDocTemplate(path,pagesize=landscape(A4)).build(story)
        return path
