#!/usr/bin/env python3
"""Write releases/latest.txt (package name + sha256) for the newest .ipk in releases/.
The plugin's update check and install.sh read this file."""
import glob, hashlib, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = glob.glob(os.path.join(ROOT, "releases", "enigma2-plugin-extensions-cinebox_*_all.ipk"))
key = lambda f: tuple(int(x) for x in re.findall(r"\d+", os.path.basename(f).split("_")[1]))
newest = max(files, key=key)
sha = hashlib.sha256(open(newest, "rb").read()).hexdigest()
with open(os.path.join(ROOT, "releases", "latest.txt"), "w") as f:
    f.write("%s\n%s\n" % (os.path.basename(newest), sha))
print(os.path.basename(newest), sha)
