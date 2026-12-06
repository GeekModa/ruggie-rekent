#!/usr/bin/env python3
"""Ruggie Rekent: game server with Arnaud's Flemish voice from Azure Speech.

Serves the game and answers /tts?t=<text> with an mp3 from Azure
(nl-BE-ArnaudNeural). Every sentence is made once and kept in ./audio, so it is
never paid for twice and plays instantly the next time.

Key: AZURE_SPEECH_KEY, else the Mac Keychain item with service "AzureSpeech"
(the same one Vokapp's tts.py uses). Region: AZURE_SPEECH_REGION, default
francecentral. Stdlib only.

Run:   python3 server.py        then open http://localhost:8765
iPad on the same Wi-Fi: http://<this Mac's name>.local:8765
"""
import hashlib, html, json, os, subprocess, sys, threading, time
import urllib.parse, urllib.request, urllib.error
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = os.path.dirname(os.path.abspath(__file__))
AUDIO = os.path.join(ROOT, "audio")
VOICE = os.environ.get("RUGGIE_VOICE", "nl-BE-ArnaudNeural")
REGION = os.environ.get("AZURE_SPEECH_REGION", "francecentral")
RATE = os.environ.get("RUGGIE_RATE", "")         # normal speed; the game can speed up playback itself
FORMAT = "audio-24khz-48kbitrate-mono-mp3"
MIN_GAP = 3.2                                    # free tier: 20 requests a minute
PORT = int(os.environ.get("PORT", "8765"))

# The cast. Azure has two Flemish voices (Arnaud, Dena); the other two characters
# are those voices with a different pitch and speed.  name: (voice, rate, pitch)
PERSONAS = {
    "arnaud": ("nl-BE-ArnaudNeural", RATE, ""),       # Ruggie
    "dena":   ("nl-BE-DenaNeural",   RATE, ""),       # de juf / verteller
    "vonkje": ("nl-BE-DenaNeural",   "+6%", "+18%"),  # Vonkje, het babydraakje
    "coach":  ("nl-BE-ArnaudNeural", "-4%", "-10%"),  # Coach Opa Draak
    "draak":  ("nl-BE-ArnaudNeural", "-6%", "-22%"),  # Drakenaanval: grote wilde draak (diep)
    "draakin":("nl-BE-DenaNeural",   "-4%", "-12%"),  # Drakenaanval: wilde drakin
}

_key = None
_last = 0.0
_lock = threading.Lock()
_live = 0
_tok = {"t": "", "at": 0.0}                   # Azure speech-to-text token for the page (valid 10 min)                                        # live requests waiting: they go before preloading


def key():
    global _key
    if _key:
        return _key
    k = os.environ.get("AZURE_SPEECH_KEY", "").strip()
    if not k:
        try:
            k = subprocess.run(["security", "find-generic-password", "-s", "AzureSpeech", "-w"],
                               capture_output=True, text=True, timeout=5).stdout.strip()
        except Exception:
            k = ""
    if not k:
        raise RuntimeError("no Azure key (AZURE_SPEECH_KEY or Keychain service AzureSpeech)")
    _key = k
    return k


def clip_path(text, persona="arnaud"):
    voice, rate, pitch = PERSONAS.get(persona, PERSONAS["arnaud"])
    seed = f"{voice}|{rate}|" + (f"{pitch}|" if pitch else "") + text   # Arnaud keeps his old clip names
    h = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]
    return os.path.join(AUDIO, f"rk_{h}.mp3")


def synth(text, persona="arnaud"):
    """Return the path of the clip for text, making it with Azure if needed."""
    global _last
    voice, rate, pitch = PERSONAS.get(persona, PERSONAS["arnaud"])
    path = clip_path(text, persona)
    if os.path.exists(path):
        return path
    with _lock:                      # one Azure call at a time, spaced for the free tier
        if os.path.exists(path):
            return path
        os.makedirs(AUDIO, exist_ok=True)
        said = html.escape(text, quote=True)
        attrs = (f" rate='{rate}'" if rate else "") + (f" pitch='{pitch}'" if pitch else "")
        if attrs:
            said = f"<prosody{attrs}>{said}</prosody>"
        ssml = (f"<speak version='1.0' xml:lang='{voice[:5]}'>"
                f"<voice name='{voice}'>{said}</voice></speak>")
        url = f"https://{REGION}.tts.speech.microsoft.com/cognitiveservices/v1"
        for attempt in range(4):
            wait = MIN_GAP - (time.time() - _last)
            if wait > 0:
                time.sleep(wait)
            _last = time.time()
            req = urllib.request.Request(url, ssml.encode("utf-8"), {
                "Ocp-Apim-Subscription-Key": key(),
                "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": FORMAT,
                "User-Agent": "ruggie-rekent"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    data = r.read()
            except urllib.error.HTTPError as err:
                if err.code in (401, 403):
                    raise RuntimeError(f"Azure refused the key (HTTP {err.code}, region {REGION})")
                if err.code == 429 or err.code >= 500:
                    time.sleep(float(err.headers.get("Retry-After") or 5 * (attempt + 1)))
                    continue
                raise RuntimeError(f"HTTP {err.code}")
            if len(data) < 500:
                raise RuntimeError("empty audio")
            tmp = path + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
            return path
        raise RuntimeError("Azure kept rate-limiting, try again in a minute")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, fmt, *args):
        line = " ".join(str(a) for a in args)
        if "/heard" in line:
            sys.stderr.write(time.strftime("%H:%M:%S ") + urllib.parse.unquote(line)[:400] + "\n")
        elif "/tts" in line or "error" in fmt.lower():
            sys.stderr.write(line[:160] + "\n")

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/":
            self.send_response(302); self.send_header("Location", "/drakenrekenen.html"); self.end_headers(); return
        if u.path == "/where":
            # the launcher (Hammerspoon "ruggg") checks this: a server from another folder gets replaced
            body = ROOT.encode("utf-8")
            self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body); return
        if u.path == "/stoken":
            # short-lived token so the page can use Azure speech recognition without ever seeing the key
            try:
                if time.time() - _tok["at"] > 480:
                    req = urllib.request.Request(f"https://{REGION}.api.cognitive.microsoft.com/sts/v1.0/issueToken", b"",
                                                 {"Ocp-Apim-Subscription-Key": key(), "Content-Length": "0"})
                    with urllib.request.urlopen(req, timeout=10) as r:
                        _tok["t"] = r.read().decode("utf-8"); _tok["at"] = time.time()
                body = json.dumps({"token": _tok["t"], "region": REGION}).encode("utf-8")
                self.send_response(200); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            except Exception as e:
                sys.stderr.write(f"stoken error: {e}\n"); self.send_error(502, "stoken failed")
            return
        if u.path == "/heard":
            self.send_response(204); self.end_headers(); return
        if u.path == "/tts":
            q = urllib.parse.parse_qs(u.query)
            text = (q.get("t") or [""])[0].strip()[:400]
            persona = (q.get("v") or ["arnaud"])[0]
            if persona not in PERSONAS:
                persona = "arnaud"
            if not text:
                self.send_error(400, "no text"); return
            global _live
            _live += 1
            try:
                path = synth(text, persona)
            except Exception as err:
                body = json.dumps({"error": str(err)}).encode()
                self.send_response(502); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
                sys.stderr.write(f"tts  ERROR {err}\n")
                return
            finally:
                _live -= 1
            with open(path, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "public, max-age=31536000")
            self.end_headers()
            self.wfile.write(data)
            return
        if u.path == "/tts/warm":
            # the page sends its fixed phrases here so they are ready before they are needed
            # list: [[text, persona], ...]
            items = json.loads(urllib.parse.parse_qs(u.query).get("list", ["[]"])[0])
            items = [(i[0], i[1] if i[1] in PERSONAS else "arnaud") for i in items
                     if isinstance(i, list) and len(i) == 2 and isinstance(i[0], str) and i[0]]
            missing = [i for i in items if not os.path.exists(clip_path(*i))]
            threading.Thread(target=lambda: [self._safe(*i) for i in missing], daemon=True).start()
            body = json.dumps({"missing": len(missing)}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            return
        return super().do_GET()

    def end_headers(self):
        # the game page itself is never cached, so a new version shows up on the next reload
        if not self.path.startswith("/tts") and not self.path.startswith("/audio"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    @staticmethod
    def _safe(t, persona="arnaud"):
        while _live > 0:
            time.sleep(0.2)
        try:
            synth(t, persona)
        except Exception as err:
            sys.stderr.write(f"warm ERROR {err}\n")


if __name__ == "__main__":
    print(f"Ruggie Rekent on http://localhost:{PORT}  (voices {', '.join(PERSONAS)}, region {REGION})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
