#!/usr/bin/env python3
# MARAWAN INFINITY v18.0
# Reliable Lua source packer. This is obfuscation, not unbreakable encryption.

from flask import Flask, request, jsonify, Response
import secrets

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

HTML_PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MARAWAN INFINITY v18</title>
<style>
:root{color-scheme:dark;--bg:#070709;--panel:#101014;--line:#292930;--muted:#a1a1aa;--white:#f8fafc;--green:#34d399}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--white);font:15px system-ui,-apple-system,Segoe UI,sans-serif}
nav{height:64px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;padding:0 22px;background:#0b0b0e;position:sticky;top:0;z-index:2}
.brand{font-weight:800;letter-spacing:.5px}.dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--green);margin-right:9px}
nav small{color:var(--muted)}main{max-width:920px;margin:42px auto;padding:0 16px}
.hero{text-align:center;margin-bottom:26px}.hero h1{font-size:clamp(28px,6vw,43px);margin:0 0 8px;letter-spacing:-1px}.hero p{color:var(--muted);margin:0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;overflow:hidden}
.bar{padding:13px 17px;border-bottom:1px solid var(--line);color:var(--muted);font:12px ui-monospace,monospace;display:flex;justify-content:space-between;gap:12px}
.body{padding:18px;display:grid;gap:14px}.upload{border:1px dashed #454550;border-radius:10px;padding:17px;text-align:center;color:#c4c4cc;cursor:pointer}
textarea{width:100%;min-height:300px;resize:vertical;background:#08080b;border:1px solid var(--line);border-radius:10px;padding:15px;color:#e5e7eb;font:13px/1.6 ui-monospace,monospace;outline:none}
textarea:focus{border-color:#777783}.row{display:flex;gap:10px;flex-wrap:wrap}
button{border:0;border-radius:9px;padding:13px 17px;font-weight:700;cursor:pointer}
.primary{background:#f4f4f5;color:#09090b;flex:1}.secondary{background:#24242b;color:#f4f4f5}
button:disabled{opacity:.55;cursor:wait}#status{display:none;border:1px solid var(--line);border-radius:10px;padding:14px;white-space:pre-wrap;color:var(--green);font:13px/1.6 ui-monospace,monospace;overflow-wrap:anywhere}
.note{color:var(--muted);font-size:12px;line-height:1.6;margin:0}
@media(max-width:560px){nav{padding:0 14px}main{margin:26px auto}.body{padding:13px}textarea{min-height:245px}.row button{width:100%}}
</style></head>
<body>
<nav><div class="brand"><span class="dot"></span>MARAWAN INFINITY</div><small>CORE v18.0</small></nav>
<main><section class="hero"><h1>Lua Protection Studio</h1><p>Reliable output · UTF-8 support · Mobile-friendly</p></section>
<section class="card"><div class="bar"><span>INPUT.LUA</span><span id="fileName">NO FILE SELECTED</span></div>
<div class="body"><input id="file" type="file" accept=".lua,.txt,text/plain" hidden>
<div class="upload" id="upload">Tap to choose a .lua or .txt file</div>
<textarea id="source" spellcheck="false" placeholder="-- Paste your Lua script here..."></textarea>
<div class="row"><button class="primary" id="protect">PROTECT LUA</button><button class="secondary" id="clear">CLEAR</button></div>
<div id="status"></div>
<p class="note">Obfuscation is reversible, not unbreakable encryption. The output needs loadstring/load in its target Lua environment. Never place passwords or private server credentials in client-side scripts.</p>
</div></section></main>
<script>
const $=id=>document.getElementById(id);
$('upload').onclick=()=>$('file').click();
$('file').onchange=async e=>{const f=e.target.files[0];if(!f)return;if(f.size>2097152){alert('Maximum file size is 2 MB.');e.target.value='';return;}$('source').value=await f.text();$('fileName').textContent=f.name};
$('clear').onclick=()=>{$('source').value='';$('status').style.display='none';$('file').value='';$('fileName').textContent='NO FILE SELECTED'};
$('protect').onclick=async()=>{
 const code=$('source').value,btn=$('protect'),box=$('status');
 if(!code.trim()){alert('Please paste or upload a Lua script.');return}
 btn.disabled=true;btn.textContent='PROCESSING...';box.style.display='block';box.style.color='var(--muted)';box.textContent='Building protected output...';
 try{
  const r=await fetch('/protect',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code})});
  const d=await r.json();if(!r.ok||d.error)throw new Error(d.error||'Request failed');
  box.style.color='var(--green)';box.textContent=d.report;
  const blob=new Blob([d.output],{type:'text/plain;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');
  a.href=url;a.download='marawan_infinity_v18.lua';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }catch(e){box.style.color='#f87171';box.textContent='ERROR: '+e.message}
 finally{btn.disabled=false;btn.textContent='PROTECT LUA'}
};
</script></body></html>'''

def transform_bytes(data, keys):
    # Apply reversible rounds: reverse bytes, then add a per-round byte key.
    result = list(data)
    for key in keys:
        result.reverse()
        result = [(value + key) & 255 for value in result]
    return result

def reverse_transform(data, keys):
    # Reverse transform_bytes exactly.
    result = list(data)
    for key in reversed(keys):
        result = [(value - key) & 255 for value in result]
        result.reverse()
    return bytes(result)

def make_lua_output(source):
    raw = source.encode("utf-8")
    # Keys are embedded in the client output; they are obfuscation parameters, not secrets.
    keys = [secrets.randbelow(255) + 1 for _ in range(12)]
    encoded = transform_bytes(raw, keys)
    chunks = [encoded[i:i + 40] for i in range(0, len(encoded), 40)]
    lua_tables = ",\n".join("{" + ",".join(map(str, chunk)) + "}" for chunk in chunks)
    key_list = ",".join(map(str, keys))
    output = f'''-- MARAWAN INFINITY v18.0
-- Reversible multi-round Lua source wrapper. Not unbreakable encryption.
local _keys = {{{key_list}}}
local _data = {{
{lua_tables}
}}
local _bytes = {{}}
for _i = 1, #_data do
    local _chunk = _data[_i]
    for _j = 1, #_chunk do
        _bytes[#_bytes + 1] = _chunk[_j]
    end
end
for _round = #_keys, 1, -1 do
    local _key = _keys[_round]
    for _i = 1, #_bytes do
        _bytes[_i] = (_bytes[_i] - _key) % 256
    end
    local _left, _right = 1, #_bytes
    while _left < _right do
        _bytes[_left], _bytes[_right] = _bytes[_right], _bytes[_left]
        _left = _left + 1
        _right = _right - 1
    end
end
local _chars = {{}}
for _i = 1, #_bytes do
    _chars[_i] = string.char(_bytes[_i])
end
local _source = table.concat(_chars)
local _loader = loadstring or load
if type(_loader) ~= "function" then
    error("MARAWAN: loadstring/load is unavailable in this environment")
end
local _fn, _err = _loader(_source)
if not _fn then
    error("MARAWAN: Lua compilation failed: " .. tostring(_err))
end
return _fn()
'''
    if reverse_transform(encoded, keys) != raw:
        raise RuntimeError("Internal encoding verification failed")
    return output, len(raw), len(encoded), len(keys)

@app.get("/")
def index():
    return Response(HTML_PAGE, mimetype="text/html")

@app.post("/protect")
def protect():
    if not request.is_json:
        return jsonify(error="Expected a JSON request."), 400
    payload = request.get_json(silent=True) or {}
    code = payload.get("code")
    if not isinstance(code, str) or not code.strip():
        return jsonify(error="Please provide a non-empty Lua script."), 400
    original_size = len(code.encode("utf-8"))
    if original_size > 2 * 1024 * 1024:
        return jsonify(error="Input is larger than the 2 MB limit."), 413
    try:
        output, source_size, encoded_size, rounds = make_lua_output(code)
        report = (
            "SUCCESS — OUTPUT GENERATED\\n"
            f"Original size: {source_size:,} bytes\\n"
            f"Encoded payload: {encoded_size:,} bytes\\n"
            f"Output size: {len(output.encode('utf-8')):,} bytes\\n"
            f"Transform rounds: {rounds}\\n"
            "UTF-8 round-trip: VERIFIED\\n"
            "Junk code: DISABLED\\n"
            "Anti-debug: NOT INCLUDED\\n"
            "Output: marawan_infinity_v18.lua"
        )
        return jsonify(report=report, output=output)
    except Exception:
        app.logger.exception("Protection failed")
        return jsonify(error="The server could not process this script."), 500

@app.errorhandler(413)
def too_large(_error):
    return jsonify(error="Request too large. Maximum input size is 2 MB."), 413

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
