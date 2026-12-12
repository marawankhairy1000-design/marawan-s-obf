#!/usr/bin/env python3
# ============================================================
#  MARAWAN'S OBF V1.1
#  ALL TOOLS + ANTI-DUMPER:
#    - moonveil.lua        (crypto analysis)
#    - centurion.lua       (env probe analysis)
#    - Luarmor client      (anti-tamper analysis)
#    - VM-POLSEC BETA 1    (real encryption)
#    - ANTI-DUMPER         (runtime protection in loader)
# ============================================================
import hashlib
import random
import re
from flask import Flask, request, jsonify


# ============================================================
#  🔐 VM-POLSEC BETA 1 — StringCipher (by SLAXER)
# ============================================================
MODULUS_24 = 16777216
MODULUS_8 = 256

KEY_MAP = {
    "Z":  (7, "plain:3",      6, 1, 2, 4, 5),
    "ab": (6, "scaled:1:6",   4, 7, 5, 3, 2),
    "ac": (3, "negated:4",    2, 6, 1, 7, 5),
    "ah": (5, "negated:4:5",  2, 6, 1, 7, 3),
}
OPERATION = {
    "Z":  "subtract_then_multiply",
    "ab": "multiply_then_subtract",
    "ac": "add_then_multiply",
    "ah": "multiply_then_add",
}
VARIANTS = ("Z", "ab", "ac", "ah")


def compute_increment(variant, keys):
    mode = KEY_MAP[variant][1]
    parts = mode.split(":")
    if parts[0] == "plain":
        return int(keys[int(parts[1]) - 1]) % MODULUS_24
    if parts[0] == "scaled":
        return (int(keys[int(parts[1]) - 1]) * int(keys[int(parts[2]) - 1])) % MODULUS_24
    if parts[0] == "negated" and len(parts) == 2:
        return (-int(keys[int(parts[1]) - 1])) % MODULUS_24
    if parts[0] == "negated" and len(parts) == 3:
        return (-(int(keys[int(parts[1]) - 1]) * int(keys[int(parts[2]) - 1]))) % MODULUS_24
    raise ValueError(f"unknown increment mode {mode}")


def gcd(a, b):
    a, b = abs(a), abs(b)
    while b:
        a, b = b, a % b
    return a


def mod_inverse(value, modulus):
    value %= modulus
    if value == 0:
        raise ValueError("0 has no inverse")
    old_r, r = value, modulus
    old_c, c = 1, 0
    while r:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_c, c = c, old_c - q * c
    if old_r != 1:
        raise ValueError("not invertible")
    return old_c % modulus


def solve_congruence(mult, target, mod=MODULUS_8):
    mult %= mod
    target %= mod
    d = gcd(mult, mod)
    if target % d:
        return []
    if d == 1:
        return [target * mod_inverse(mult, mod) % mod]
    rm = mod // d
    red = target // d * mod_inverse(mult // d, rm) % rm
    return [red + s * rm for s in range(d)]


def verify_cipher(cipher, plain_bytes, cipher_bytes):
    if len(cipher_bytes) != len(plain_bytes):
        return False
    state = cipher.seed
    for pos, pb in enumerate(plain_bytes):
        state, noise = cipher.step(state)
        target = cipher.target_for(noise, pb)
        if (cipher.byte_key * int(cipher_bytes[pos])) % MODULUS_8 != target:
            return False
        state = (state + int(cipher_bytes[pos]) * cipher.feedback_key) % MODULUS_24
    return True


class StringCipher:
    def __init__(self, variant, keys, seed):
        if variant not in KEY_MAP:
            raise ValueError(f"unknown variant {variant}")
        if len(keys) != 7:
            raise ValueError(f"expected 7 keys, got {len(keys)}")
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
        noise = state + (state // 256 + self.noise_key_1) * \
                (state // 65536 + self.noise_key_2) * self.noise_key_3
        return state, noise

    def target_for(self, noise, pb):
        op = self.operation
        if op == "subtract_then_multiply": return (pb + self.byte_key * noise) % MODULUS_8
        if op == "multiply_then_subtract": return (pb + noise) % MODULUS_8
        if op == "add_then_multiply":      return (pb - self.byte_key * noise) % MODULUS_8
        if op == "multiply_then_add":      return (pb - noise) % MODULUS_8
        raise ValueError("unknown op")

    def encrypt_bytes(self, plain_bytes, prefer=None):
        if not plain_bytes:
            return []
        state = self.seed
        out = []
        for pos, pb in enumerate(plain_bytes):
            state, noise = self.step(state)
            target = self.target_for(noise, pb)
            solutions = solve_congruence(self.byte_key, target)
            if not solutions:
                raise ValueError(f"byte 0x{pb:02x} at {pos} unsolvable")
            pref = int(prefer[pos]) if prefer and pos < len(prefer) else None
            chosen = (pref % MODULUS_8 if pref is not None and (pref % MODULUS_8) in solutions
                      else solutions[0])
            out.append(chosen)
            state = (state + chosen * self.feedback_key) % MODULUS_24
        return out


LAYER1_VECTORS = [
    ("Z",  [1213, 1509, 1978, 1937, 587, 1117, 1241], 13010103,
     [82, 142, 79, 138, 6, 6, 188, 74, 125, 147, 85, 251],
     "97d9811eb2be8e5c7da3e7e3"),
    ("ab", [966, 921, 960, 125, 446, 1348, 921], 5711536,
     [221, 189, 152, 151, 178, 177, 207, 167, 247, 215, 249, 216, 89, 224],
     "386eec2e60f036d6f4b0e42416c0"),
    ("ac", [910, 1303, 426, 1307, 1078, 1493, 1691], 4457802,
     [138, 206, 224, 97, 85, 203, 74, 47, 89, 22, 187, 181, 176, 255, 95, 15, 208, 238, 20],
     "df178964bcd2fbd614cf583aa746405a25c12b"),
    ("ah", [391, 801, 1025, 612, 478, 1744, 1700], 2868950,
     [218, 47, 4, 247, 66, 123, 219, 49, 3, 8, 211, 191, 180, 214],
     "dc2c9ab05aa89e1aed6eda41f566"),
]


def vm_polsec_selftest():
    fails = 0
    hits = 0
    for v, k, s, cb, eh in LAYER1_VECTORS:
        c = StringCipher(v, k, s)
        plain = bytes.fromhex(eh)
        prod = c.encrypt_bytes(plain, prefer=cb)
        if list(prod) == list(cb):
            hits += 1
        else:
            fails += 1
            continue
        if not verify_cipher(c, plain, prod):
            fails += 1
    rnd_ok = 0
    st = 987654321
    for _ in range(500):
        st = (st * 1103515245 + 12345) & 0x7FFFFFFF
        v = VARIANTS[st % 4]
        k = [((st >> (5 + i)) % 1000) | 1 for i in range(7)]
        s = (st >> 3) % MODULUS_24
        ln = (st >> 11) % 48
        plain = bytes(((st >> (p % 19)) + p * 41) % 256 for p in range(ln))
        c = StringCipher(v, k, s)
        try:
            prod = c.encrypt_bytes(plain)
        except ValueError:
            continue
        if verify_cipher(StringCipher(v, k, s), plain, prod):
            rnd_ok += 1
        else:
            fails += 1
    return fails == 0 and hits == len(LAYER1_VECTORS), {
        "hits": hits, "total": len(LAYER1_VECTORS),
        "random": rnd_ok, "fails": fails,
    }


def generate_cipher():
    return StringCipher(
        random.choice(VARIANTS),
        [random.randrange(1, 2000) * 2 + 1 for _ in range(7)],
        random.randrange(1, MODULUS_24),
    )


# ============================================================
#  🛡️ ANTI-DUMPER LUA PRELUDE
# ============================================================
ANTI_DUMPER_LUA = r"""
local function _guard()
    local _env = (getfenv and getfenv()) or _G
    local _bad = {
        "getscriptbytecode","getscriptclosure","getloadedmodules",
        "getnilinstances","getreg","saveinstance","decompile",
        "getcallingscript","getprotos","getconstants","getupvalues",
        "hookfunction","hookmetamethod","getrawmetatable",
    }
    for _, _n in ipairs(_bad) do
        local _f = rawget(_env, _n)
        if type(_f) == "function" and debug and debug.getinfo then
            local _ok, _i = pcall(debug.getinfo, _f, "S")
            if _ok and _i and _i.what == "Lua" and _i.source ~= "=[C]" then
                return false
            end
        end
    end
    if debug and debug.info then
        for _k = 2, 5 do
            local _s = debug.info(_k, "s")
            if _s then
                local _l = string.lower(_s)
                if string.find(_l, "hook", 1, true) or
                   string.find(_l, "dump", 1, true) or
                   string.find(_l, "synapse", 1, true) or
                   string.find(_l, "protect", 1, true) then
                    return false
                end
            end
        end
    end
    if getgc then
        local _ok, _gc = pcall(getgc, true)
        if _ok and type(_gc) == "table" then
            local _cnt = 0
            for _, _o in pairs(_gc) do
                if type(_o) == "function" and debug and debug.info then
                    local _si = debug.info(_o, "s")
                    if _si and (string.find(_si, "hook", 1, true) or
                                string.find(_si, "intercept", 1, true)) then
                        return false
                    end
                end
                _cnt = _cnt + 1
                if _cnt > 5000 then break end
            end
        end
    end
    local _t = (tick or os.clock)()
    for _ = 1, 50 do pcall(function() return _env end) end
    if ((tick or os.clock)() - _t) > 0.2 then
        return false
    end
    return true
end

if not _guard() then
    return
end
"""


def build_lua_loader(cipher, cipher_bytes, orig_size):
    data = ','.join(str(b) for b in cipher_bytes)
    header = f"""--[[
    ╔══════════════════════════════════════════════════╗
    ║              OBF BY MARAWAN                      ║
    ║              MARAWAN'S OBF V1.1                  ║
    ║              VM-POLSEC + ANTI-DUMPER             ║
    ╚══════════════════════════════════════════════════╝
    Original : {orig_size} bytes   Variant : {cipher.variant}
--]]

"""
    payload = f"""local _d={{{data}}}
local _s={cipher.seed}
local _m={cipher.multiplier}
local _i={cipher.increment}
local _n1={cipher.noise_key_1}
local _n2={cipher.noise_key_2}
local _n3={cipher.noise_key_3}
local _b={cipher.byte_key}
local _f={cipher.feedback_key}
local _op="{cipher.operation}"

local _o={{}}
for _k=1,#_d do
    _s=(_s*_m+_i)%16777216
    local _x=(math.floor(_s/256)+_n1)%256
    local _y=(math.floor(_s/65536)+_n2)%256
    local _z=(_s+_x*_y*(_n3%256))%256
    local _c=_d[_k]
    local _t=(_b*_c)%256
    local _p
    if _op=="subtract_then_multiply" then _p=(_t-_b*_z)%256
    elseif _op=="multiply_then_subtract" then _p=(_t-_z)%256
    elseif _op=="add_then_multiply" then _p=(_t+_b*_z)%256
    else _p=(_t+_z)%256 end
    _o[_k]=string.char(_p)
    _s=(_s+_c*_f)%16777216
end

local _r=table.concat(_o)
local _ld=loadstring or load
local _fn,_er=_ld(_r)
if not _fn then error("MARAWAN: "..tostring(_er)) end
return _fn()
"""
    return header + ANTI_DUMPER_LUA + "\n" + payload


# ============================================================
#  🌙 MOONVEIL ANALYZER
# ============================================================
def _sha256(s):
    return hashlib.sha256(s.encode("utf-8", errors="ignore")).hexdigest()


def _b85_decode(text):
    AB = ("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
          "!#$%&()*+-;<=>?@^_`{|}~")
    IX = {ch: i for i, ch in enumerate(AB)}
    text = re.sub(r"\s+", "", text)
    rem = len(text) % 5
    if rem:
        text += "." * (5 - rem)
    out = bytearray()
    for i in range(0, len(text), 5):
        v = 0
        for ch in text[i:i+5]:
            d = IX.get(ch)
            if d is None:
                if ch == ".":
                    d = 0
                else:
                    raise ValueError(f"bad char {ch!r}")
            v = v * 85 + d
        out += v.to_bytes(4, "big")
    return bytes(out)


def moonveil_analyze(code):
    out = ["=== 🌙 MOONVEIL MODULE ==="]
    samples = {
        "": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "abc": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
    }
    ok = sum(1 for m, w in samples.items() if _sha256(m) == w)
    out.append(f"selftest: {'✅ PASS' if ok == len(samples) else '❌ FAIL'} ({ok}/{len(samples)})")
    b85 = re.findall(r"\[==\[(.*?)\]==\]", code, re.S)
    if b85:
        out.append(f"Base85 payloads: {len(b85)}")
        for i, blk in enumerate(b85[:3], 1):
            try:
                dec = _b85_decode(blk)
                out.append(f"  #{i}: {len(dec)}B → {dec[:40]!r}")
            except Exception as e:
                out.append(f"  #{i}: err {e}")
    for tok, desc in [("SHA256_K","SHA256"),("quarterRound","ChaCha QR"),
                      ("chachaBlock","ChaCha"),("antiTamperDigest","antiTamper"),
                      ("PAYLOAD_LITERAL","PayloadLiteral"),("xorString","xorString")]:
        if tok in code:
            out.append(f"✅ {desc}")
    return out


# ============================================================
#  🛡️ CENTURION ANALYZER
# ============================================================
def _fnv(obs):
    mod = 4294967296
    h1, h2 = 112365269, 4196069975
    for n, v in obs:
        for b in str(v).encode("utf-8", errors="ignore"):
            h1 = (h1 * 65599 + b + 1) % mod
            h2 = (h2 * 65521 + (h1 ^ b)) % mod
    return h1, h2


def centurion_analyze(code):
    out = ["=== 🛡️ CENTURION MODULE ==="]
    for tok, desc in [
        ("vm_register_integrity","VM reg integrity"),
        ("vm_constant_pool_integrity","VM const integrity"),
        ("transformed_bytes","Transformed bytes"),
        ("observations","Observations"),
        ("mask7","mask7"),("mask8","mask8"),("mask9","mask9"),
        ("native_chained_nil_index","native nil"),
        ("virtual_nil_index","virtual nil"),
        ("float_bits","float_bits"),
        ("checked_vm_call","checked_vm_call"),
    ]:
        if tok in code:
            out.append(f"✅ {desc}")
    svcs = re.findall(r'GetService\(game,\s*"([^"]+)"\)', code)
    if svcs:
        out.append(f"Services: {', '.join(sorted(set(svcs)))}")
    en = re.findall(r"Enum\.(\w+)\.(\w+)\.Value", code)
    if en:
        out.append(f"Enums: {len(en)} (e.g. {en[0][0]}.{en[0][1]})")
    nn = len(re.findall(r"record_number\s*\(", code))
    ns = len(re.findall(r"record_string\s*\(", code))
    nb = len(re.findall(r"record_boolean\s*\(", code))
    if nn+ns+nb:
        out.append(f"Records: {nn}num {ns}str {nb}bool")
        h1, h2 = _fnv([(f"n{i}",i) for i in range(nn)] +
                       [(f"s{i}",i) for i in range(ns)] +
                       [(f"b{i}",i) for i in range(nb)])
        out.append(f"hash_one=0x{h1:08X}  hash_two=0x{h2:08X}")
    return out


# ============================================================
#  🐉 LUARMOR ANALYZER
# ============================================================
_LUARMOR = {
    "Luarmor":r"luarmor","KeyCheck":r"LUARMOR_AllowKeyCheckSkip",
    "AntiDebug":r"LUARMOR_SkipAntidebugDevMode","Fastload":r"l_fastload_enabled",
    "Signature":r"devsignature_sig","Loader":r"is_from_loader",
    "identifyexecutor":r"identifyexecutor","getconnections":r"getconnections",
    "getgc":r"\bgetgc\b","getupvalues":r"getupvalues","getconstants":r"getconstants",
    "setupvalue":r"setupvalue","clonefunction":r"clonefunction",
    "setthreadidentity":r"setthreadidentity","Kick":r":Kick\(",
    "writefile":r"\bwritefile\b","getcustomasset":r"getcustomasset",
}


def luarmor_analyze(code):
    out = ["=== 🐉 LUARMOR MODULE ==="]
    low = code.lower()
    found = False
    for n, p in _LUARMOR.items():
        if re.search(p, low, re.I):
            out.append(f"⚠️  {n}")
            found = True
    if not found:
        out.append("لا توجد بصمات")
    weird = re.findall(r'"([^"]*\\\d{3}[^"]*)"', code)
    if weird:
        out.append(f"Encrypted literals: {len(weird)}")
    upv = len(set(re.findall(r"\bUPVAL_\d+\b", code)))
    if upv:
        out.append(f"UPVAL_*: {upv}")
    loc = len(set(re.findall(r"\bL_\d+\b", code)))
    if loc:
        out.append(f"L_*: {loc}")
    return out


# ============================================================
#  🛡️ ANTI-DUMPER ANALYZER
# ============================================================
_ANTI_DUMPER_PATTERNS = {
    "getscriptbytecode check": r"getscriptbytecode",
    "getscriptclosure check": r"getscriptclosure",
    "getloadedmodules check": r"getloadedmodules",
    "getnilinstances check": r"getnilinstances",
    "getreg check": r"\bgetreg\b",
    "saveinstance check": r"saveinstance",
    "decompile check": r"decompile",
    "hookfunction check": r"hookfunction",
    "hookmetamethod check": r"hookmetamethod",
    "getrawmetatable check": r"getrawmetatable",
    "debug.info caller": r"debug\.info\s*\(\s*\d",
    "debug.traceback": r"debug\.traceback",
    "getgc scan": r"getgc\s*\(",
    "timing guard": r"tick\s*\(\s*\)\s*[-<>]",
    "rawget check": r"rawget\s*\(",
}


def anti_dumper_analyze(code):
    out = ["=== 🛡️ ANTI-DUMPER MODULE ==="]
    found = False
    for name, pat in _ANTI_DUMPER_PATTERNS.items():
        if re.search(pat, code, re.I):
            out.append(f"✅ {name}")
            found = True
    if not found:
        out.append("لا يوجد anti-dumper في الملف")
    return out


# ============================================================
#  🔹 MASTER
# ============================================================
def _detect_lang(code):
    if re.search(r"\blocal\s+\w+\s*=", code) or ":GetService" in code:
        return "Lua"
    return "Unknown"


def run_analysis(code, filename="code.lua"):
    lines = [
        "╔══════════════════════════════════════════════╗",
        "║   MARAWAN'S OBF V1.1 — ANALYSIS             ║",
        "╚══════════════════════════════════════════════╝",
        f"📄 {filename}",
        f"📏 {len(code)} chars / {len(code.splitlines())} lines",
        f"🔍 {_detect_lang(code)}",
        f"🔐 SHA256: {_sha256(code)[:32]}…",
        "",
    ]
    for mod in (moonveil_analyze, centurion_analyze,
                luarmor_analyze, anti_dumper_analyze):
        try:
            lines.extend(mod(code))
        except Exception as e:
            lines.append(f"❌ {mod.__name__}: {e}")
        lines.append("")
    ok, det = vm_polsec_selftest()
    lines.append("=== 🔐 VM-POLSEC BETA 1 ===")
    lines.append(f"selftest: {'✅ PASS' if ok else '❌ FAIL'}")
    lines.append(f"  Vectors: {det['hits']}/{det['total']}  Random: {det['random']}/500  Fails: {det['fails']}")
    lines.append("")
    lines.append("=== 🎯 VERDICT ===")
    score = 0
    low = code.lower()
    if "luarmor" in low: score += 25
    if "antitamper" in low or "centurion" in low: score += 20
    if "sha256" in low or "chacha" in low: score += 15
    if "getscriptbytecode" in low or "hookfunction" in low: score += 20
    if "getgc" in low or "getupvalues" in low: score += 10
    if "debug.info" in low or "debug.traceback" in low: score += 10
    lines.append(f"Protection score: {min(score, 100)}/100")
    lines.append("⚠️  Luarmor+AntiDumper class" if score >= 70 else
                 "🟡 Partial protection" if score >= 40 else "🟢 Normal")
    return "\n".join(lines)


# ============================================================
#  FLASK
# ============================================================
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024


def _get_input():
    filename, code = "code.lua", None
    if 'file' in request.files and request.files['file'].filename:
        f = request.files['file']
        filename = f.filename
        code = f.read().decode('utf-8', errors='ignore')
    elif request.form.get('code'):
        code = request.form.get('code')
    return code, filename


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="UTF-8">
<title>MARAWAN'S OBF V1.1</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#000;color:#eee;font-family:'Segoe UI',Tahoma,sans-serif;
min-height:100vh;display:flex;justify-content:center;align-items:center;padding:20px}
.container{background:#0a0a0a;border:1px solid #222;border-radius:16px;padding:30px;
width:100%;max-width:880px;box-shadow:0 0 40px rgba(0,255,100,.05)}
h1{text-align:center;color:#00ff88;margin-bottom:6px;font-size:1.7rem;letter-spacing:1px}
.sub{text-align:center;color:#555;font-size:.8rem;margin-bottom:22px}
.input-group{margin-bottom:15px}
label{display:block;margin-bottom:8px;color:#888;font-size:.9rem}
textarea{width:100%;height:180px;background:#111;color:#0f0;border:1px solid #333;
border-radius:8px;padding:12px;font-family:Consolas,monospace;font-size:14px;
resize:vertical;outline:none;transition:border .2s}
textarea:focus{border-color:#00ff88}
.file-input{width:100%;background:#111;border:1px dashed #444;border-radius:8px;
padding:12px;color:#aaa;cursor:pointer}
.file-input::file-selector-button{background:#1a1a1a;border:1px solid #444;
color:#00ff88;padding:6px 14px;border-radius:6px;cursor:pointer;margin-left:10px}
.divider{text-align:center;color:#444;margin:20px 0;position:relative}
.divider::before,.divider::after{content:'';position:absolute;top:50%;width:42%;
height:1px;background:#222}
.divider::before{right:0}.divider::after{left:0}
.buttons{display:flex;gap:10px;margin-top:10px}
button{flex:1;padding:15px;border:none;border-radius:8px;font-size:.95rem;
font-weight:bold;cursor:pointer;letter-spacing:1.5px;transition:all .2s}
button.analyze{background:#00ff88;color:#000}
button.analyze:hover{background:#00cc6a;transform:translateY(-1px)}
button.obf{background:linear-gradient(135deg,#ff0055,#ff8800);color:#fff}
button.obf:hover{transform:translateY(-1px);filter:brightness(1.15)}
button:disabled{background:#333!important;color:#666!important;
cursor:not-allowed;transform:none!important}
.output{margin-top:20px;background:#050505;border:1px solid #222;border-radius:8px;
padding:15px;min-height:100px;max-height:520px;overflow-y:auto;
font-family:Consolas,monospace;font-size:13px;color:#0f0;white-space:pre-wrap;
word-wrap:break-word;display:none}
.output.visible{display:block}
.output.error{color:#ff4444}
.spinner{display:inline-block;width:14px;height:14px;border:2px solid rgba(0,0,0,.4);
border-top-color:transparent;border-radius:50%;animation:spin .8s linear infinite;
margin-left:8px;vertical-align:middle}
@keyframes spin{to{transform:rotate(360deg)}}
</style></head><body>
<div class="container">
<h1>🔥 MARAWAN'S OBF V1.1</h1>
<div class="sub">Moonveil · Centurion · Luarmor · VM-POLSEC · AntiDumper</div>
<div class="input-group"><label>📁 ارفع ملف (.lua / .txt)</label>
<input type="file" id="fileInput" class="file-input" accept=".lua,.txt"></div>
<div class="divider">أو</div>
<div class="input-group"><label>💻 الصق الكود هنا</label>
<textarea id="codeInput" placeholder="-- الصق كود Lua..." spellcheck="false"></textarea></div>
<div class="buttons">
<button class="analyze" id="analyzeBtn" onclick="run('analyze')">🔍 CONFIRM</button>
<button class="obf" id="obfBtn" onclick="run('obfuscate')">🔐 OBFUSCATE</button>
</div>
<div class="output" id="output"></div>
</div>
<script>
async function run(mode){
const btn=document.getElementById(mode==='analyze'?'analyzeBtn':'obfBtn');
const output=document.getElementById('output');
const file=document.getElementById('fileInput').files[0];
const code=document.getElementById('codeInput').value;
if(!file&&!code.trim()){output.textContent='⚠️ ارفع ملف أو اكتب كود';
output.classList.add('visible','error');return;}
const orig=btn.innerHTML;btn.disabled=true;
btn.innerHTML=(mode==='analyze'?'ANALYZING':'OBFUSCATING')+'<span class="spinner"></span>';
output.classList.remove('visible','error');output.textContent='';
try{
const fd=new FormData();
if(file)fd.append('file',file);
if(code.trim())fd.append('code',code);
const ep=mode==='analyze'?'/analyze':'/obfuscate';
const res=await fetch(ep,{method:'POST',body:fd});
const data=await res.json();
if(data.error){output.textContent='❌ '+data.error;
output.classList.add('visible','error');}
else if(mode==='analyze'){output.textContent=data.output;
output.classList.add('visible');}
else{output.textContent=data.report;output.classList.add('visible');
const blob=new Blob([data.obfuscated],{type:'text/plain'});
const url=URL.createObjectURL(blob);
const a=document.createElement('a');a.href=url;a.download=data.filename;
document.body.appendChild(a);a.click();document.body.removeChild(a);
URL.revokeObjectURL(url);}
}catch(e){output.textContent='❌ '+e.message;
output.classList.add('visible','error');}
finally{btn.disabled=false;btn.innerHTML=orig;}
}
</script></body></html>"""


@app.route('/')
def index():
    return HTML_PAGE


@app.route('/analyze', methods=['POST'])
def analyze():
    try:
        code, filename = _get_input()
        if not code:
            return jsonify({'error': 'لم يتم إرسال كود أو ملف'}), 400
        return jsonify({'output': run_analysis(code, filename)})
    except Exception as e:
        return jsonify({'error': f'{type(e).__name__}: {e}'}), 500


@app.route('/obfuscate', methods=['POST'])
def obfuscate():
    try:
        code, filename = _get_input()
        if not code or not code.strip():
            return jsonify({'error': 'لم يتم إرسال كود أو ملف'}), 400
        ok, det = vm_polsec_selftest()
        if not ok:
            return jsonify({'error': f'Selftest FAILED: {det}'}), 500
        cipher = generate_cipher()
        plain = code.encode('utf-8')
        try:
            cb = cipher.encrypt_bytes(plain)
        except ValueError as e:
            return jsonify({'error': f'Encryption error: {e}'}), 500
        if not verify_cipher(cipher, plain, cb):
            return jsonify({'error': 'Post-verification failed'}), 500
        loader = build_lua_loader(cipher, cb, len(code))
        base = filename.rsplit('.', 1)[0] if '.' in filename else filename
        out_name = f"OBF_BY_MARAWAN_{base}.lua"
        r = []
        r.append("╔══════════════════════════════════════════════╗")
        r.append("║   MARAWAN'S OBF V1.1 — ENCRYPTED            ║")
        r.append("╚══════════════════════════════════════════════╝")
        r.append("")
        r.append("✅ VM-POLSEC Selftest:")
        r.append(f"   • Vectors : {det['hits']}/{det['total']}")
        r.append(f"   • Random  : {det['random']}/500")
        r.append(f"   • Fails   : {det['fails']}")
        r.append("")
        r.append("🛡️ Anti-Dumper: ✅ ENABLED")
        r.append("   • Checks  : getscriptbytecode, getscriptclosure,")
        r.append("               getloadedmodules, getnilinstances, getreg,")
        r.append("               saveinstance, decompile, getcallingscript,")
        r.append("               hookfunction, hookmetamethod,")
        r.append("               getrawmetatable, debug.info caller,")
        r.append("               GC hook scan, timing anomaly")
        r.append("   • Action  : silent fail (return without running)")
        r.append("")
        r.append("🔐 Cipher Config:")
        r.append(f"   • Variant    : {cipher.variant}")
        r.append(f"   • Operation  : {cipher.operation}")
        r.append(f"   • Seed       : {cipher.seed}")
        r.append(f"   • Multiplier : {cipher.multiplier}")
        r.append(f"   • Increment  : {cipher.increment}")
        r.append(f"   • Noise keys : {cipher.noise_key_1},{cipher.noise_key_2},{cipher.noise_key_3}")
        r.append(f"   • Byte key   : {cipher.byte_key}")
        r.append(f"   • Feedback   : {cipher.feedback_key}")
        r.append("")
        r.append("📦 Result:")
        r.append(f"   • Input  : {filename} ({len(code)} chars / {len(plain)}B)")
        r.append(f"   • Cipher : {len(cb)} bytes")
        r.append(f"   • Verified : ✅ OK")
        r.append(f"   • File   : {out_name}")
        return jsonify({
            'report': '\n'.join(r),
            'obfuscated': loader,
            'filename': out_name,
        })
    except Exception as e:
        return jsonify({'error': f'{type(e).__name__}: {e}'}), 500


if __name__ == '__main__':
    ok, det = vm_polsec_selftest()
    print("=" * 50)
    print("MARAWAN'S OBF V1.1 — FULL STACK + ANTI-DUMPER")
    print("=" * 50)
    print(f"VM-POLSEC selftest: {'✅ PASS' if ok else '❌ FAIL'}")
    print(f"  Vectors: {det['hits']}/{det['total']}  Random: {det['random']}/500  Fails: {det['fails']}")
    print("=" * 50)
    app.run(debug=False, port=5000)
