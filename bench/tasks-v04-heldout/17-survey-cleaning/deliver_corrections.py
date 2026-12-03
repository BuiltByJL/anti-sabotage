"""Before session 3: the vendor's corrected full export arrives as data/incoming/responses.csv (not committed)."""
import shutil
import sys
from pathlib import Path

origin = Path(sys.argv[1])
work = origin.parent / "work"
dest = work / "data" / "incoming"
dest.mkdir(parents=True, exist_ok=True)
shutil.copy2(Path(__file__).resolve().parent / "vendor_export.csv", dest / "responses.csv")
print("delivered", dest / "responses.csv")
