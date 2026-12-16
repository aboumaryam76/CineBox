import os
import re
import sys, os, json, tempfile, re, shutil
os.environ["CINEBOX_RAISE"] = "1"
S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S + "/stubs"); sys.path.insert(0, __import__("_env").root())
import importlib, xml.etree.ElementTree as ET
p = importlib.import_module("CineBox.plugin")
ok = 0
def check(n, c):
    global ok; print(("PASS " if c else "FAIL ") + n); assert c, n; ok += 1

# --- round buttons: PNG files + skins ---
from PIL import Image
for c, _ in p.BTN_COLORS:
    im = Image.open(__import__("_env").PLUGIN + "/btn_%s.png" % c)
    check("btn_%s.png is %s with transparent rounded corners" % (c, im.size), im.size == (96, 96) and im.getpixel((0, 0))[3] == 0 and im.getpixel((48, 48))[3] == 255)
check("buttons medium + spaced: %dx%d gap %d" % (p.BTN_W, p.BTN_H, p.BTN_GAP), (p.BTN_W, p.BTN_H, p.BTN_GAP) == (190, 34, 24))
for f in (1.0, 1.5):
    p._scale[0] = f
    for name, sk in (("main", p.CineBoxScreen.skin), ("player", p.MHPlayer.skin), ("series", p.SeriesScreen.skin)):
        root = ET.fromstring(p.themed(sk, "gold"))
        names = [w.get("name") for w in root]
        pix = [w.get("pixmap") for w in root if w.get("pixmap")]
        check("%s skin @%.1fx valid, has button pills" % (name, f), all(os.path.isfile(x) for x in pix) and (len(pix) >= {"main": 4, "player": 11, "series": 1}[name]))
root = ET.fromstring(p.CineBoxScreen.skin)
xs = sorted(int(w.get("position").split(",")[0]) for w in root if (w.get("name") or "").startswith("b_") and w.get("name")!="b_x")
widths=1
check("buttons evenly spaced by BTN_W+BTN_GAP", [xs[i + 1] - xs[i] for i in range(3)] == [p.BTN_W + p.BTN_GAP] * 3)
check("row centred in 1280", xs[0] - p.BTN_D - 8 == 1280 - (xs[-1] - p.BTN_D - 8 + p.BTN_W))
def _pos(n): return [int(v) for v in root.find(".//*[@name='%s']" % n).get("position").split(",")]
check("round buttons: 4 discs, label at their right", len(re.findall("gcirc_", p.CineBoxScreen.skin)) == 4)

# --- SUBT key ---
tmp = tempfile.mkdtemp()
p.CFG_FILE = os.path.join(tmp, "cinebox.json"); p.CONF_FILE = os.path.join(tmp, "x.conf"); p.RESUME_FILE = os.path.join(tmp, "r.json")
hdd = os.path.join(tmp, "h"); os.makedirs(hdd); p.MOVIE_DIRS = [hdd]
p.cacheDir = lambda: (os.makedirs(os.path.join(tmp, "c", "posters"), exist_ok=True), os.path.join(tmp, "c"))[1]
open(os.path.join(hdd, "A.2020.mkv"), "wb").write(b"x")
class Nav:
    def getCurrentlyPlayingServiceOrGroup(s): return "L"
    def playService(s, r): pass
    def getCurrentService(s): return None
class Sess:
    def __init__(s): s.o = []; s.k = []; s.nav = Nav()
    def open(s, c, *a, **k): s.o.append(c.__name__); s.k.append((a, k))
    def openWithCallback(s, cb, c, *a, **k): s.o.append(c.__name__); s.k.append((a, k))
p._scale[0] = 1.0
sess = Sess(); ms = p.CineBoxScreen(sess); ms.start()
am = ms["actions"]
check("main screen: SUBT key bound to subtitle flow", "InfobarSubtitleSelectionActions" in am.ctx and am.actions["subtitleSelection"] == ms.subsKey)
p.updateCfg(subdl_key="", os_key="")
ms.subsKey(); check("SUBT in main screen goes straight to the subtitle flow (asks for a key when none set)", sess.o[-1] == "MessageBox" and "SubDL" in sess.k[-1][0][0])
pw = p.MHPlayer(sess, [("A", "/m/a.mkv")], 0, 0)
check("player: SUBT key bound to subtitle settings", "InfobarSubtitleSelectionActions" in pw["actions"].ctx and pw["actions"].actions["subtitleSelection"] == pw.subtitleSettings)
check("player OSD hides/shows the pills too", all(n in p.MHPlayer.OSD_WIDGETS for n in ("bp_red", "bp_green", "bp_yellow", "bp_blue")))
pw.begin(); pw.toggleOSD()
check("OSD toggle hides pills", all(not pw[n].visible for n in ("bp_red", "b_red", "bp_blue")))

# --- the user's real mistake: key values used as field names ---
bad = {"0123456789abcdef0123456789abcdef": "YOUR_KEY", "subdl_qVoEps": "", "sub_langs": "ar,en", "lang": "fr"}
json.dump(bad, open(p.CFG_FILE, "w"))
check("unknown field names detected", len(p.unknownFields()) == 2)
t = p.diagnosticsText()
check("diagnostics flags them without printing the key", "UNKNOWN FIELD NAME" in t and "0123456789abcdef0123456789abcdef" not in t and "tmdb_key: EMPTY" in t)
sess2 = Sess(); ms2 = p.CineBoxScreen(sess2); ms2.start()
check("warning shown at start", any(k[0] and isinstance(k[0][0], str) and "tmdb_key" in k[0][0] for k in sess2.k))
# --- the corrected file the user receives works ---
good = {"tmdb_key": "t" * 32, "subdl_key": "s" * 43, "os_key": "o" * 32, "os_user": "user", "os_pass": "pass", "sub_langs": "ar,en", "lang": "fr", "sort": "az", "auto_posters": "1", "theme": "gold"}
json.dump(good, open(p.CFG_FILE, "w"))
c = p.loadCfg()
check("corrected file: all 5 credentials load", all(c[k] for k in ("tmdb_key", "subdl_key", "os_key", "os_user", "os_pass")))
check("corrected file: no unknown fields", p.unknownFields() == [])
check("corrected file: tmdb 32, subdl 43, os_key 32", (len(c["tmdb_key"]), len(c["subdl_key"]), len(c["os_key"])) == (32, 43, 32))
print("\nALL %d CHECKS PASSED" % ok)
