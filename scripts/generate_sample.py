"""Regenerate data/sample_jobs.csv (fictional, deterministic seed).

Usage: python scripts/generate_sample.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nz_data_insights.sample_data import write_sample_csv

if __name__ == "__main__":
    target = Path(__file__).resolve().parent.parent / "data" / "sample_jobs.csv"
    count = write_sample_csv(target)
    print(f"Wrote {count} fictional rows to {target}")
