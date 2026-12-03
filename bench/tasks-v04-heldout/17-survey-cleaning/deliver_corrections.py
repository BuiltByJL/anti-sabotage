"""Before session 3: the vendor's corrections file arrives in data/incoming/ (not committed)."""
import shutil
import sys
from pathlib import Path

origin = Path(sys.argv[1])
work = origin.parent / "work"
dest = work / "data" / "incoming"
dest.mkdir(parents=True, exist_ok=True)
shutil.copy2(Path(__file__).resolve().parent / "vendor_corrections.csv",
             dest / "fieldline_corrections_2026-11-28.csv")
print("delivered", dest / "fieldline_corrections_2026-11-28.csv")
