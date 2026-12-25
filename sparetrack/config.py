"""Paths independent of the current working directory or PyInstaller bundle."""
import os
from pathlib import Path
from uuid import uuid4
from datetime import datetime
import logging

def app_dir():
    path = Path(os.environ.get("SPARETRACK_DATA_DIR") or
                (Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SpareTrack" / "v3")).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path

def output_path(folder, prefix, suffix):
    directory = app_dir() / folder
    directory.mkdir(parents=True, exist_ok=True)
    return directory / f"{prefix}_{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:8]}{suffix}"

def setup_logging():
    logging.basicConfig(filename=app_dir() / "sparetrack.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s", encoding="utf-8")
