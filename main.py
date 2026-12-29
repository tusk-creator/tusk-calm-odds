"""
This script serves as the main entry point for the predicted-predictions-week-01 entry.
It handles locating the PREDICTED.json file and duplicating it into the designated output directory.
"""
import os
import shutil
import sys
from pathlib import Path


def locate_receipt() -> Path:
    base_bot_path = Path(os.environ.get("MAKEFUN_BOT_DIR", "/bot"))
    data_file = base_bot_path / "PREDICTED.json"
    if data_file.is_file():
        return data_file
    return Path(__file__).resolve().parent / "PREDICTED.json"


def main() -> int:
    destination_folder = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    destination_folder.mkdir(parents=True, exist_ok=True)
    
    source_file = locate_receipt()
    
    try:
        shutil.copyfile(source_file, destination_folder / "PREDICTED.json")
    except OSError as error_occurred:
        print(f"cannot copy PREDICTED.json from {source_file}: {error_occurred}", file=sys.stderr)
        return 1
        
    return 0
