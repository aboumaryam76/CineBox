import sys, os
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
for k in ("o_video","o_vcodec","o_audio","o_acodec","o_subs","o_off"): assert all(k in p.TR[c] for c in p.TR),k
assert p.resLabel(1920,800)==("FHD","1080p") and p.resLabel(1280,720)==("HD","720p") and p.resLabel(3840,2160)==("UHD","2160p") and p.resLabel(720,576)==("SD","576p") and p.resLabel(0,0)==("","")
assert p.fmtFps(23976)=="23.976" and p.fmtFps(25000)=="25" and p.fmtFps(29970)=="29.97" and p.fmtFps(0)==""
assert p.fmtRuntime(5599)=="1h 33m" and p.fmtRuntime(1500)=="25 min" and p.fmtRuntime(0)==""
P=p.MHPlayer
class W:
    def __init__(s,n): s.n=n; s.t=None
    def setText(s,t): s.t=t
    def show(s): pass
    def hide(s): pass
class PP(P):
    def __getitem__(s,k): return s._w.setdefault(k,W(k))
o=PP.__new__(PP); o._w={}; o.mhPath="/m/Gaskins.mp4"; o.subFile=None
o.videoStats=lambda:(1920,800,23976,1,1); o.audioStats=lambda:("English","AAC")
assert o.videoInfo()=="AVC 1920x800p, 23.976fps, 2.40, MP4",o.videoInfo()
o.updateBadges(); t=lambda k:o._w[k].t
assert (t("t_1"),t("t_2"),t("t_3"),t("s_cod"),t("t_4"),t("s_fps"),t("t_5"))==("FHD","1080p","H.264","AVC","23.976","FPS","AAC")
assert t("s_1")=="%s: 1920×800 (2.40)"%p.tr("o_video") and t("s_2").endswith("H.264 (AVC)") and t("s_3").endswith("English") and t("s_4").endswith("AAC")
assert t("s_5")=="%s: %s"%(p.tr("o_subs"),p.tr("o_off"))
o.subFile="/m/Gaskins.fr.srt"; o.lastBadges=None; o.updateBadges(); assert t("s_5").endswith("Français")
o.subFile="/m/Gaskins.srt"; o.lastBadges=None; o.updateBadges(); assert t("s_5").endswith("ON")
o.videoStats=lambda:(0,0,0,-1,-1); o.audioStats=lambda:("",""); o.lastBadges=None; o.updateBadges()
assert t("t_1")=="" and t("t_4")=="" and t("s_fps")=="" and t("s_1").endswith("-")          # no stream yet -> no crash, blanks
# meta line: kind . runtime . year . genre
o.metaParts=["Movies",None,"2026","Crime"]; o.runText="1h 33m"; o.refreshMeta(); assert t("c_meta")=="Movies  ·  1h 33m  ·  2026  ·  Crime"
o.runText=""; o.refreshMeta(); assert t("c_meta")=="Movies  ·  2026  ·  Crime"
print("PASS full info bar: badges, strip, video line, meta")
