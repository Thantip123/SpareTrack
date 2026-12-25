"""Copy an authorized Phase 2 SQLite file to a NEW directory, then migrate that copy."""
from pathlib import Path
from contextlib import closing
import argparse
import sqlite3
from .database import DatabaseManager
from .backup import verify_database

def migrate_copy(source,folder):
    source=Path(source).resolve()
    folder=Path(folder).resolve()
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as src:
        if src.execute("PRAGMA user_version").fetchone()[0]!=2:
            raise ValueError("Only Phase 2 databases can be migrated by this tool.")
        if src.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or src.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Source database failed verification.")
        folder.mkdir(parents=True,exist_ok=False)
        dest=folder/"sparetrack_demo.db"
        try:
            with closing(sqlite3.connect(dest)) as target:src.backup(target)
            DatabaseManager(dest)
            verify_database(dest)
        except BaseException:
            dest.unlink(missing_ok=True)
            folder.rmdir()
            raise
    return folder

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("--directory",required=True)
    a=p.parse_args()
    try:print("Migrated copy:",migrate_copy(a.source,a.directory))
    except (OSError,ValueError,sqlite3.Error) as e:p.exit(1,str(e)+"\n")
