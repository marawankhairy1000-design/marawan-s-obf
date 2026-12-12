#!/usr/bin/env python3
# ============================================================
#  MARAWAN'S OBF (ULTIMATE) - V1.1 / V1.2 / V1.3
#  UI: Pure Black + White Borders | Output: OBF BY MARAWAN.lua
# ============================================================
import hashlib
import random
import re
from flask import Flask, request, jsonify

# ============================================================
#  🔐 VM-POLSEC BETA 1 — StringCipher (Encryption Core)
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
#  🛡️ LUA LOADERS (v1.1, v1.2, v1.3)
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
local _r=table.concat(_o) local _ld=loadstring or load
local _fn,_er=_ld(_r) if not _fn then error("MARAWAN_ERR: "..tostring(_er)) end
return _fn()
"""

def build_v1_2(code, cipher):
    c_bytes = cipher.encrypt_bytes(code.encode('utf-8'))
    data = ','.join(str(b) for b in c_bytes)
    guard = r"""
local function _g()
    if getscriptbytecode or getscriptclosure or saveinstance or getreg or hookfunction then
        local _e = getfenv(0) or _G
        if _e.getscriptbytecode or _e.saveinstance or _e.getreg or _e.hookfunction then return false end
    end
    if debug and debug.info then
        for i=2,4 do local s=debug.info(i,"s") if s and (s:find("hook") or s:find("dump")) then return false end end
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
local _r=table.concat(_o) local _ld=loadstring or load
local _fn,_er=_ld(_r) if not _fn then error("MARAWAN_ERR: "..tostring(_er)) end
return _fn()
"""

def build_v1_3(code, cipher):
    c_bytes = cipher.encrypt_bytes(code.encode('utf-8'))
    chunks = [c_bytes[i:i+15] for i in range(0, len(c_bytes), 15)]
    chunk_str = "local _chunks = {\n"
    for c in chunks:
        chunk_str += f"  {{{','.join(str(b) for b in c)}}},\n"
    chunk_str += "}\n"

    guard = r"""
local _guardState = 0
local function _checkIntegrity()
    local _env = (getfenv and getfenv()) or _G
    if _env.getscriptbytecode or _env.getreg or _env.saveinstance then return false end
    if debug and debug.info then
        local _info = debug.info(2, "s")
        if _info and (_info:find("hook") or _info:find("decompile")) then return false end
    end
    return true
end
if not _checkIntegrity() then return end
"""

    return f"""--[[ OBF BY MARAWAN | MODE: v1.3 MAXIMUM ]]
{guard}
local _state = 1
local _junk = 0
while true do
    if _state == 1 then
        _junk = _junk + math.random(1, 100)
        _state = 2
    elseif _state == 2 then
{chunk_str}
        _state = 3
    elseif _state == 3 then
        local _d = {{}}
        local _idx = 1
        for _, c in ipairs(_chunks) do
            for _, b in ipairs(c) do _d[_idx] = b _idx = _idx + 1 end
        end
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
        local _r=table.concat(_o) local _ld=loadstring or load
        local _fn,_er=_ld(_r) if not _fn then error("MARAWAN_ERR: "..tostring(_er)) end
        return _fn()
    end
end
"""

def analyze_code(code):
    findings = []
    low = code.lower()
    
    if "luraph" in low or "lph_no_upvalues" in low:
        findings.append("🔥 Luraph Protection Detected")
    if "goofyscator" in low or "packedprogram" in low:
        findings.append("🛡️ Goofy Guard Detected")
    if "centurion" in low or "vm_register_integrity" in low:
        findings.append("⚔️ Centurion VM Detected")
    if "moonveil" in low or "chacha" in low:
        findings.append("🌙 Moonveil Crypto Detected")
    
    dumpers = ["getscriptbytecode", "getreg", "saveinstance", "hookfunction", "decompile"]
    if any(d in low for d in dumpers):
        findings.append("🚫 Anti-Dump Measures Detected")
        
    if "opcode" in low or "state ==" in low or "vm" in low:
        findings.append("⚙️ Virtual Machine (VM) Structure Detected")

    if not findings:
        findings.append("🟢 No known heavy obfuscation detected (Clean).")
        
    return "\n".join(findings)


# ============================================================
#  🌐 FLASK APP & UI (PURE BLACK + WHITE BORDERS)
# ============================================================
app = Flask(__name__)

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MARAWAN'S OBFUSCATOR</title>
<style>
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }
    body { background: #000000; color: #ffffff; min-height: 100vh; display: flex; flex-direction: column; align-items: center; padding: 40px 20px; }
    
    .container { width: 100%; max-width: 800px; display: flex; flex-direction: column; gap: 15px; }
    
    /* Upload Button - Opacity 0.3 with White Border */
    .upload-btn { 
        background: #000; color: #fff; border: 1px solid #ffffff; padding: 15px; 
        border-radius: 8px; font-size: 16px; cursor: pointer; 
        opacity: 0.3; transition: 0.3s; text-align: center; 
    }
    .upload-btn:hover { opacity: 1; background: #111; }
    
    /* Input Textarea - White Border */
    textarea { 
        width: 100%; height: 300px; background: #000; color: #fff; 
        border: 1px solid #ffffff; padding: 15px; border-radius: 8px; 
        font-family: 'Consolas', monospace; font-size: 14px; resize: vertical; outline: none; 
    }
    textarea:focus { border-color: #aaaaaa; }
    
    /* Obfuscate Button */
    .obf-btn { 
        background: #ffffff; color: #000000; border: 1px solid #ffffff; padding: 18px; 
        border-radius: 8px; font-size: 18px; font-weight: bold; cursor: pointer; 
        transition: 0.3s; text-transform: uppercase; letter-spacing: 2px;
    }
    .obf-btn:hover { background: #cccccc; border-color: #cccccc; }
    .obf-btn:disabled { background: #000; color: #666; border-color: #666; cursor: not-allowed; }
    
    /* Mode Selector - White Border */
    .mode-container { display: flex; justify-content: space-between; align-items: center; }
    select { background: #000; color: #fff; border: 1px solid #ffffff; padding: 10px; border-radius: 8px; outline: none; cursor: pointer; font-size: 14px; width: 100%; }
    
    /* Output - White Border */
    .output-box { 
        display: none; background: #000; border: 1px solid #ffffff; 
        padding: 20px; border-radius: 8px; color: #00ff00; 
        font-family: 'Consolas', monospace; font-size: 13px; white-space: pre-wrap; 
        max-height: 400px; overflow-y: auto; 
    }
</style>
</head>
<body>

<div class="container">
    <!-- Upload Button -->
    <input type="file" id="fileInput" style="display:none" onchange="loadFile(event)">
    <button class="upload-btn" onclick="document.getElementById('fileInput').click()">UPLOAD FILE (.lua)</button>

    <!-- Input -->
    <textarea id="codeInput" placeholder="-- Paste your Lua code here..."></textarea>

    <!-- Mode & Obfuscate -->
    <div class="mode-container">
        <select id="modeSelect">
            <option value="v1.1">Mode: v1.1 (Basic)</option>
            <option value="v1.2">Mode: v1.2 (Advanced)</option>
            <option value="v1.3" selected>Mode: v1.3 (Maximum)</option>
        </select>
    </div>
    
    <button class="obf-btn" id="btnObf" onclick="obfuscate()">OBFUSCATE</button>

    <!-- Output -->
    <div class="output-box" id="outputBox"></div>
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
    outBox.style.color = "#fff";

    try {
        const res = await fetch('/protect', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ code: code, mode: mode })
        });
        const data = await res.json();

        if (data.error) {
            outBox.innerText = "ERROR: " + data.error;
            outBox.style.color = "#ff4444";
        } else {
            outBox.innerText = data.report;
            outBox.style.color = "#00ff00";
            
            // Auto-download file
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
        outBox.style.color = "#ff4444";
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

        # 1. Analyze
        analysis = analyze_code(code)

        # 2. Encrypt based on mode
        cipher = generate_cipher()
        
        if mode == 'v1.1':
            obf_lua = build_v1_1(code, cipher)
        elif mode == 'v1.2':
            obf_lua = build_v1_2(code, cipher)
        else:
            obf_lua = build_v1_3(code, cipher)

        # 3. Build Report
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
