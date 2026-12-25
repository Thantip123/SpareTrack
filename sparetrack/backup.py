"""SQLite-only backup and safe restore to a new folder. Never overwrite live data."""
from pathlib import Path
import sqlite3
from contextlib import closing
from datetime import datetime
from uuid import uuid4

def verify_database(path):
    path=Path(path).resolve()
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as c:
        if c.execute("PRAGMA user_version").fetchone()[0]!=3:
            raise ValueError("Choose a Phase 3 database backup.")
        required={"spare_parts","transactions","history","stock_movements","metadata","order_status"}
        actual={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not required.issubset(actual) or c.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or c.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Database validation failed.")
        from .database import FIELDS
        if not set(FIELDS+["id"]).issubset({r[1] for r in c.execute("PRAGMA table_info(spare_parts)")}):
            raise ValueError("Incompatible database schema.")

def backup_database(db):
    folder=db.db_path.parent/"backups";folder.mkdir(exist_ok=True)
    dest=folder/f"sparetrack_{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:8]}.db"
    try:
        with closing(db._connection()) as src, closing(sqlite3.connect(dest)) as target:
            src.backup(target)
        verify_database(dest)
        return dest
    except BaseException:
        dest.unlink(missing_ok=True)
        raise

def restore_copy(source,root):
    verify_database(source)
    folder=Path(root)/f"restored_{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:8]}"
    folder.mkdir(parents=True,exist_ok=False)
    dest=folder/"sparetrack_demo.db"
    try:
        with closing(sqlite3.connect(Path(source).resolve().as_uri()+"?mode=ro",uri=True)) as src, closing(sqlite3.connect(dest)) as target:
            src.backup(target)
        verify_database(dest)
        return folder
    except BaseException:
        dest.unlink(missing_ok=True)
        folder.rmdir()
        raise
