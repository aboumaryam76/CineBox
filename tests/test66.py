import sys, os, json, tempfile
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
d=tempfile.mkdtemp(); p.SUBPREF_FILE=d+"/pref.json"
for k in ("sub_auto","sett_general","sett_display","sett_subs","sett_tmdb","sett_security","sett_tools","sett_back","sett_sub_prefs","sett_sub_reset_ok"):
    assert all(k in p.TR[c] for c in p.TR),k
a="/m/Show/Show.S01E01.mkv"; b="/m/Show/Show.S01E02.mkv"; o="/m/Other/Other.S01E01.mkv"; mv="/m/x/Film.2020.mkv"
assert p.seriesGroup(a)==p.seriesGroup(b)!=p.seriesGroup(o) and p.seriesGroup(mv) is None
assert p.seriesGroup("/m/S/Show 1x05.mkv")
assert p.subLang("A.S01E01.fr.srt")=="fr" and p.subLang("A.srt")==""
fs=["/m/Show/Show.S01E02.ar.srt","/m/Show/Show.S01E02.en.srt","/m/Show/Show.S01E02.fr.srt"]
assert p.chooseSubFile(fs,None,{}).endswith(".ar.srt")
assert p.chooseSubFile(fs,None,{"lang":"fr"}).endswith(".fr.srt")
assert p.chooseSubFile(fs,None,{"lang":"fr","off":True}) is None
assert p.chooseSubFile(fs,"Show.S01E02.en.srt",{"lang":"fr","off":True}).endswith(".en.srt")
assert p.chooseSubFile([],None,{}) is None
# prefs: per series, global lang only leaks to movies
p.savePref(a,lang="en",off=False); p.savePref(a,delay=1.5)
pb=p.loadPref(b); assert pb["lang"]=="en" and pb["delay"]==1.5 and not pb["off"]
po=p.loadPref(o); assert po["lang"]=="en" and "delay" not in po          # global language only
pm=p.loadPref(mv); assert pm["lang"]=="en" and "delay" not in pm and not pm.get("off")
p.savePref(a,off=True); assert p.loadPref(b)["off"] and not p.loadPref(o).get("off")
# backup round trip
bk=d+"/bk.json"
for n in ("RESUME_FILE","WATCHED_FILE","DELAY_FILE","LEN_FILE","MUSIC_FILE"): setattr(p,n,d+"/"+n+".json")
p.CFG_FILE=d+"/cfg.json"
p.makeBackup(bk); os.remove(p.SUBPREF_FILE); p.restoreBackup(bk)
assert p.loadPref(b)["off"]
# settings sections
S=p.CineBoxScreen; s=S.__new__(S); opened=[]
class Ses:
    def openWithCallback(self,cb,cls,**k): opened.append((cb,k))
    def open(self,*a,**k): opened.append((None,{"a":a}))
s.session=Ses(); s.askPin=lambda t:t()
S.settings(s)
cb,k=opened[-1]; keys=[i[1] for i in k["list"]]
assert keys==["_sec_"+x for x in S.SECTIONS],keys
allkeys=set()
for sec in S.SECTIONS:
    items=s.sectionItems(sec); assert items,sec; allkeys|={i[1] for i in items}
need={"_watched","_delete","lang","theme","meta_lang","auto_posters","_diag","_tmdbtest","_fetch","_rescan","_rename","_pin","_backup","_restore","_help","_about","tmdb_key","subdl_key","os_key","os_user","os_pass","sub_langs"}
assert need<=allkeys,need-allkeys
S.settingPicked(s,("x","_sec_subs")); cb,k=opened[-1]
assert k["title"]==p.tr("sett_subs") and k["list"][-1][1]=="_sec_"
S.settingPicked(s,("x","_sec_")); assert "_sec_general" in [i[1] for i in opened[-1][1]["list"]]
S.settingPicked(s,("x","_sec_tmdb")); S.settingPicked(s,None)       # EXIT in section -> top
assert "_sec_tmdb" in [i[1] for i in opened[-1][1]["list"]]
n=len(opened); S.settingPicked(s,None); assert len(opened)==n        # EXIT at top closes
p.savePref(a,lang="ar"); S.settingPicked(s,("x","_sec_subs")); S.settingPicked(s,("x","_subreset"))
assert p.loadJson(p.SUBPREF_FILE)=={}
print("PASS smart subtitles prefs/choose/backup + tabbed settings")
P=p.MHPlayer
for c in ("red","green","yellow","blue"):
    assert "bg_"+c in P.OSD_WIDGETS and 'name="bg_%s"'%c in P.skin
print("PASS button glass hides with the info bar")
