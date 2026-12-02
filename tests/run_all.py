"""
Run every test file and print one summary (owner: Bakyt Aiganym, End-term).
    python tests/run_all.py
Each test file runs on its own temporary database, shop.db is not changed.
"""
import glob
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
total_passed = total = 0
failed_files = []
for path in sorted(glob.glob(os.path.join(HERE, "test_*.py"))):
    out = subprocess.run([sys.executable, path], capture_output=True, text=True).stdout
    m = re.search(r"(\d+) of (\d+) tests passed", out)
    passed, count = (int(m.group(1)), int(m.group(2))) if m else (0, 1)
    total_passed += passed
    total += count
    mark = "OK  " if passed == count else "FAIL"
    if passed != count:
        failed_files.append(os.path.basename(path))
    print(f"{mark} {os.path.basename(path):<30} {passed:>3} of {count}")
print(f"\n{total_passed} of {total} tests passed in {len(glob.glob(os.path.join(HERE, 'test_*.py')))} files")
sys.exit(1 if failed_files else 0)
