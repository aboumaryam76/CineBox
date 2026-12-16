import sys, os, json
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
data={"a":{"contents":[{"videoRenderer":{"videoId":"AAAAAAAAAAA","title":{"runs":[{"text":"Kifak"},{"text":" Inta"}]},"ownerText":{"runs":[{"text":"Fairuz"}]},"lengthText":{"simpleText":"3:35"}}},{"videoRenderer":{"videoId":"BBBBBBBBBBB","title":{"simpleText":"T2"},"longBylineText":{"runs":[{"text":"C"}]}}}]}}
html="<script>var ytInitialData = %s;</script><script>x={\"y\":1};</script>"%json.dumps(data)
p.httpGet=lambda u,**k: html.encode()
r=p.ytSearchWeb("x"); assert [x["id"] for x in r]==["AAAAAAAAAAA","BBBBBBBBBBB"] and r[0]["title"]=="Kifak Inta" and r[0]["duration"]==215 and r[1]["channel"]=="C"
p.httpGet=lambda u,**k: json.dumps(data).encode()
assert len(p.ytSearchApi("x"))==2
# cascade: web+api fail, piped works
def hg(u,**k):
    if "pipedapi.kavin" in u: return json.dumps({"items":[{"url":"/watch?v=CCCCCCCCCCC","title":"P","uploaderName":"U","duration":100}]}).encode()
    raise IOError("403")
p.httpGet=hg; p.ytCmd=lambda:None
r=p.ytSearch("x"); assert r[0]["id"]=="CCCCCCCCCCC"
# everything fails -> readable error
p.httpGet=lambda u,**k:(_ for _ in ()).throw(IOError("403"))
try: p.ytSearch("x"); assert 0
except IOError as e: assert "Web:" in str(e) and "Mirror" in str(e),str(e)
print("PASS youtube search cascade")
# streams
def hg2(u,**k):
    if "youtubei/v1/player" in u: raise IOError("403")
    if "pipedapi.kavin" in u and "/streams/" in u:
        return json.dumps({"audioStreams":[{"url":"http://a/webm","mimeType":"audio/webm","bitrate":160},{"url":"http://a/m4a","mimeType":"audio/mp4; codecs=mp4a","bitrate":128}]}).encode()
    raise IOError("403")
p.httpGet=hg2; p.ytCmd=lambda:None
assert p.ytStreamUrls("abcdefghijk")[0]=="http://a/m4a"
def hg3(u,**k):
    if "youtubei/v1/player" in u: return json.dumps({"streamingData":{"adaptiveFormats":[{"mimeType":"video/mp4","url":"v"},{"mimeType":"audio/mp4; codecs=mp4a","url":"http://g/1","bitrate":50}]}}).encode()
    raise IOError("x")
p.httpGet=hg3; assert p.ytStreamUrls("abcdefghijk")==["http://g/1"]
p.httpGet=lambda u,**k:(_ for _ in ()).throw(IOError("403"))
try: p.ytStreamUrls("abcdefghijk"); assert 0
except IOError as e: assert "innertube" in str(e)
print("PASS youtube stream cascade")
# ranged audio download against a local server
import http.server, threading, tempfile
DATA=os.urandom(2500000)
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def do_GET(s):
        rg=s.headers.get("Range")
        if s.path=="/bad": s.send_response(403); s.end_headers(); return
        a,b=[int(x) for x in rg[6:].split("-")]; b=min(b,len(DATA)-1); ch=DATA[a:b+1]
        s.send_response(206); s.send_header("Content-Range","bytes %d-%d/%d"%(a,b,len(DATA))); s.send_header("Content-Length",str(len(ch))); s.end_headers(); s.wfile.write(ch)
sv=http.server.HTTPServer(("127.0.0.1",0),H); threading.Thread(target=sv.serve_forever,daemon=True).start()
port=sv.server_address[1]; dd=tempfile.mkdtemp()+"/a.m4a"
p.fetchAudio(["http://127.0.0.1:%d/bad"%port,"http://127.0.0.1:%d/ok"%port],dd)
assert open(dd,"rb").read()==DATA
print("PASS ranged audio download + fallback url")
