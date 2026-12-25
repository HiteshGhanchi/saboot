"""Record the test lines in your own voice.  python spikes/record.py  → open http://127.0.0.1:8099
Audio is saved only on this computer, in spikes/data/me/ (ignored by git)."""
import http.server, json, os, re, sys
sys.dont_write_bytecode = True
from common import CUSTOMER
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "me"); os.makedirs(OUT, exist_ok=True)
IDS = {i for i, _, _ in CUSTOMER}
PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Record test lines</title>
<style>body{font:18px/1.5 system-ui,"Nirmala UI";max-width:640px;margin:8vh auto;padding:0 20px;background:#fff;color:#1a1a1a}
#line{font-size:34px;line-height:1.4;min-height:3em;margin:28px 0}button{font:inherit;padding:12px 22px;border:1px solid #888;border-radius:8px;background:#fff;color:#1a1a1a;cursor:pointer;margin:0 8px 8px 0}
button:focus-visible{outline:3px solid #1f6feb;outline-offset:2px}#rec{background:#b3261e;border-color:#b3261e;color:#fff}button:disabled{opacity:.45;cursor:default}#msg{min-height:1.6em;color:#555}</style>
<p id=count></p><p>Say this naturally, as if you were on a support call. Your own wording of English words is fine.</p><div id=line lang=hi></div>
<button id=rec>Record</button><button id=next>Skip</button><p id=msg role=status></p><audio id=play controls hidden></audio>
<script>
const L=__LINES__,$=i=>document.getElementById(i);let n=Math.max(0,L.findIndex(x=>!x.done)),mr,ch=[];
if(L.every(x=>x.done))n=L.length;
function show(){const d=n>=L.length;$('count').textContent=d?'':`Line ${n+1} of ${L.length}`;$('line').textContent=d?'All done. You can close this page.':L[n].text;$('rec').disabled=$('next').disabled=d;$('rec').textContent='Record';$('next').textContent=!d&&L[n].done?'Next':'Skip';$('play').hidden=true}
function wav(b){const s=b.getChannelData(0),v=new DataView(new ArrayBuffer(44+s.length*2)),w=(o,t)=>[...t].forEach((c,i)=>v.setUint8(o+i,c.charCodeAt()));w(0,'RIFF');v.setUint32(4,36+s.length*2,true);w(8,'WAVEfmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,b.sampleRate,true);v.setUint32(28,b.sampleRate*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);w(36,'data');v.setUint32(40,s.length*2,true);s.forEach((x,i)=>v.setInt16(44+i*2,Math.max(-1,Math.min(1,x))*32767,true));return new Blob([v],{type:'audio/wav'})}
$('rec').onclick=async()=>{if(mr&&mr.state=='recording'){mr.stop();return}
 let st;try{st=await navigator.mediaDevices.getUserMedia({audio:true})}catch(e){$('msg').textContent='The microphone is blocked. Allow it for this page and try again.';return}
 ch=[];mr=new MediaRecorder(st);mr.ondataavailable=e=>ch.push(e.data);mr.onstop=async()=>{st.getTracks().forEach(t=>t.stop());
  try{const c=new AudioContext,b=wav(await c.decodeAudioData(await new Blob(ch).arrayBuffer()));const r=await fetch('/save/'+L[n].id,{method:'POST',body:b});if(!r.ok)throw 0;L[n].done=1;$('msg').textContent='Saved. Listen back, record again, or go on.';$('play').src=URL.createObjectURL(b);$('play').hidden=false;$('next').textContent='Next'}catch(e){$('msg').textContent='That did not save. Please record it again.'}$('rec').textContent='Record again';$('next').disabled=false};
 mr.start();$('rec').textContent='Stop';$('next').disabled=true;$('msg').textContent='Recording…'};
$('next').onclick=()=>{n++;$('msg').textContent='';show()};show();
</script>"""
class S(http.server.BaseHTTPRequestHandler):
    def reply(self, code, body=b"", kind="text/plain"):
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path != "/": return self.reply(404)
        lines = [dict(id=i, text=t, done=os.path.exists(f"{OUT}/{i}.wav")) for i, t, _ in CUSTOMER]
        self.reply(200, PAGE.replace("__LINES__", json.dumps(lines, ensure_ascii=False)).encode(), "text/html; charset=utf-8")
    def do_POST(self):
        m = re.fullmatch(r"/save/(\w+)", self.path); n = int(self.headers.get("Content-Length") or 0)
        if not m or m[1] not in IDS or not 1000 < n < 20_000_000 or self.headers.get("Origin") not in (None, "http://127.0.0.1:8099", "http://localhost:8099"): return self.reply(400)
        with open(f"{OUT}/{m[1]}.wav", "wb") as f: f.write(self.rfile.read(n))
        self.reply(200)
    def log_message(self, *a): pass
if __name__ == "__main__":
    print("Open http://127.0.0.1:8099  (Ctrl+C to stop)"); http.server.ThreadingHTTPServer(("127.0.0.1", 8099), S).serve_forever()
