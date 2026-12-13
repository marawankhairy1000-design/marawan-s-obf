#!/usr/bin/env python3
# MARAWAN INFINITY v20.0
# Mobile-friendly Lua source packer / obfuscator.
# Important: this is reversible obfuscation, NOT encryption or tamper-proof protection.
# Install: pip install Flask
# Run: python app.py
# Production: use a production WSGI server behind HTTPS.

from __future__ import annotations

import secrets
import threading
import time
from collections import defaultdict, deque
from typing import Deque

from flask import Flask, Response, jsonify, request

APP_VERSION = "20.0"
MAX_SOURCE_BYTES = 2 * 1024 * 1024
# JSON escaping can expand a 2 MB source significantly.
MAX_REQUEST_BYTES = 12 * 1024 * 1024
RATE_LIMIT_REQUESTS = 12
RATE_LIMIT_WINDOW_SECONDS = 60

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST_BYTES
app.config["JSON_AS_ASCII"] = False

_rate_lock = threading.Lock()
_rate_events: dict[str, Deque[float]] = defaultdict(deque)

HTML_PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#08090c">
<meta name="description" content="MARAWAN INFINITY Lua source packing studio">
<title>MARAWAN INFINITY v20</title>
<style>
:root{color-scheme:dark;--bg:#08090c;--panel:#11151d;--line:#293140;--muted:#9ba6b8;--text:#f4f6fb;--accent:#b8f7d4;--danger:#ff7777;--blue:#8eb8ff}
*{box-sizing:border-box}body{margin:0;min-height:100vh;background:radial-gradient(ellipse at 50% -20%,#202c3b 0,transparent 58%),var(--bg);color:var(--text);font:15px system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
nav{height:64px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;padding:0 22px;background:#090b10ed;position:sticky;top:0;z-index:5;backdrop-filter:blur(12px)}
.brand{font-weight:900;letter-spacing:.7px}.dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--accent);margin-right:9px;box-shadow:0 0 14px #b8f7d477}nav small{color:var(--muted);font:12px ui-monospace,monospace}
main{max-width:980px;margin:38px auto;padding:0 16px}.hero{text-align:center;margin:0 0 25px}.hero h1{font-size:clamp(29px,6vw,46px);margin:0 0 8px;letter-spacing:-1.5px}.hero p{color:var(--muted);margin:0}
.card{background:linear-gradient(145deg,#151a24,#0e1118);border:1px solid var(--line);border-radius:17px;overflow:hidden;box-shadow:0 18px 60px #0006}.bar{padding:14px 17px;border-bottom:1px solid var(--line);color:var(--muted);font:12px ui-monospace,monospace;display:flex;justify-content:space-between;gap:12px;align-items:center}.bar .live{color:var(--accent)}
.body{padding:18px;display:grid;gap:14px}.upload{border:1px dashed #596779;border-radius:12px;padding:18px;text-align:center;color:#c5ccda;cursor:pointer;background:#ffffff04;transition:.18s}.upload.drag{border-color:var(--accent);background:#b8f7d410}.upload strong{display:block;color:var(--text);margin-bottom:5px}.upload span{font-size:12px;color:var(--muted)}
textarea{width:100%;min-height:300px;resize:vertical;background:#090c12;border:1px solid var(--line);border-radius:11px;padding:15px;color:#e8edf7;font:13px/1.65 ui-monospace,SFMono-Regular,Consolas,monospace;outline:none}textarea:focus{border-color:#9bb8a9}textarea[readonly]{min-height:180px;color:#b9c5d6}
.row{display:flex;gap:10px;flex-wrap:wrap}button{border:0;border-radius:10px;padding:13px 17px;font-weight:850;cursor:pointer;min-height:46px;transition:filter .15s,transform .15s}button:active{transform:translateY(1px)}button:hover{filter:brightness(1.08)}button:disabled{opacity:.55;cursor:wait;transform:none}.primary{background:var(--accent);color:#07110b;flex:1}.secondary{background:#293140;color:#f4f6fb}.download{background:#243c34;color:var(--accent)}
.counter{display:flex;justify-content:space-between;gap:10px;color:var(--muted);font:11px ui-monospace,monospace}.status{display:none;border:1px solid var(--line);border-radius:10px;padding:14px;white-space:pre-wrap;color:var(--accent);font:13px/1.65 ui-monospace,monospace;overflow-wrap:anywhere;background:#080b10}.status.error{color:var(--danger)}.status.info{color:var(--blue)}
.note{color:var(--muted);font-size:12px;line-height:1.7;margin:0}.section-title{font:12px ui-monospace,monospace;color:#c2ccda;letter-spacing:.7px;margin:4px 0 -5px}.footer{text-align:center;color:#687386;font-size:11px;margin:17px 0 28px}
@media(max-width:600px){nav{padding:0 14px}main{margin:25px auto}.body{padding:13px}textarea{min-height:245px}.row button{width:100%}.bar{padding:12px}}
</style>
</head>
<body>
<nav><div class="brand"><span class="dot"></span>MARAWAN INFINITY</div><small>CORE v20.0</small></nav>
<main>
<section class="hero"><h1>Lua Protection Studio</h1><p>Source packing · Randomized transformation · Round-trip verification</p></section>
<section class="card">
 <div class="bar"><span>INPUT.LUA</span><span id="fileName" class="live">NO FILE SELECTED</span></div>
 <div class="body">
  <input id="file" type="file" accept=".lua,.txt,text/plain" hidden>
  <div class="upload" id="upload" role="button" tabindex="0"><strong>Tap to choose a Lua file</strong><span>Or drag and drop a .lua / .txt file here · Maximum 2 MB</span></div>
  <textarea id="source" spellcheck="false" autocapitalize="off" autocomplete="off" autocorrect="off" placeholder="-- Paste your Lua source code here..."></textarea>
  <div class="counter"><span id="chars">0 characters · 0 bytes</span><span>MAX 2 MB</span></div>
  <div class="row"><button class="primary" id="protect">PROTECT LUA</button><button class="secondary" id="clear">CLEAR</button></div>
  <div id="status" class="status" role="status" aria-live="polite"></div>
  <div id="outputArea" hidden>
   <div class="section-title">GENERATED OUTPUT</div>
   <textarea id="output" readonly spellcheck="false" aria-label="Generated Lua output"></textarea>
   <div class="row"><button class="download" id="download">DOWNLOAD .LUA</button><button class="secondary" id="copy">COPY OUTPUT</button></div>
  </div>
  <p class="note"><b>Honest security note:</b> this tool performs reversible obfuscation, not strong encryption. The decoding logic and parameters are included in the generated client-side Lua, so a determined analyst can recover the source. Keep credentials, private keys, license secrets, and important game logic on a trusted server. Uploaded Lua is never executed by this website.</p>
 </div>
</section>
<div class="footer">MARAWAN INFINITY · v20.0 · Mobile-ready interface</div>
</main>
<script nonce="__CSP_NONCE__">
'use strict';
const $=id=>document.getElementById(id);
const MAX_BYTES=2*1024*1024;
let generatedOutput='';
let outputFilename='marawan_infinity_v20.lua';
const bytesOf=s=>new TextEncoder().encode(s).length;
function updateCount(){const s=$('source').value;$('chars').textContent=s.length.toLocaleString()+' characters · '+bytesOf(s).toLocaleString()+' bytes';}
function showStatus(message,type='success'){$('status').className='status'+(type==='error'?' error':type==='info'?' info':'');$('status').textContent=message;$('status').style.display='block';}
function clearOutput(){generatedOutput='';$('output').value='';$('outputArea').hidden=true;}
function loadFile(file){if(!file)return;if(file.size>MAX_BYTES){showStatus('File is larger than the 2 MB limit.','error');return;}if(!/\.(lua|txt)$/i.test(file.name)){showStatus('Choose a .lua or .txt file.','error');return;}const reader=new FileReader();reader.onload=()=>{$('source').value=String(reader.result||'');$('fileName').textContent=file.name.slice(0,42);updateCount();clearOutput();showStatus('File loaded. Ready to protect.','info');};reader.onerror=()=>showStatus('Could not read this file.','error');reader.readAsText(file);}
$('source').addEventListener('input',()=>{updateCount();clearOutput();});
$('upload').addEventListener('click',()=>$('file').click());
$('upload').addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();$('file').click();}});
$('file').addEventListener('change',e=>{loadFile(e.target.files&&e.target.files[0]);e.target.value='';});
for(const eventName of ['dragenter','dragover'])$('upload').addEventListener(eventName,e=>{e.preventDefault();$('upload').classList.add('drag');});
for(const eventName of ['dragleave','drop'])$('upload').addEventListener(eventName,e=>{e.preventDefault();$('upload').classList.remove('drag');});
$('upload').addEventListener('drop',e=>loadFile(e.dataTransfer.files&&e.dataTransfer.files[0]));
$('clear').addEventListener('click',()=>{$('source').value='';$('fileName').textContent='NO FILE SELECTED';$('status').style.display='none';$('file').value='';clearOutput();updateCount();});
$('protect').addEventListener('click',async()=>{
 const code=$('source').value,btn=$('protect');
 if(!code.trim()){showStatus('Paste or upload a Lua script first.','error');return;}
 if(bytesOf(code)>MAX_BYTES){showStatus('Source is larger than the 2 MB limit.','error');return;}
 btn.disabled=true;btn.textContent='PROCESSING...';clearOutput();showStatus('Packing source and verifying the round-trip...','info');
 try{
  const response=await fetch('/protect',{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({code})});
  const data=await response.json().catch(()=>({error:'The server returned an invalid response.'}));
  if(!response.ok||data.error)throw new Error(data.error||('Request failed ('+response.status+')'));
  generatedOutput=data.output;outputFilename=data.filename||'marawan_infinity_v20.lua';
  $('output').value=generatedOutput;$('outputArea').hidden=false;
  showStatus(data.report,'success');
 }catch(error){showStatus('ERROR: '+(error&&error.message?error.message:'Unexpected error'),'error');}
 finally{btn.disabled=false;btn.textContent='PROTECT LUA';}
});
$('download').addEventListener('click',()=>{if(!generatedOutput)return;const blob=new Blob([generatedOutput],{type:'text/plain;charset=utf-8'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=outputFilename;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);});
$('copy').addEventListener('click',async()=>{if(!generatedOutput)return;try{await navigator.clipboard.writeText(generatedOutput);showStatus('Output copied to clipboard.');}catch(_){$('output').focus();$('output').select();showStatus('Select the output and use Copy.','info');}});
updateCount();
</script>
</body></html>'''


def transform_bytes(data: bytes, keys: list[int], steps: list[int]) -> list[int]:
    """Apply reversible per-byte transformations. This is obfuscation, not encryption."""
    result = list(data)
    for key, step in zip(keys, steps):
        result.reverse()
        for index, value in enumerate(result, start=1):
            result[index - 1] = (value + key + index * step) & 0xFF
    return result


def reverse_transform(data: list[int], keys: list[int], steps: list[int]) -> bytes:
    result = list(data)
    for key, step in zip(reversed(keys), reversed(steps)):
        for index, value in enumerate(result, start=1):
            result[index - 1] = (value - key - index * step) & 0xFF
        result.reverse()
    return bytes(result)


def make_lua_output(source: str) -> tuple[str, int, int, int]:
    raw = source.encode("utf-8")
    rounds = 12
    keys = [secrets.randbelow(255) + 1 for _ in range(rounds)]
    steps = [secrets.randbelow(255) + 1 for _ in range(rounds)]
    encoded = transform_bytes(raw, keys, steps)
    if reverse_transform(encoded, keys, steps) != raw:
        raise RuntimeError("Internal round-trip verification failed")

    chunks = [encoded[i:i + 48] for i in range(0, len(encoded), 48)]
    lua_tables = ",\n".join("{" + ",".join(map(str, chunk)) + "}" for chunk in chunks)
    key_list = ",".join(map(str, keys))
    step_list = ",".join(map(str, steps))

    output = f'''-- MARAWAN INFINITY v{APP_VERSION}
-- Reversible Lua source obfuscation. NOT encryption or tamper-proof protection.
local _k={{{key_list}}}
local _s={{{step_list}}}
local _d={{
{lua_tables}
}}
local _b={{}}
for _i=1,#_d do
 local _c=_d[_i]
 for _j=1,#_c do _b[#_b+1]=_c[_j] end
end
for _r=#_k,1,-1 do
 local _key,_step=_k[_r],_s[_r]
 for _i=1,#_b do _b[_i]=(_b[_i]-_key-(_i*_step))%256 end
 local _l,_h=1,#_b
 while _l<_h do _b[_l],_b[_h]=_b[_h],_b[_l];_l=_l+1;_h=_h-1 end
end
local _c={{}}
for _i=1,#_b do _c[_i]=string.char(_b[_i]) end
local _src=table.concat(_c)
local _loader=loadstring or load
if type(_loader)~="function" then error("MARAWAN: Lua loader unavailable") end
local _fn,_err=_loader(_src)
if not _fn then error("MARAWAN: Lua compilation failed: "..tostring(_err)) end
return _fn()
'''
    return output, len(raw), len(encoded), rounds


def _client_ip() -> str:
    # X-Forwarded-For is deliberately ignored unless a trusted proxy is configured.
    return request.remote_addr or "unknown"


def _rate_limited(ip: str) -> bool:
    now = time.monotonic()
    with _rate_lock:
        events = _rate_events[ip]
        while events and now - events[0] >= RATE_LIMIT_WINDOW_SECONDS:
            events.popleft()
        if len(events) >= RATE_LIMIT_REQUESTS:
            return True
        events.append(now)
        if len(_rate_events) > 5000:
            cutoff = now - RATE_LIMIT_WINDOW_SECONDS
            for key in list(_rate_events):
                queue = _rate_events[key]
                while queue and queue[0] < cutoff:
                    queue.popleft()
                if not queue:
                    _rate_events.pop(key, None)
        return False


@app.after_request
def add_security_headers(response: Response) -> Response:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = getattr(request, "csp_policy", "default-src 'none'; frame-ancestors 'none'")
    response.headers["Cache-Control"] = "no-store"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    return response


@app.get("/")
def index() -> Response:
    nonce = secrets.token_urlsafe(18)
    request.csp_policy = (
        "default-src 'self'; "
        f"script-src 'self' 'nonce-{nonce}'; "
        "style-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; img-src 'self' data:; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    )
    return Response(HTML_PAGE.replace("__CSP_NONCE__", nonce), mimetype="text/html; charset=utf-8")


@app.get("/health")
def health():
    return jsonify(status="ok", version=APP_VERSION, max_source_bytes=MAX_SOURCE_BYTES)


@app.post("/protect")
def protect():
    if _rate_limited(_client_ip()):
        return jsonify(error="Rate limit reached. Wait one minute and try again."), 429
    if not request.is_json:
        return jsonify(error="Expected Content-Type: application/json."), 415
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Invalid JSON body."), 400
    code = payload.get("code")
    if not isinstance(code, str) or not code.strip():
        return jsonify(error="Please provide a non-empty Lua script."), 400
    try:
        original_size = len(code.encode("utf-8"))
    except UnicodeEncodeError:
        return jsonify(error="The source contains invalid Unicode text."), 400
    if original_size > MAX_SOURCE_BYTES:
        return jsonify(error="Input is larger than the 2 MB limit."), 413

    try:
        output, source_size, encoded_size, rounds = make_lua_output(code)
        output_size = len(output.encode("utf-8"))
        report = (
            "SUCCESS — OUTPUT GENERATED\n"
            f"Original size: {source_size:,} bytes\n"
            f"Encoded payload: {encoded_size:,} bytes\n"
            f"Output size: {output_size:,} bytes\n"
            f"Randomized transform rounds: {rounds}\n"
            "UTF-8 round-trip: VERIFIED\n"
            "Lua source execution on server: DISABLED\n"
            "Security type: REVERSIBLE OBFUSCATION (NOT ENCRYPTION)\n"
            "Reminder: client-side Lua can be extracted by a determined analyst."
        )
        return jsonify(report=report, output=output, filename="marawan_infinity_v20.lua")
    except Exception:
        app.logger.exception("Packing failed")
        return jsonify(error="The server could not process this script."), 500


@app.errorhandler(413)
def too_large(_error):
    return jsonify(error="Request too large. Maximum source size is 2 MB."), 413


@app.errorhandler(404)
def not_found(_error):
    return jsonify(error="Not found."), 404


@app.errorhandler(405)
def method_not_allowed(_error):
    return jsonify(error="Method not allowed."), 405


if __name__ == "__main__":
    # Development server only. Deploy behind HTTPS with a production WSGI server.
    app.run(host="0.0.0.0", port=5000, debug=False)
