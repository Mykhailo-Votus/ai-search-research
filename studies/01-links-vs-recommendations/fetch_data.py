"""
Download and inspect esizemore/ai-visibility-ladder-study from Hugging Face (ODC-By).
Run this first to fetch raw source files and inspect schema/license before verifying any stats.
"""
import gzip
import csv
import os
import urllib.request
from pathlib import Path

BASE_URL = "https://huggingface.co/datasets/esizemore/ai-visibility-ladder-study/resolve/main"
DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

FILES = [
    "README.md",
    "LICENSE.txt",
    "data_dictionary.csv",
    "industries.csv",
    "brands.csv",
    "prompts.csv",
    "rungs.csv",
    "runs.csv",
    "answers.csv",
    "links.csv.gz",
    "brand_cells.csv.gz",
    "answer_text.csv.gz",
]

for fname in FILES:
    dest = DATA_DIR / fname
    if dest.exists():
        print(f"[skip] {fname} ({dest.stat().st_size:,} bytes)")
        continue
    url = f"{BASE_URL}/{fname}"
    print(f"[download] {fname} ...", end=" ", flush=True)
    urllib.request.urlretrieve(url, dest)
    print(f"OK ({dest.stat().st_size:,} bytes)")

print("\n--- DATA DICTIONARY ---")
with open(DATA_DIR / "data_dictionary.csv", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        print(row)

print("\n--- RUNS.CSV ---")
with open(DATA_DIR / "runs.csv", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        print(row)

print("\n--- RUNGS.CSV ---")
with open(DATA_DIR / "rungs.csv", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        print(row)
