"""Canonical spreadsheet import and atomic workbook export."""
from pathlib import Path
from uuid import uuid4
import os
import pandas as pd
from .database import MACHINES, PRICES, ValidationError

def read_import(path):
    df = pd.read_excel(path, dtype={"item_no": str})
    df.columns = [str(c).strip().lower() for c in df.columns]
    if {"item_no", "descriptions"}.issubset(df.columns):
        return df.dropna(how="all")
    # Legacy positional layout: only recognize an explicit Item + Descriptions header.
    raw = pd.read_excel(path, header=None, dtype=object)
    if len(raw)<4 or raw.shape[1]<39:
        raise ValidationError("Use the sample workbook / exported header format.")
    header = raw.iloc[2].fillna("").astype(str).str.lower()
    if "item" not in header.iloc[0] or "desc" not in header.iloc[3]:
        raise ValidationError("Unrecognized legacy header. Use canonical columns.")
    positions = ["item_no","sub_component","brand","descriptions"] + MACHINES + [None,"total_usage","has_spare","min_stock","max_stock","balance","note"] + PRICES
    records = raw.iloc[3:, :39].copy()
    records.columns = [x or "_ignored" for x in positions]
    records = records[records["descriptions"].notna()].drop(columns="_ignored")
    for k in ("item_no","sub_component","brand"):
        with pd.option_context("future.no_silent_downcasting", True):
            records[k] = records[k].ffill()
    return records

def export_parts(df, path):
    path = Path(path)
    if path.suffix.lower() != ".xlsx":
        raise ValidationError("Export supports .xlsx only.")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.stem}_{uuid4().hex}.xlsx")
    try:
        with pd.ExcelWriter(temp, engine="openpyxl") as writer:
            df.drop(columns=["id","created_by","created_date","created_time"], errors="ignore").to_excel(writer, index=False, sheet_name="Inventory")
            # Prevent formula injection from user-provided strings.
            for row in writer.sheets["Inventory"].iter_rows():
                for cell in row:
                    if cell.data_type == "f":
                        cell.data_type = "s"
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
