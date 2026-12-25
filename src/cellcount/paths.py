from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "bccd"
SPLIT_FILE = ROOT / "splits" / "split.json"
RESULTS = ROOT / "results"
SAMPLES = ROOT / "samples"
