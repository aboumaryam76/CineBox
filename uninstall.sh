#!/bin/sh
# Remove CineBox. Your settings (/etc/enigma2/cinebox.json) and the data on
# the hard disk (resume, watched, music lists) are NOT deleted.
opkg remove enigma2-plugin-extensions-cinebox
opkg remove enigma2-plugin-extensions-moviehdd >/dev/null 2>&1
echo "Removed. Restart the GUI to finish."
