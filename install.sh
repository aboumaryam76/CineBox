#!/bin/sh
# CineBox installer for Enigma2 (OpenATV).
# 1) Copy the .ipk to /tmp on the receiver   2) run:  sh /tmp/install.sh
# Optional: sh install.sh /path/to/file.ipk
IPK="$1"
[ -z "$IPK" ] && IPK=$(ls -t /tmp/enigma2-plugin-extensions-moviehdd_*_all.ipk 2>/dev/null | head -1)
if [ -z "$IPK" ] || [ ! -f "$IPK" ]; then
    echo "No CineBox .ipk found in /tmp. Copy it there first."
    exit 1
fi
echo "Installing $IPK ..."
opkg install --force-reinstall "$IPK" || { echo "Install failed."; exit 1; }
VER=$(grep -m1 '^VERSION' /usr/lib/enigma2/python/Plugins/Extensions/MovieHDD/plugin.py 2>/dev/null)
echo "Installed: $VER"
echo "Restarting the GUI ..."
sleep 2
if command -v init >/dev/null 2>&1; then init 4; sleep 2; init 3; else killall -9 enigma2; fi
