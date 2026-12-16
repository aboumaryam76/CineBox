import os
# migration moviehdd -> cinebox + error report
import sys, os, json, tempfile, importlib
os.environ["CINEBOX_RAISE"]="1"
S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,S+"/stubs"); sys.path.insert(0,__import__("_env").root())
p=importlib.import_module("CineBox.plugin")
d=tempfile.mkdtemp()
old_json=os.path.join(d,"moviehdd.json"); new_json=os.path.join(d,"cinebox.json")
old_res=os.path.join(d,".moviehdd_resume.json"); new_res=os.path.join(d,".cinebox_resume.json")
old_dir=os.path.join(d,".moviehdd"); new_dir=os.path.join(d,".cinebox")
open(old_json,"w").write('{"theme":"gold","tmdb_key":"SECRETKEY"}')
open(old_res,"w").write('{"a.mkv": 120}')
os.makedirs(old_dir+"/posters"); open(old_dir+"/posters/x.jpg","w").write("img")
p.LEGACY_FILES=((old_json,new_json),(old_res,new_res)); p.LEGACY_DIRS=((old_dir,new_dir),)
p.migrateLegacy()
assert json.load(open(new_json))["theme"]=="gold" and os.path.exists(old_json)      # copied, old kept
assert json.load(open(new_res))=={"a.mkv":120}
assert os.path.isfile(new_dir+"/posters/x.jpg") and not os.path.exists(old_dir)       # cache moved
# never overwrite: change the new one, migrate again
open(new_json,"w").write('{"theme":"ocean"}'); p.migrateLegacy()
assert json.load(open(new_json))["theme"]=="ocean"
# idempotent when nothing to do
p.migrateLegacy()
# names
assert p.CFG_FILE=="/etc/enigma2/cinebox.json" and "cinebox" in p.RESUME_FILE and "cinebox" in p.MUSIC_FILE and "cinebox" in p.SUBPREF_FILE
assert hasattr(p,"CineBoxScreen") and not hasattr(p,"MovieHDDScreen")
# error report: no secrets, has version and log
log=os.path.join(d,"err.log"); open(log,"w").write("boom https://api.themoviedb.org/3/x?api_key=0123456789abcdef0123456789abcdef&q=1\ntoken=abc123\n")
p.ERROR_LOG=log; p.loadCfg=lambda:{"theme":"gold","lang":"ar","tmdb_key":"0123456789abcdef0123456789abcdef"}
out=p.makeErrorReport(os.path.join(d,"rep.txt")); t=open(out).read()
assert "Version: "+p.VERSION in t and "boom" in t and "theme=gold" in t and "tmdb=True" in t
assert "0123456789abcdef0123456789abcdef" not in t and "abc123" not in t and "***" in t
# menu entry + tr keys
assert all(k in p.TR[c] for c in p.TR for k in ("errlog","errlog_ok","errlog_empty"))
import inspect; assert "_errlog" in inspect.getsource(p)
print("PASS migration copies/moves safely, never overwrites; error report hides secrets")
