#!/usr/bin/env python3
"""Build the Enigma2 .ipk from ../plugin.  Usage: python3 tools/build_ipk.py
Output: dist/enigma2-plugin-extensions-cinebox_<version>_all.ipk"""
import io, os, re, tarfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "plugin")
VERSION = re.search(r'^VERSION\s*=\s*"([^"]+)"', open(os.path.join(SRC, "plugin.py"), encoding="utf-8").read(), re.M).group(1)
os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
OUT = os.path.join(ROOT, "dist", "enigma2-plugin-extensions-cinebox_%s_all.ipk" % VERSION)
DEST = "usr/lib/enigma2/python/Plugins/Extensions/CineBox"
NOW = int(time.time())


def targz(entries):
    bio = io.BytesIO()
    with tarfile.open(fileobj=bio, mode="w:gz", format=tarfile.GNU_FORMAT) as t:
        for kind, name, data, mode in entries:
            ti = tarfile.TarInfo(name)
            ti.mtime = NOW; ti.uid = ti.gid = 0; ti.uname = ti.gname = "root"
            if kind == "dir":
                ti.type = tarfile.DIRTYPE; ti.mode = 0o755
                t.addfile(ti)
            else:
                ti.size = len(data); ti.mode = mode
                t.addfile(ti, io.BytesIO(data))
    return bio.getvalue()


control = ("Package: enigma2-plugin-extensions-cinebox\nVersion: %s\nArchitecture: all\n"
           "Replaces: enigma2-plugin-extensions-moviehdd\nConflicts: enigma2-plugin-extensions-moviehdd\n"
           "Provides: enigma2-plugin-extensions-moviehdd\n"
           "Section: extra\nPriority: optional\nMaintainer: Realmou76\n"
           "Description: CineBox - your personal cinema: HDD movies, series and music player with "
           "poster grid, subtitles, resume and EN/AR/FR interface\n" % VERSION).encode()
postinst = (b'#!/bin/sh\n'
            b'# leftover files of the old package name (settings and data are kept)\n'
            b'rm -rf /usr/lib/enigma2/python/Plugins/Extensions/MovieHDD\n'
            b'echo "CineBox installed. Restart GUI to activate."\nexit 0\n')
ctrl = targz([("dir", ".", None, 0), ("file", "./control", control, 0o644),
              ("file", "./postinst", postinst, 0o755)])

entries = [("dir", ".", None, 0)]
parts = DEST.split("/")
for i in range(1, len(parts) + 1):
    entries.append(("dir", "./" + "/".join(parts[:i]), None, 0))
for fn in sorted(os.listdir(SRC)):
    p = os.path.join(SRC, fn)
    if os.path.isfile(p) and not fn.endswith(".pyc"):
        entries.append(("file", "./%s/%s" % (DEST, fn), open(p, "rb").read(), 0o644))
data = targz(entries)


def member(name, blob):
    hdr = ("%-16s%-12d%-6d%-6d%-8s%-10d`\n" % (name + "/", NOW, 0, 0, "100644", len(blob))).encode()
    return hdr + blob + (b"\n" if len(blob) % 2 else b"")


with open(OUT, "wb") as f:
    f.write(b"!<arch>\n" + member("debian-binary", b"2.0\n") + member("control.tar.gz", ctrl) + member("data.tar.gz", data))
print("built", OUT, os.path.getsize(OUT), "bytes")
