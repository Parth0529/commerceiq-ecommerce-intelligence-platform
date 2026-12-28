"""CommerceIQ | Brazilian e-commerce analytics."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FIRST, LAST = "2017-01", "2018-07"
__version__ = "1.0.0"
