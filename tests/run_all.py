#!/usr/bin/env python3
"""Run every test: python3 tests/run_all.py"""
import glob, os, re, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
files = sorted(glob.glob(os.path.join(here, "test*.py")), key=lambda f: int(re.findall(r"\d+", os.path.basename(f))[0]))
failed = []
for f in files:
    r = subprocess.run([sys.executable, f], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True, cwd=here)
    bad = r.returncode != 0 or "Traceback" in r.stdout or "FAIL" in r.stdout
    print("%-12s %s" % (os.path.basename(f), "FAIL" if bad else "ok"))
    if bad:
        failed.append(f)
        print(r.stdout[-600:])
print("\n%d tests, %d failed" % (len(files), len(failed)))
sys.exit(1 if failed else 0)
