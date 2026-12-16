import sys, os, tempfile
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
base=tempfile.mkdtemp(); outside=tempfile.mkdtemp()
os.makedirs(base+"/Movies"); os.makedirs(base+"/Show")
def mk(f): open(f,"wb").write(b"x")
mv=base+"/Movies/Sirat (2025).mkv"
for f in (mv, base+"/Movies/Sirat (2025).ar.srt", base+"/Movies/Sirat (2025).mkv.meta", base+"/Movies/Other.mkv", base+"/Movies/Other.ar.srt"): mk(f)
ep=[base+"/Show/S01E01.mkv", base+"/Show/S01E02.mkv"]; [mk(f) for f in ep]
evil=outside+"/keep.mkv"; mk(evil)
cd=tempfile.mkdtemp(); os.makedirs(cd+"/posters"); mk(cd+"/posters/a.jpg")
p.RESUME_FILE=cd+"/r.json"; p.DELAY_FILE=cd+"/d.json"
p.saveJson(p.RESUME_FILE,{mv:100,"/z":5})
M=p.CineBoxScreen; o=M.__new__(M)
class Ses:
    shown=[]
    def open(s,*a,**k): s.shown.append(a[1])
o.session=Ses(); o.base=base; o.cdir=cd; o.meta={"k":{"poster":cd+"/posters/a.jpg"}}; o.rescan=lambda:None
M.doDelete(o,{"kind":"movie","key":"k","title":"Sirat","path":mv},[mv])
assert not os.path.exists(mv) and not os.path.exists(base+"/Movies/Sirat (2025).ar.srt") and not os.path.exists(mv+".meta")
assert os.path.exists(base+"/Movies/Other.mkv") and os.path.exists(base+"/Movies/Other.ar.srt")   # neighbours untouched
assert p.loadJson(p.RESUME_FILE)=={"/z":5} and "k" not in o.meta and not os.path.exists(cd+"/posters/a.jpg")
# series: whole folder, folder removed when empty
M.doDelete(o,{"kind":"series","key":"s","title":"Show","episodes":[{"path":f} for f in ep]},ep)
assert not os.path.exists(base+"/Show")
# safety: path outside the library is refused
M.doDelete(o,{"kind":"movie","key":"e","title":"Evil","path":evil},[evil])
assert os.path.exists(evil) and "keep.mkv" in str(o.session.shown[-1])
print("PASS delete: file+subtitles+meta+resume, neighbours kept, folder cleanup, outside-library refused")
