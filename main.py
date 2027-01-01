"""Runs every step in order: python main.py"""
import subprocess
import sys
from pathlib import Path

for step in ("load_data.py", "transcribe.py", "score_agents.py", "database.py"):
    print(f"\n=== {step} ===", flush=True)
    subprocess.run([sys.executable, str(Path(__file__).parent / "src" / step)], check=True)
