import sys, os, json, tempfile, re
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
# translations complete
keys=set(p._PRO["en"]); assert keys==set(p._PRO["ar"])==set(p._PRO["fr"])
for c in p.TR: assert all(k in p.TR[c] for k in keys)
assert p.tr("sleep_set")%30
# opaque skin: no alpha colours in screens (player stays transparent)
for sk in (p.themed(p.CineBoxScreen.skin),p.themed(p.SeriesScreen.skin),p.themed(p.MusicScreen.skin)):
    assert not re.search(r'Color="#[0-9a-fA-F]{8}"',sk), re.findall(r'Color="#[0-9a-fA-F]{8}"',sk)
    assert 'zPosition="-11"' in sk
# backup / restore
d=tempfile.mkdtemp()
p.CFG_FILE=d+"/cfg.json"; p.RESUME_FILE=d+"/r.json"; p.WATCHED_FILE=d+"/w.json"; p.DELAY_FILE=d+"/d.json"
p.saveCfg(dict(p.DEFAULT_CFG,lang="fr",pin="1234")); p.saveJson(p.RESUME_FILE,{"/a.mkv":100}); p.saveJson(p.WATCHED_FILE,{"/b.mkv":1})
bf=p.makeBackup(d+"/bk.json")
p.saveCfg(dict(p.DEFAULT_CFG)); p.saveJson(p.RESUME_FILE,{}); p.saveJson(p.WATCHED_FILE,{})
p.restoreBackup(bf)
assert p.loadCfg()["lang"]=="fr" and p.loadCfg()["pin"]=="1234" and p.loadJson(p.RESUME_FILE)=={"/a.mkv":100}
try: p.restoreBackup(d+"/none.json"); assert 0
except IOError: pass
# rename with sidecars
m=d+"/Movie.2020.mkv"; open(m,"wb").write(b"x"); open(d+"/Movie.2020.srt","w").write("1"); open(d+"/Movie.2020.mkv.cuts","w").write("c"); open(d+"/Other.mkv","w").write("o")
p.saveJson(p.RESUME_FILE,{m:50})
n=p.renameMediaFile(m,'New: Name?')
assert os.path.basename(n)=="New Name.mkv" and os.path.exists(d+"/New Name.srt") and os.path.exists(d+"/New Name.mkv.cuts") and not os.path.exists(m)
assert p.loadJson(p.RESUME_FILE)=={n:50} and os.path.exists(d+"/Other.mkv")
try: p.renameMediaFile(n,"Other"); assert 0
except ValueError: pass
try: p.renameMediaFile(n,"///"); assert 0
except ValueError: pass
print("PASS pro features: i18n, opaque skins, backup/restore, rename")
# tmdb poster download: size/host fallback + image validation
calls=[]
def hg(u,**k):
    calls.append(u)
    if "image.tmdb.org" in u and "w342" in u: raise IOError("HTTP Error 404")
    if "image.tmdb.org" in u: return b"<html>"
    if "themoviedb.org/t/p/w342" in u: return b"\xff\xd8\xff data"
    raise IOError("x")
p.httpGet=hg
assert p.downloadTmdbImage("/a.jpg")[:2]==b"\xff\xd8" and len(calls)==4
p.httpGet=lambda u,**k:(_ for _ in ()).throw(IOError("HTTP Error 404: Not Found"))
try: p.downloadTmdbImage("/a.jpg"); assert 0
except IOError as e: assert "404" in str(e)
print("PASS tmdb poster download fallback")
# overview translation
seen=[]
def hg2(u,**k):
    seen.append(u)
    return json.dumps([[["مرحبا. ","Hello. ",None],["عالم","World",None]],None,"en"]).encode()
p.httpGet=hg2
assert p.translateText("Hello. World","ar")=="مرحبا. عالم" and "tl=ar" in seen[0]
p.httpGet=lambda u,**k:(_ for _ in ()).throw(IOError("x")); assert p.translateText("Hello","ar") is None
def hg3(u,**k):
    if "translate" in u: return json.dumps([[["ملخص عربي","plot",None]]]).encode()
    if "language=ar" in u: return json.dumps({"results":[{"id":7,"title":"Sirat","overview":"","poster_path":None,"vote_average":6.8,"release_date":"2025-05-01"}]}).encode()
    return json.dumps({"results":[{"id":7,"title":"Sirat","overview":"A man and his son","poster_path":None,"vote_average":6.8,"release_date":"2025-05-01"}]}).encode()
p.httpGet=hg3
r=p.tmdbItem("K",{"kind":"movie","title":"Sirat","key":"k","year":"2025"},"ar",tempfile.mkdtemp())
assert r["overview"]=="ملخص عربي" and r["ovv"]==2
r=p.tmdbItem("K",{"kind":"movie","title":"Sirat","key":"k","year":"2025"},"en-US",tempfile.mkdtemp())
assert r["overview"]=="A man and his son"
print("PASS overview translated to Arabic when TMDB has none")
