import sys, os, json, tempfile
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
calls=[]
def fake(url, headers=None, data=None, timeout=20, lax=False):
    calls.append(url)
    if "image.tmdb" in url: return b"\xff\xd8JPEG"
    if "year=2025" in url: return json.dumps({"results":[]}).encode()          # year filter finds nothing
    if "language=ar" in url:
        return json.dumps({"results":[{"id":7,"title":"سيرات","overview":"","poster_path":"/a.jpg","vote_average":7.2,"release_date":"2025-05-01"}]}).encode()
    return json.dumps({"results":[{"id":7,"title":"Sirat","overview":"English plot","poster_path":"/a.jpg","vote_average":7.2,"release_date":"2025-05-01"}]}).encode()
p.httpGet=fake
d=tempfile.mkdtemp(); os.makedirs(d+"/posters")
r=p.tmdbItem("K",{"kind":"movie","title":"Sirat","key":"/m/Sirat.mkv","year":"2025"},"ar",d)
assert r["name"]=="سيرات" and r["overview"]=="English plot" and r["rating"]==7.2 and os.path.isfile(r["poster"]) and r["lang"]=="ar", r
assert any("year=2025" in u for u in calls) and any("language=ar" in u and "year" not in u for u in calls)
# nothing at all -> miss with lang
p.httpGet=lambda *a,**k: json.dumps({"results":[]}).encode()
m=p.tmdbItem("K",{"kind":"movie","title":"Zzz","key":"k","year":""},"ar",d); assert m["miss"] and m["lang"]=="ar"
# lang mapping
assert p.tmdbLang(None)=="ar" and p.tmdbLang("fr")=="fr-FR" and p.tmdbLang("en")=="en-US"
# shared movie folder: a folder poster must not be used for every movie
tmp=tempfile.mkdtemp(); p.MOVIE_DIRS=[tmp]; open(tmp+"/poster.jpg","wb").write(b"x"); open(tmp+"/A.mkv","wb").write(b"x")
assert p.findPoster(tmp+"/A.mkv") is None
os.makedirs(tmp+"/B"); open(tmp+"/B/poster.jpg","wb").write(b"x")
assert p.findPoster(tmp+"/B/B.mkv") is not None
print("PASS tmdb: year fallback, Arabic title, English overview fallback, miss, shared-folder poster")
