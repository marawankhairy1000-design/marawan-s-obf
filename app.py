#!/usr/bin/env python3
# ============================================================
#  MARAWAN'S OBF (ROBLOX EDITION) - V1.1 / V1.2 / V1.3
#  Modern Dark UI | Ultimate Encryption Engine
# ============================================================
import hashlib
import random
import re
from flask import Flask, request, jsonify

# ============================================================
#  🔐 VM-POLSEC BETA 1 (Used for v1.1 & v1.2)
# ============================================================
MODULUS_24 = 16777216
MODULUS_8 = 256
KEY_MAP = {
    "Z": (7, "plain:3", 6, 1, 2, 4, 5), "ab": (6, "scaled:1:6", 4, 7, 5, 3, 2),
    "ac": (3, "negated:4", 2, 6, 1, 7, 5), "ah": (5, "negated:4:5", 2, 6, 1, 7, 3)
}
OPERATION = {
    "Z": "subtract_then_multiply", "ab": "multiply_then_subtract",
    "ac": "add_then_multiply", "ah": "multiply_then_add"
}
VARIANTS = ("Z", "ab", "ac", "ah")

def compute_increment(variant, keys):
    mode = KEY_MAP[variant][1]
    parts = mode.split(":")
    if parts[0] == "plain": return int(keys[int(parts[1]) - 1]) % MODULUS_24
    if parts[0] == "scaled": return (int(keys[int(parts[1]) - 1]) * int(keys[int(parts[2]) - 1])) % MODULUS_24
    if parts[0] == "negated" and len(parts) == 2: return (-int(keys[int(parts[1]) - 1])) % MODULUS_24
    if parts[0] == "negated" and len(parts) == 3: return (-(int(keys[int(parts[1]) - 1]) * int(keys[int(parts[2]) - 1]))) % MODULUS_24
    raise ValueError("unknown increment mode")

def gcd(a, b):
    a, b = abs(a), abs(b)
    while b:
        a, b = b, a % b
    return a

def mod_inverse(value, modulus):
    value %= modulus
    if value == 0: raise ValueError("no inverse")
    old_r, r = value, modulus
    old_c, c = 1, 0
    while r:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_c, c = c, old_c - q * c
    return old_c % modulus

def solve_congruence(mult, target, mod=MODULUS_8):
    mult %= mod
    target %= mod
    d = gcd(mult, mod)
    if target % d: return []
    if d == 1: return [target * mod_inverse(mult, mod) % mod]
    rm = mod // d
    red = target // d * mod_inverse(mult // d, rm) % rm
    return [red + s * rm for s in range(d)]

class StringCipher:
    def __init__(self, variant, keys, seed):
        self.variant = variant
        self.keys = [int(k) for k in keys]
        self.seed = int(seed) % MODULUS_24
        self.operation = OPERATION[variant]
        mi, _, k1, k2, k3, k4, k5 = KEY_MAP[variant]
        self.multiplier = self.keys[mi - 1]
        self.increment = compute_increment(variant, self.keys)
        self.noise_key_1 = self.keys[k1 - 1]
        self.noise_key_2 = self.keys[k2 - 1]
        self.noise_key_3 = self.keys[k3 - 1]
        self.byte_key = self.keys[k4 - 1]
        self.feedback_key = self.keys[k5 - 1]

    def step(self, state):
        state = (state * self.multiplier + self.increment) % MODULUS_24
        noise = state + (state // 256 + self.noise_key_1) * (state // 65536 + self.noise_key_2) * self.noise_key_3
        return state, noise

    def target_for(self, noise, pb):
        if self.operation == "subtract_then_multiply": return (pb + self.byte_key * noise) % MODULUS_8
        if self.operation == "multiply_then_subtract": return (pb + noise) % MODULUS_8
        if self.operation == "add_then_multiply": return (pb - self.byte_key * noise) % MODULUS_8
        if self.operation == "multiply_then_add": return (pb - noise) % MODULUS_8

    def encrypt_bytes(self, plain_bytes):
        state = self.seed
        out = []
        for pb in plain_bytes:
            state, noise = self.step(state)
            target = self.target_for(noise, pb)
            sols = solve_congruence(self.byte_key, target)
            chosen = sols[0] if sols else (pb ^ self.byte_key)
            out.append(chosen)
            state = (state + chosen * self.feedback_key) % MODULUS_24
        return out

def generate_cipher():
    return StringCipher(
        random.choice(VARIANTS),
        [random.randrange(1, 2000) * 2 + 1 for _ in range(7)],
        random.randrange(1, MODULUS_24)
    )

# ============================================================
#  🛡️ OBFUSCATION ENGINES (v1.1, v1.2, v1.3)
# ============================================================

def build_v1_1(code, cipher):
    c_bytes = cipher.encrypt_bytes(code.encode('utf-8'))
    data = ','.join(str(b) for b in c_bytes)
    return f"""--[[ OBF BY MARAWAN | MODE: v1.1 BASIC ]]
local _d={{{data}}}
local _s={cipher.seed} local _m={cipher.multiplier} local _i={cipher.increment}
local _n1={cipher.noise_key_1} local _n2={cipher.noise_key_2} local _n3={cipher.noise_key_3}
local _b={cipher.byte_key} local _f={cipher.feedback_key} local _op="{cipher.operation}"
local _o={{}}
for _k=1,#_d do
    _s=(_s*_m+_i)%16777216
    local _x=(math.floor(_s/256)+_n1)%256
    local _y=(math.floor(_s/65536)+_n2)%256
    local _z=(_s+_x*_y*(_n3%256))%256
    local _c=_d[_k] local _t=(_b*_c)%256
    local _p
    if _op=="subtract_then_multiply" then _p=(_t-_b*_z)%256
    elseif _op=="multiply_then_subtract" then _p=(_t-_z)%256
    elseif _op=="add_then_multiply" then _p=(_t+_b*_z)%256
    else _p=(_t+_z)%256 end
    _o[_k]=string.char(_p) _s=(_s+_c*_f)%16777216
end
local _r=table.concat(_o)
local _ld=loadstring or load
local _fn,_er=_ld(_r) if not _fn then return end
return _fn()
"""

def build_v1_2(code, cipher):
    c_bytes = cipher.encrypt_bytes(code.encode('utf-8'))
    data = ','.join(str(b) for b in c_bytes)
    guard = r"""
local function _g()
    local _e = getfenv(0) or _G
    if _e.getscriptbytecode or _e.saveinstance or _e.getreg or _e.hookfunction or _e.decompile then return false end
    if debug and debug.info then
        local s = debug.info(2, "s")
        if s and (s:find("hook") or s:find("dump") or s:find("decompile")) then return false end
    end
    return true
end
if not _g() then return end
"""
    return f"""--[[ OBF BY MARAWAN | MODE: v1.2 ADVANCED ]]
{guard}
local _d={{{data}}}
local _s={cipher.seed} local _m={cipher.multiplier} local _i={cipher.increment}
local _n1={cipher.noise_key_1} local _n2={cipher.noise_key_2} local _n3={cipher.noise_key_3}
local _b={cipher.byte_key} local _f={cipher.feedback_key} local _op="{cipher.operation}"
local _o={{}}
for _k=1,#_d do
    _s=(_s*_m+_i)%16777216
    local _x=(math.floor(_s/256)+_n1)%256
    local _y=(math.floor(_s/65536)+_n2)%256
    local _z=(_s+_x*_y*(_n3%256))%256
    local _c=_d[_k] local _t=(_b*_c)%256
    local _p
    if _op=="subtract_then_multiply" then _p=(_t-_b*_z)%256
    elseif _op=="multiply_then_subtract" then _p=(_t-_z)%256
    elseif _op=="add_then_multiply" then _p=(_t+_b*_z)%256
    else _p=(_t+_z)%256 end
    _o[_k]=string.char(_p) _s=(_s+_c*_f)%16777216
end
local _r=table.concat(_o)
local _ld=loadstring or load
local _fn,_er=_ld(_r) if not _fn then return end
return _fn()
"""

def build_v1_3(code, cipher):
    """
    v1.3: Ultra Obfuscation (AES S-Box + Junk Code + Anti-AI + Control Flow Flattening)
    No Math, Full Encryption, Anti-Dump.
    """
    # 1. AES Standard S-Box (Encryption)
    aes_sbox = [
        0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
        0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
        0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
        0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
        0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
        0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
        0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
        0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
        0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
        0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
        0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
        0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
        0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
        0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
        0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
        0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16
    ]
    
    # Inverse S-Box (Decryption)
    inv_sbox = [0] * 256
    for i in range(256):
        inv_sbox[aes_sbox[i]] = i
        
    key = [random.randint(1, 255) for _ in range(16)]
    encrypted = []
    for i, b in enumerate(code.encode('utf-8')):
        encrypted.append(aes_sbox[b ^ key[i % len(key)]])
        
    # Split into chunks to hide array size
    chunks = [encrypted[i:i+20] for i in range(0, len(encrypted), 20)]
    
    lua_chunks = ""
    for i, c in enumerate(chunks):
        lua_chunks += f"local _c{i} = {{{','.join(str(x) for x in c)}}}\n"
        
    lua_chunks += "local _data = {}\n"
    for i in range(len(chunks)):
        lua_chunks += f"for _, v in ipairs(_c{i}) do _data[#_data+1] = v end\n"

    # Junk Code Generation (Anti-AI)
    junk = ""
    for i in range(100):
        junk += f"local _v{i} = {random.randint(100,999)} * {random.randint(1,9)}\n"

    # Opaque Predicates (Always False)
    opaque = """
if (math.sin(1) + math.cos(1)) > 2 then return end
if (2^10 - 1024) ~= 0 then return end
if math.floor(math.pi) ~= 3 then return end
"""

    # Anti-Dump Guard
    anti_dump = """
local _env = getfenv(0) or _G
if _env.getscriptbytecode or _env.getreg or _env.saveinstance or _env.hookfunction then return end
if debug and debug.info then
    local s = debug.info(2, "s")
    if s and (s:find("hook") or s:find("dump") or s:find("decompile")) then return end
end
"""

    return f"""
--[[ OBF BY MARAWAN | MODE: v1.3 MAXIMUM (ANTI-AI) ]]
{anti_dump}
{opaque}
{junk}
{lua_chunks}
local _k = {{{','.join(str(x) for x in key)}}}
local _inv_s = {{{','.join(str(x) for x in inv_sbox)}}}
local _out = {{}}
local _state = 0

while true do
    if _state == 0 then
        _state = 1
    elseif _state == 1 then
        for i = 1, #_data do
            local _b = _data[i]
            local _kx = _k[(i - 1) % #_k + 1]
            local _dec = _inv_s[_b + 1]
            _out[i] = string.char(bit32.bxor(_dec, _kx))
        end
        _state = 2
    elseif _state == 2 then
        local _src = table.concat(_out)
        local _fn = (loadstring or load)(_src)
        if _fn then _fn() end
        _state = 3
    elseif _state == 3 then
        break
    end
end
"""

def analyze_code(code):
    findings = []
    low = code.lower()
    
    if "luraph" in low or "lph_no_upvalues" in low: findings.append("🔥 Luraph Protection Detected")
    if "goofyscator" in low or "packedprogram" in low: findings.append("🛡️ Goofy Guard Detected")
    if "centurion" in low or "vm_register_integrity" in low: findings.append("⚔️ Centurion VM Detected")
    if "moonveil" in low or "chacha" in low: findings.append("🌙 Moonveil Crypto Detected")
    
    dumpers = ["getscriptbytecode", "getreg", "saveinstance", "hookfunction", "decompile"]
    if any(d in low for d in dumpers): findings.append("🚫 Anti-Dump Measures Detected")
    if "opcode" in low or "state ==" in low or "vm" in low: findings.append("⚙️ Virtual Machine (VM) Structure Detected")

    if not findings: findings.append("🟢 Clean (No heavy obfuscation found)")
    return "\n".join(findings)


# ============================================================
#  🌐 FLASK APP & UI (MODERN DARK THEME)
# ============================================================
app = Flask(__name__)

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MARAWAN'S OBFUSCATOR</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
    :root {
        --bg: #000000;
        --surface: #0a0a0a;
        --surface-hover: #121212;
        --border: #ffffff;
        --border-focus: #cccccc;
        --text: #ffffff;
        --text-muted: #888888;
        --accent: #ffffff;
        --accent-hover: #e4e4e7;
        --success: #00ff88;
        --error: #ff4444;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    
    body { 
        background-color: var(--bg); 
        color: var(--text); 
        font-family: 'Inter', sans-serif; 
        min-height: 100vh; 
        display: flex; 
        flex-direction: column; 
        align-items: center; 
        padding: 60px 20px;
    }
    
    .container { width: 100%; max-width: 750px; display: flex; flex-direction: column; gap: 20px; }
    
    .header { text-align: center; margin-bottom: 20px; }
    .header h1 { font-size: 2rem; font-weight: 700; letter-spacing: -0.5px; margin-bottom: 8px; }
    .header p { color: var(--text-muted); font-size: 0.95rem; }
    
    .card {
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 24px;
        display: flex;
        flex-direction: column;
        gap: 16px;
    }

    .upload-btn { 
        background: transparent; 
        color: var(--text); 
        border: 1.5px dashed var(--border); 
        padding: 20px; 
        border-radius: 12px; 
        font-size: 14px; 
        font-weight: 500;
        cursor: pointer; 
        opacity: 0.3; 
        transition: all 0.2s ease; 
        text-align: center; 
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 10px;
    }
    .upload-btn:hover { 
        opacity: 1; 
        background: var(--surface-hover); 
        border-color: var(--border-focus);
    }
    
    textarea { 
        width: 100%; 
        height: 280px; 
        background: var(--bg); 
        color: var(--text); 
        border: 1px solid var(--border); 
        padding: 16px; 
        border-radius: 12px; 
        font-family: 'JetBrains Mono', monospace; 
        font-size: 13px; 
        line-height: 1.6;
        resize: vertical; 
        outline: none; 
        transition: all 0.2s ease;
    }
    textarea:focus { border-color: var(--border-focus); }
    
    .controls { display: flex; gap: 12px; }
    
    .select-wrapper { flex: 1; position: relative; }
    select { 
        width: 100%;
        appearance: none;
        background: var(--bg); 
        color: var(--text); 
        border: 1px solid var(--border); 
        padding: 14px 16px; 
        border-radius: 12px; 
        outline: none; 
        cursor: pointer; 
        font-size: 14px; 
        font-weight: 500;
        font-family: 'Inter', sans-serif;
        transition: all 0.2s ease;
    }
    select:focus { border-color: var(--border-focus); }
    .select-wrapper::after {
        content: '▼';
        font-size: 10px;
        position: absolute;
        right: 16px;
        top: 50%;
        transform: translateY(-50%);
        color: var(--text-muted);
        pointer-events: none;
    }

    .obf-btn { 
        background: var(--accent); 
        color: #000000; 
        border: 1px solid var(--border); 
        padding: 14px 32px; 
        border-radius: 12px; 
        font-size: 15px; 
        font-weight: 700; 
        cursor: pointer; 
        transition: all 0.2s ease; 
        font-family: 'Inter', sans-serif;
        letter-spacing: 0.5px;
    }
    .obf-btn:hover { 
        background: var(--accent-hover); 
        transform: translateY(-2px);
    }
    .obf-btn:disabled { 
        background: var(--surface-hover); 
        color: var(--text-muted); 
        border-color: var(--border-focus);
        cursor: not-allowed; 
        transform: none;
    }
    
    .output-box { 
        display: none; 
        background: var(--bg); 
        border: 1px solid var(--border); 
        padding: 20px; 
        border-radius: 12px; 
        color: var(--text); 
        font-family: 'JetBrains Mono', monospace; 
        font-size: 13px; 
        line-height: 1.6;
        white-space: pre-wrap; 
        max-height: 400px; 
        overflow-y: auto; 
        margin-top: 10px;
    }
    
    ::-webkit-scrollbar { width: 8px; height: 8px; }
    ::-webkit-scrollbar-track { background: var(--bg); border-radius: 4px; }
    ::-webkit-scrollbar-thumb { background: var(--border-focus); border-radius: 4px; }
</style>
</head>
<body>

<div class="container">
    <div class="header">
        <h1>MARAWAN'S OBFUSCATOR</h1>
        <p>Ultimate Roblox Lua Protection Engine</p>
    </div>

    <div class="card">
        <input type="file" id="fileInput" style="display:none" onchange="loadFile(event)">
        <button class="upload-btn" onclick="document.getElementById('fileInput').click()">
            <span>📁</span> Upload .lua file (or paste below)
        </button>

        <textarea id="codeInput" placeholder="-- Paste your Roblox Lua script here..." spellcheck="false"></textarea>

        <div class="controls">
            <div class="select-wrapper">
                <select id="modeSelect">
                    <option value="v1.1">Mode: v1.1 (Basic)</option>
                    <option value="v1.2">Mode: v1.2 (Advanced)</option>
                    <option value="v1.3" selected>Mode: v1.3 (Maximum - Anti-AI)</option>
                </select>
            </div>
            <button class="obf-btn" id="btnObf" onclick="obfuscate()">OBFUSCATE</button>
        </div>

        <div class="output-box" id="outputBox"></div>
    </div>
</div>

<script>
function loadFile(event) {
    const file = event.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = function(e) {
        document.getElementById('codeInput').value = e.target.result;
    };
    reader.readAsText(file);
}

async function obfuscate() {
    const code = document.getElementById('codeInput').value;
    const mode = document.getElementById('modeSelect').value;
    const btn = document.getElementById('btnObf');
    const outBox = document.getElementById('outputBox');

    if (!code.trim()) {
        alert("Please upload or paste a script first!");
        return;
    }

    btn.disabled = true;
    btn.innerText = "OBFUSCATING...";
    outBox.style.display = "block";
    outBox.innerText = "Processing and encrypting...\nPlease wait.";
    outBox.style.color = "var(--text-muted)";

    try {
        const res = await fetch('/protect', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ code: code, mode: mode })
        });
        const data = await res.json();

        if (data.error) {
            outBox.innerText = "ERROR: " + data.error;
            outBox.style.color = "var(--error)";
        } else {
            outBox.innerText = data.report;
            outBox.style.color = "var(--success)";
            
            const blob = new Blob([data.obfuscated], {type: 'text/plain'});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'OBF BY MARAWAN.lua';
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
        }
    } catch (e) {
        outBox.innerText = "Network Error: " + e.message;
        outBox.style.color = "var(--error)";
    } finally {
        btn.disabled = false;
        btn.innerText = "OBFUSCATE";
    }
}
</script>
</body>
</html>
"""

@app.route('/')
def index():
    return HTML_PAGE

@app.route('/protect', methods=['POST'])
def protect():
    try:
        data = request.json
        code = data.get('code', '')
        mode = data.get('mode', 'v1.3')

        if not code.strip():
            return jsonify({'error': 'Empty code.'}), 400

        analysis = analyze_code(code)
        cipher = generate_cipher()
        
        if mode == 'v1.1':
            obf_lua = build_v1_1(code, cipher)
        elif mode == 'v1.2':
            obf_lua = build_v1_2(code, cipher)
        else:
            obf_lua = build_v1_3(code, cipher)

        report = []
        report.append("=== MARAWAN'S OBFUSCATOR ===")
        report.append(f"Mode     : {mode.upper()}")
        report.append(f"In Size  : {len(code)} bytes")
        report.append(f"Out Size : {len(obf_lua)} bytes")
        report.append("")
        report.append("--- ANALYSIS ---")
        report.append(analysis)
        report.append("")
        report.append("✅ File 'OBF BY MARAWAN.lua' downloaded.")
        
        return jsonify({
            'report': '\n'.join(report),
            'obfuscated': obf_lua
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("MARAWAN OBFUSCATOR RUNNING ON http://127.0.0.1:5000")
    app.run(debug=True, port=5000)
