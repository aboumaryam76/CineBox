#!/bin/sh
# CineBox installer for Enigma2 (OpenATV).
#
# One-line install from the receiver (telnet / SSH), repository must be public:
#   wget -q --no-check-certificate -O - https://raw.githubusercontent.com/aboumaryam76/CineBox/main/install.sh | sh
#
# Offline: copy the .ipk to /tmp, then run  sh install.sh   (or  sh install.sh /path/file.ipk)

BASE="${CINEBOX_BASE:-https://raw.githubusercontent.com/aboumaryam76/CineBox/main}"
IPK="$1"
[ -z "$IPK" ] && IPK=$(ls -t /tmp/enigma2-plugin-extensions-cinebox_*_all.ipk 2>/dev/null | head -1)

get() {   # get URL FILE
    if command -v wget >/dev/null 2>&1; then
        wget -q --no-check-certificate -O "$2" "$1" && return 0
    fi
    if command -v curl >/dev/null 2>&1; then
        curl -fsSLk -o "$2" "$1" && return 0
    fi
    return 1
}

if [ -z "$IPK" ] || [ ! -f "$IPK" ]; then
    echo "Downloading CineBox from GitHub ..."
    get "$BASE/releases/latest.txt" /tmp/cinebox_latest.txt || { echo "Download failed. Is the repository public and the receiver online?"; exit 1; }
    NAME=$(head -1 /tmp/cinebox_latest.txt | tr -d '\r\n ')
    rm -f /tmp/cinebox_latest.txt
    case "$NAME" in enigma2-plugin-extensions-cinebox_*_all.ipk) ;; *) echo "Unexpected release name."; exit 1;; esac
    IPK="/tmp/$NAME"
    get "$BASE/releases/$NAME" "$IPK" || { echo "Package download failed."; rm -f "$IPK"; exit 1; }
fi

# old package name (moviehdd): remove it first, your settings and data are kept
if opkg list-installed 2>/dev/null | grep -q '^enigma2-plugin-extensions-moviehdd '; then
    echo "Removing the old moviehdd package (settings are kept) ..."
    opkg remove enigma2-plugin-extensions-moviehdd >/dev/null 2>&1
fi
echo "Installing $IPK ..."
opkg install --force-reinstall "$IPK" || { echo "Install failed."; exit 1; }
VER=$(grep -m1 '^VERSION' /usr/lib/enigma2/python/Plugins/Extensions/CineBox/plugin.py 2>/dev/null)
echo "Installed: $VER"
echo "Restarting the GUI ..."
sleep 2
if command -v init >/dev/null 2>&1; then init 4; sleep 2; init 3; else killall -9 enigma2; fi
