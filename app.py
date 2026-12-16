"""KickMemeScreen — voice and Kick-chat triggered meme overlay for OBS.

Listens to your microphone (Vosk or Whisper, offline), matches what you say
and what viewers type in Kick chat against your memes, and shows the meme in
an OBS Browser Source (http://localhost:8765/screen). Everything is set up
from the local control panel at http://localhost:8765.
"""
import argparse
import asyncio
import base64
import json
import os
import queue
import re
import shutil
import sys
import threading
import time
import unicodedata
import uuid
import webbrowser
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

from aiohttp import ClientSession, ClientTimeout, WSMsgType, web

# Download Whisper models over plain HTTPS (no extra Xet tooling) and send no telemetry.
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

APP_NAME = "KickMemeScreen"
VERSION = "1.1.0"
PORT = 8765
FROZEN = getattr(sys, "frozen", False)
APP_DIR = Path(sys.executable).parent if FROZEN else Path(__file__).parent
RES_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
DATA = APP_DIR / "data"
MEMES_DIR = DATA / "memes"
MODELS_DIR = DATA / "models"
SETTINGS_FILE = DATA / "settings.json"
SAMPLE_RATE = 16000

# Speech languages. "vosk" is the small offline Vosk model (None = Whisper only).
LANGS = {
    "tr": ("Türkçe", "vosk-model-small-tr-0.3", 37),
    "en": ("English", "vosk-model-small-en-us-0.15", 41),
    "es": ("Español", "vosk-model-small-es-0.42", 40),
    "de": ("Deutsch", "vosk-model-small-de-0.15", 46),
    "fr": ("Français", "vosk-model-small-fr-0.22", 42),
    "pt": ("Português", "vosk-model-small-pt-0.3", 32),
    "it": ("Italiano", "vosk-model-small-it-0.22", 50),
    "ru": ("Русский", "vosk-model-small-ru-0.22", 46),
    "uk": ("Українська", "vosk-model-small-uk-v3-small", 144),
    "pl": ("Polski", "vosk-model-small-pl-0.22", 53),
    "nl": ("Nederlands", "vosk-model-small-nl-0.22", 40),
    "ar": ("العربية", None, 0),
    "fa": ("فارسی", "vosk-model-small-fa-0.5", 62),
    "hi": ("हिन्दी", "vosk-model-small-hi-0.22", 44),
    "ja": ("日本語", "vosk-model-small-ja-0.22", 50),
    "ko": ("한국어", "vosk-model-small-ko-0.22", 87),
    "zh": ("中文", "vosk-model-small-cn-0.22", 44),
    "vi": ("Tiếng Việt", "vosk-model-small-vn-0.4", 34),
}
VOSK_BASE_URL = "https://alphacephei.com/vosk/models/"

DEFAULTS = {
    "uiLang": None,              # panel language; None = pick from the browser on first visit
    "speechLang": None,          # spoken language; None = same as the first panel language
    "engine": "vosk",            # vosk | whisper
    "whisperModel": "base",      # tiny | base | small | medium
    "whisperDevice": "cpu",      # cpu | cuda
    "micDevice": None,
    "listenAuto": True,
    "fuzzy": 0.75,
    "cooldown": 10,
    "position": "center",
    "size": 50,
    "animation": "pop",
    "kickChannel": "",
    "kickChatroom": "",
    "kickCustomKey": "",
    "kickAuto": False,
    "kickWho": "all",
    "kickUserCooldown": 30,
    "kickShowUser": "1",
}
VIEW_KEYS = ("position", "size", "kickShowUser", "animation", "uiLang")

# ---------------------------------------------------------------- messages
MSG = {
    "en": {
        "off": "Off", "loading": "Loading speech model…", "listening": "Listening · {engine}",
        "dl": "Downloading the {lang} speech model (~{mb} MB, one time)… {pct}%",
        "whisper_prep": "Preparing Whisper “{size}” (downloaded once, can take a few minutes)…",
        "gpu_fallback": "Couldn't start on the graphics card ({err}); using the CPU instead.",
        "no_vosk": "Vosk has no model for this language. Switch the engine to Whisper.",
        "err": "Error: {err}", "speech_err": "Speech recognition error: {err}",
        "kick_off": "Not connected", "kick_search": "Looking up the channel…", "kick_conn": "Connecting…",
        "kick_on": "Connected · {slug}", "kick_retry": "Connection lost, reconnecting…",
        "kick_fail": "Can't connect — see the log.", "kick_404": "Channel not found. Check the name or enter the chatroom ID.",
        "log_kick_channel": "Kick: channel {slug}", "log_kick_http": "Kick: couldn't read channel info (HTTP {code})",
        "log_kick_exc": "Kick: couldn't read channel info ({err})", "log_kick_room": "Kick: chatroom {room}",
        "log_kick_joined": "Kick: joined the chat", "log_kick_error": "Kick returned an error: {data}",
        "log_kick_conn_err": "Kick connection error: {err}", "log_kick_fired": "Kick: {user} → {cmd}",
        "why_nomeme": "no meme uses this command", "why_perm": "this user isn't allowed to trigger memes",
        "why_user_cd": "per-viewer cooldown hasn't passed", "why_meme_cd": "this meme's cooldown hasn't passed",
        "why_disabled": "this meme is paused",
        "no_screen": "The OBS screen isn't connected, so the meme couldn't be shown.",
        "log_voice": "Voice: “{text}” → {name}", "log_screen_on": "OBS screen connected",
        "log_screen_off": "OBS screen disconnected", "screen_warn": "OBS screen: {msg}",
        "e_nodata": "No data received", "e_nofile": "Choose a file or paste a link",
        "e_nochannel": "Enter your Kick channel name",
    },
    "tr": {
        "off": "Kapalı", "loading": "Ses modeli yükleniyor…", "listening": "Dinliyor · {engine}",
        "dl": "{lang} ses modeli indiriliyor (~{mb} MB, bir kez)… %{pct}",
        "whisper_prep": "Whisper “{size}” hazırlanıyor (bir kez indirilir, birkaç dakika sürebilir)…",
        "gpu_fallback": "Ekran kartıyla başlatılamadı ({err}); işlemciyle devam ediliyor.",
        "no_vosk": "Vosk'un bu dil için modeli yok. Motoru Whisper yap.",
        "err": "Hata: {err}", "speech_err": "Ses tanıma hatası: {err}",
        "kick_off": "Bağlı değil", "kick_search": "Kanal aranıyor…", "kick_conn": "Bağlanıyor…",
        "kick_on": "Bağlı · {slug}", "kick_retry": "Bağlantı koptu, yeniden bağlanıyor…",
        "kick_fail": "Bağlanılamıyor — günlüğe bak.", "kick_404": "Kanal bulunamadı. Adı kontrol et ya da sohbet odası ID gir.",
        "log_kick_channel": "Kick: kanal {slug}", "log_kick_http": "Kick: kanal bilgisi alınamadı (HTTP {code})",
        "log_kick_exc": "Kick: kanal bilgisi alınamadı ({err})", "log_kick_room": "Kick: sohbet odası {room}",
        "log_kick_joined": "Kick: sohbete katılındı", "log_kick_error": "Kick hata verdi: {data}",
        "log_kick_conn_err": "Kick bağlantı hatası: {err}", "log_kick_fired": "Kick: {user} → {cmd}",
        "why_nomeme": "bu komuta bağlı meme yok", "why_perm": "bu kullanıcının yetkisi yok",
        "why_user_cd": "kişi başı bekleme süresi dolmadı", "why_meme_cd": "memenin bekleme süresi dolmadı",
        "why_disabled": "bu meme duraklatılmış",
        "no_screen": "OBS ekranı bağlı değil, meme gösterilemedi.",
        "log_voice": "Ses: “{text}” → {name}", "log_screen_on": "OBS ekranı bağlandı",
        "log_screen_off": "OBS ekranı ayrıldı", "screen_warn": "OBS ekranı: {msg}",
        "e_nodata": "Veri gelmedi", "e_nofile": "Bir dosya seç veya link yapıştır",
        "e_nochannel": "Kick kanal adını yaz",
    },
}


# ---------------------------------------------------------------- storage
class Store:
    def __init__(self):
        self._migrate_old_layout()
        for d in (DATA, MEMES_DIR, MODELS_DIR):
            d.mkdir(exist_ok=True)
        self.settings = dict(DEFAULTS)
        self.memes = []
        if SETTINGS_FILE.exists():
            try:
                raw = json.loads(SETTINGS_FILE.read_text("utf-8"))
                self.settings.update({k: v for k, v in raw.get("settings", {}).items() if k in DEFAULTS})
                self.memes = raw.get("memes", [])
            except Exception as e:
                print("settings.json could not be read:", e)
                shutil.copy(SETTINGS_FILE, SETTINGS_FILE.with_suffix(".broken.json"))

    @staticmethod
    def _migrate_old_layout():
        """Earlier builds kept their data in veri/ (memeler/, ayarlar.json)."""
        old = APP_DIR / "veri"
        if not old.exists() or DATA.exists():
            return
        DATA.mkdir()
        if (old / "memeler").exists():
            shutil.move(str(old / "memeler"), str(MEMES_DIR))
        if (old / "ayarlar.json").exists():
            raw = json.loads((old / "ayarlar.json").read_text("utf-8"))
            raw.get("settings", {}).setdefault("uiLang", "tr")
            raw.get("settings", {}).setdefault("speechLang", "tr")
            SETTINGS_FILE.write_text(json.dumps(raw, ensure_ascii=False, indent=1), "utf-8")
        oldm = old / "modeller"
        if oldm.exists():   # keep already-downloaded models so nothing is fetched twice
            for d in oldm.glob("vosk-model-*"):
                if d.is_dir():
                    (MODELS_DIR / "vosk" / "tr").mkdir(parents=True, exist_ok=True)
                    shutil.move(str(d), str(MODELS_DIR / "vosk" / "tr" / d.name))
            for d in oldm.glob("models--*"):
                (MODELS_DIR / "whisper").mkdir(parents=True, exist_ok=True)
                shutil.move(str(d), str(MODELS_DIR / "whisper" / d.name))
        print("Moved data from veri/ to data/.")

    def save(self):
        tmp = SETTINGS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"settings": self.settings, "memes": self.memes}, ensure_ascii=False, indent=1), "utf-8")
        os.replace(tmp, SETTINGS_FILE)

    def get(self, mid):
        return next((m for m in self.memes if m["id"] == mid), None)

    @staticmethod
    def public(m):
        src = m.get("url") or (f"/memes/{m['file']}" if m.get("file") else "")
        keys = ("id", "title", "phrases", "commands", "type", "duration", "volume", "start", "end", "name", "ver", "enabled")
        return {k: m.get(k) for k in keys} | {"src": src, "enabled": m.get("enabled", True)}


# ---------------------------------------------------------------- matching
def norm(s):
    """Lower-case, strip accents and punctuation so 'Küfürü!' == 'kufuru'. Works for any script."""
    s = s.replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    s = re.sub(r"[^\w\s]|_", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def lev(a, b):
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def matches(text, phrase, threshold):
    if not phrase:
        return False
    if f" {phrase} " in f" {text} " or phrase.replace(" ", "") in text.replace(" ", ""):
        return True   # second check covers languages written without spaces (Japanese, Chinese)
    if threshold >= 1:
        return False
    words, pw = text.split(), len(phrase.split())
    for size in range(max(1, pw - 1), pw + 2):
        for i in range(0, len(words) - size + 1):
            cand = " ".join(words[i:i + size])
            if 1 - lev(cand, phrase) / max(len(cand), len(phrase), 1) >= threshold:
                return True
    return False


# ---------------------------------------------------------------- speech models
def find_vosk_model(lang):
    """Bundled models live in <app>/vosk/<lang>/, downloaded ones in data/models/vosk/<lang>/."""
    for base in (RES_DIR / "vosk" / lang, MODELS_DIR / "vosk" / lang):
        if base.exists():
            for p in [base, *base.iterdir()]:
                if p.is_dir() and ((p / "final.mdl").exists() or (p / "am" / "final.mdl").exists()):
                    return p
    return None


def ensure_vosk_model(lang, progress):
    found = find_vosk_model(lang)
    if found:
        return found
    name, model, mb = LANGS[lang]
    dest = MODELS_DIR / "vosk" / lang
    dest.mkdir(parents=True, exist_ok=True)
    zpath = dest / "download.zip"
    req = Request(VOSK_BASE_URL + model + ".zip", headers={"User-Agent": f"{APP_NAME}/{VERSION}"})
    with urlopen(req, timeout=60) as r, open(zpath, "wb") as f:
        total, done, last = int(r.headers.get("Content-Length", 0)), 0, -1
        while chunk := r.read(1 << 16):
            f.write(chunk)
            done += len(chunk)
            pct = done * 100 // total if total else 0
            if pct != last:
                progress(name, mb, pct)
                last = pct
    with zipfile.ZipFile(zpath) as z:
        z.extractall(dest)
    zpath.unlink()
    return find_vosk_model(lang)


# ---------------------------------------------------------------- listener
class Listener:
    """Reads the microphone (or a WAV file for testing) on a worker thread and
    reports recognised text to the event loop via app.on_text()."""

    def __init__(self, app):
        self.app = app
        self.thread = None
        self.stop_evt = threading.Event()
        self.audio = queue.Queue(maxsize=400)
        self.running = False

    def start(self):
        if self.running:
            return
        self.stop_evt.clear()
        self.running = True
        self.app.fired_keys.clear()   # utterance numbers restart with every listening session
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_evt.set()
        self.running = False

    def _status(self, state, key, **kw):
        self.app.call(self.app.set_listen_status, state, key, kw)

    def _level(self, data):
        import numpy as np
        a = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768
        return float(np.sqrt(np.mean(a * a))) if a.size else 0.0

    def _open_source(self):
        wav = self.app.args.wav
        if wav:
            import wave

            def feed():
                with wave.open(wav, "rb") as w:
                    assert w.getframerate() == SAMPLE_RATE and w.getnchannels() == 1, "WAV must be 16 kHz mono"
                    while not self.stop_evt.is_set():
                        d = w.readframes(SAMPLE_RATE // 4) or b"\0" * (SAMPLE_RATE // 2)
                        self.audio.put(d)
                        time.sleep(0.25)
            threading.Thread(target=feed, daemon=True).start()
            return None
        import sounddevice as sd

        def cb(indata, frames, t, status):
            try:
                self.audio.put_nowait(bytes(indata))
            except queue.Full:
                pass
        stream = sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=SAMPLE_RATE // 4,
                                   device=self.app.store.settings.get("micDevice"),
                                   dtype="int16", channels=1, callback=cb)
        stream.start()
        return stream

    def _run(self):
        stream = None
        try:
            s = self.app.store.settings
            engine, lang = s["engine"], s.get("speechLang") or "en"
            self._status("wait", "loading")
            recognize = self._vosk(lang) if engine == "vosk" else self._whisper(lang)
            while not self.audio.empty():
                self.audio.get_nowait()
            stream = self._open_source()
            self._status("on", "listening", engine="Vosk" if engine == "vosk" else "Whisper")
            recognize()
        except Exception as e:
            self._status("err", "err", err=str(e))
            self.app.call(self.app.log, "speech_err", {"err": repr(e)})
        finally:
            if stream is not None:
                stream.stop()
                stream.close()
            self.running = False
            if self.stop_evt.is_set():
                self._status("", "off")

    def _pump(self, on_chunk):
        last_lvl = 0.0
        while not self.stop_evt.is_set():
            try:
                data = self.audio.get(timeout=0.5)
            except queue.Empty:
                continue
            lvl = self._level(data)
            if time.time() - last_lvl > 0.1:
                self.app.call(self.app.send_level, lvl)
                last_lvl = time.time()
            on_chunk(data, lvl)

    def _vosk(self, lang):
        if not LANGS.get(lang, (0, None))[1]:
            raise RuntimeError(self.app.t("no_vosk"))
        from vosk import KaldiRecognizer, Model, SetLogLevel
        SetLogLevel(-1)
        path = ensure_vosk_model(lang, lambda name, mb, pct: self._status("wait", "dl", lang=name, mb=mb, pct=pct))
        model = Model(str(path))

        def loop():
            rec = KaldiRecognizer(model, SAMPLE_RATE)
            utt = [0]

            def chunk(data, _lvl):
                if rec.AcceptWaveform(data):
                    text = json.loads(rec.Result()).get("text", "")
                    if text:
                        self.app.call(self.app.on_text, text, f"v{utt[0]}", True)
                    utt[0] += 1
                else:
                    part = json.loads(rec.PartialResult()).get("partial", "")
                    if part:
                        self.app.call(self.app.on_text, part, f"v{utt[0]}", False)
            self._pump(chunk)
        return loop

    def _whisper(self, lang):
        import numpy as np
        from faster_whisper import WhisperModel
        s = self.app.store.settings
        size, device = s["whisperModel"], s["whisperDevice"]
        self._status("wait", "whisper_prep", size=size)
        try:
            model = WhisperModel(size, device=device, compute_type="int8" if device == "cpu" else "float16",
                                 download_root=str(MODELS_DIR / "whisper"))
        except Exception as e:
            if device == "cpu":
                raise
            self.app.call(self.app.log, "gpu_fallback", {"err": str(e)})
            model = WhisperModel(size, device="cpu", compute_type="int8", download_root=str(MODELS_DIR / "whisper"))

        def transcribe(seg):
            phrases = [p for m in self.app.store.memes if m.get("enabled", True) for p in m.get("phrases", [])]
            segments, _ = model.transcribe(
                seg, language=lang, beam_size=1, condition_on_previous_text=False, without_timestamps=True,
                initial_prompt=(", ".join(phrases[:40]) or None))   # nudges Whisper towards your trigger words
            return " ".join(x.text for x in segments).strip()

        def loop():
            st = {"buf": [], "noise": 0.01, "silence": 0.0, "utt": 0, "partial": 0.0}

            def chunk(data, lvl):
                speaking = lvl > max(0.015, st["noise"] * 3)
                if not speaking and not st["buf"]:
                    st["noise"] = st["noise"] * 0.95 + lvl * 0.05
                    return
                st["buf"].append(np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768)
                st["silence"] = 0 if speaking else st["silence"] + 0.25
                dur = len(st["buf"]) * 0.25
                if st["silence"] >= 0.75 or dur >= 8:
                    text = transcribe(np.concatenate(st["buf"]))
                    if text:
                        self.app.call(self.app.on_text, text, f"w{st['utt']}", True)
                    st.update(buf=[], silence=0.0, partial=0.0, utt=st["utt"] + 1)
                elif dur - st["partial"] >= 1.5:     # long sentence: try before it ends
                    st["partial"] = dur
                    text = transcribe(np.concatenate(st["buf"]))
                    if text:
                        self.app.call(self.app.on_text, text, f"w{st['utt']}", False)
            self._pump(chunk)
        return loop


# ---------------------------------------------------------------- Kick chat
KICK_KEYS = [("34bf7a0ff419a2a775b9", "us2"), ("32cbd69e4b950bf97679", "us2")]
BROWSER_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                                 "Chrome/131.0 Safari/537.36", "Accept": "application/json"}


class Kick:
    """Read-only Kick chat client (Kick's chat is served over Pusher; no login needed)."""

    def __init__(self, app):
        self.app = app
        self.task = None
        self.user_last = {}

    def status(self, state, key, **kw):
        self.app.kick_state = (state, key, kw)
        self.app.emit({"type": "kick", "state": state, "text": self.app.t(key, **kw)})

    def connect(self):
        self.disconnect()
        self.task = asyncio.ensure_future(self._run())

    def disconnect(self):
        if self.task:
            self.task.cancel()
            self.task = None
        self.status("", "kick_off")

    async def _run(self):
        s, log = self.app.store.settings, self.app.log
        slug = s["kickChannel"]
        log("log_kick_channel", {"slug": slug})
        self.status("wait", "kick_search")
        async with ClientSession(timeout=ClientTimeout(total=15), trust_env=True) as http:
            room = s["kickChatroom"] if str(s["kickChatroom"]).isdigit() else None
            for v in ("v2", "v1"):
                if room:
                    break
                try:
                    async with http.get(f"https://kick.com/api/{v}/channels/{slug}", headers=BROWSER_HEADERS) as r:
                        if r.status == 200:
                            room = ((await r.json(content_type=None)).get("chatroom") or {}).get("id")
                        else:
                            log("log_kick_http", {"code": r.status})
                except Exception as e:
                    log("log_kick_exc", {"err": str(e)})
        if not room:
            self.status("err", "kick_404")
            return
        log("log_kick_room", {"room": room})
        keys = list(KICK_KEYS)
        if re.fullmatch(r"[a-z0-9]+", s.get("kickCustomKey") or "", re.I):
            keys.insert(0, (s["kickCustomKey"], "us2"))
        idx = fails = 0
        while True:
            key, cluster = keys[idx % len(keys)]
            self.status("wait", "kick_conn")
            rejected = False
            try:
                async with ClientSession(trust_env=True) as wsh, wsh.ws_connect(
                        f"wss://ws-{cluster}.pusher.com/app/{key}?protocol=7&client=js&version=8.4.0&flash=false",
                        timeout=15) as ws:
                    async for msg in ws:
                        if msg.type != WSMsgType.TEXT:
                            break
                        ev = json.loads(msg.data)
                        data = ev.get("data")
                        if isinstance(data, str):
                            try:
                                data = json.loads(data)
                            except ValueError:
                                pass
                        name = ev.get("event")
                        if name == "pusher:connection_established":
                            await ws.send_json({"event": "pusher:subscribe",
                                                "data": {"auth": "", "channel": f"chatrooms.{room}.v2"}})
                        elif name == "pusher_internal:subscription_succeeded":
                            fails = 0
                            self.status("on", "kick_on", slug=slug)
                            log("log_kick_joined")
                        elif name == "pusher:ping":
                            await ws.send_json({"event": "pusher:pong", "data": {}})
                        elif name == "pusher:error":
                            log("log_kick_error", {"data": data})
                            if isinstance(data, dict) and 4000 <= (data.get("code") or 0) < 4100:
                                rejected = True     # app key retired: try the next one
                        elif name == "App\\Events\\ChatMessageEvent" and isinstance(data, dict):
                            sender = data.get("sender") or {}
                            self.handle(sender.get("username") or sender.get("slug") or "?", data.get("content") or "",
                                        (sender.get("identity") or {}).get("badges") or [])
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log("log_kick_conn_err", {"err": str(e)})
            idx += rejected
            fails += 1
            too_many = fails >= len(keys) * 2
            self.status("err" if too_many else "wait", "kick_fail" if too_many else "kick_retry")
            await asyncio.sleep(30 if too_many else 3)

    def can_trigger(self, badges):
        who = self.app.store.settings["kickWho"]
        if who == "all":
            return True
        types = [(b.get("type") or "").lower() for b in badges]
        mod = any(t in ("broadcaster", "moderator", "staff") for t in types)
        return mod if who == "mod" else mod or any(t in ("subscriber", "founder", "vip", "og") for t in types)

    def handle(self, user, content, badges, test=False):
        """Returns None when the meme fired, otherwise a translated reason."""
        first = (content.strip().split() or [""])[0].lower()
        if not first.startswith("!"):
            return None
        t = self.app.t
        m = next((m for m in self.app.store.memes if first in (m.get("commands") or [])), None)
        if not m:
            return t("why_nomeme")
        if not m.get("enabled", True):
            return t("why_disabled")
        if not self.can_trigger(badges):
            return t("why_perm")
        s, now, u = self.app.store.settings, time.time(), user.lower()
        if not test and now - self.user_last.get(u, 0) < float(s["kickUserCooldown"]):
            return t("why_user_cd")
        if now - self.app.last_fired.get(m["id"], 0) < float(s["cooldown"]):
            return t("why_meme_cd")
        if not test:
            self.user_last[u] = now
        self.app.log("log_kick_fired", {"user": user, "cmd": first})
        self.app.trigger(m, user, source="test" if test else "kick", text=first, phrase=first)
        return None


# ---------------------------------------------------------------- app
class App:
    def __init__(self, args):
        self.args = args
        self.store = Store()
        self.loop = None
        self.panels, self.screens = set(), set()
        self.listener = Listener(self)
        self.kick = Kick(self)
        self.last_fired = {}
        self.fired_keys = set()
        self.listen_state = ("", "off", {})
        self.kick_state = ("", "kick_off", {})
        self.logs = []          # (time, key, params)
        self.history = []       # recent triggers

    @property
    def lang(self):
        return self.store.settings.get("uiLang") or "en"

    def t(self, key, **kw):
        text = MSG.get(self.lang, MSG["en"]).get(key) or MSG["en"].get(key, key)
        try:
            return text.format(**kw)
        except (KeyError, IndexError):
            return text

    def call(self, fn, *a):
        """Run fn on the event loop (safe from worker threads)."""
        self.loop.call_soon_threadsafe(fn, *a)

    def emit(self, obj, to=None):
        msg = json.dumps(obj, ensure_ascii=False)
        for ws in list(self.panels if to is None else to):
            if not ws.closed:
                asyncio.ensure_future(self._send(ws, msg))

    @staticmethod
    async def _send(ws, msg):
        try:
            await ws.send_str(msg)
        except Exception:
            pass  # the page closed mid-send; it reconnects by itself

    def log(self, key, params=None):
        entry = (time.strftime("%H:%M:%S"), key, params or {})
        self.logs = (self.logs + [entry])[-150:]
        line = self.render_log(entry)
        print(line)
        self.emit({"type": "log", "line": line})

    def render_log(self, e):
        return f"{e[0]}  {self.t(e[1], **e[2])}"

    def set_listen_status(self, state, key, kw):
        self.listen_state = (state, key, kw)
        self.emit({"type": "listen", "state": state, "text": self.t(key, **kw), "running": self.listener.running})

    def send_level(self, lvl):
        self.emit({"type": "level", "value": round(lvl, 4)})

    def view(self):
        return {k: self.store.settings[k] for k in VIEW_KEYS}

    def on_text(self, text, key, final):
        self.emit({"type": "transcript", "text": text, "final": final})
        n = norm(text)
        if not n:
            return
        s, now = self.store.settings, time.time()
        for m in self.store.memes:
            k = key + "|" + m["id"]
            if (not m.get("enabled", True) or k in self.fired_keys
                    or now - self.last_fired.get(m["id"], 0) < float(s["cooldown"])):
                continue
            hit = next((p for p in m.get("phrases", []) if matches(n, norm(p), float(s["fuzzy"]))), None)
            if hit:
                self.fired_keys.add(k)
                self.log("log_voice", {"text": text if len(text) < 80 else text[:77] + "…",
                                       "name": m.get("title") or m.get("name") or "meme"})
                self.trigger(m, source="voice", text=text, phrase=hit)
        if len(self.fired_keys) > 2000:
            self.fired_keys.clear()

    def trigger(self, m, by=None, source="test", text="", phrase=None):
        self.last_fired[m["id"]] = time.time()
        if not self.screens:
            self.emit({"type": "warn", "msg": self.t("no_screen")})
        self.emit({"type": "show", "meme": Store.public(m), "by": by, "view": self.view()}, self.screens)
        item = {"id": m["id"], "time": time.strftime("%H:%M:%S"), "source": source, "by": by, "text": text,
                "phrase": phrase}
        self.history = (self.history + [item])[-30:]
        self.emit({"type": "fired", "item": item})

    def state(self):
        try:
            devices, audio_ok = list_mics(), True
        except Exception:
            devices, audio_ok = [], bool(self.args.wav)
        ls, ks = self.listen_state, self.kick_state
        return {
            "version": VERSION, "settings": self.store.settings,
            "memes": [Store.public(m) for m in self.store.memes],
            "listen": {"state": ls[0], "text": self.t(ls[1], **ls[2]), "running": self.listener.running},
            "kick": {"state": ks[0], "text": self.t(ks[1], **ks[2])},
            "screens": len(self.screens), "devices": devices, "audioOk": audio_ok,
            "logs": [self.render_log(e) for e in self.logs], "history": self.history,
            "langs": [{"code": c, "name": v[0], "vosk": bool(v[1]),
                       "voskReady": bool(v[1]) and find_vosk_model(c) is not None, "voskMB": v[2]}
                      for c, v in LANGS.items()],
        }

    def broadcast_state(self):
        self.emit({"type": "state", "state": self.state()})
        self.emit({"type": "view", "view": self.view()}, self.screens)

    async def restart_listener(self):
        if self.listener.running:
            old = self.listener
            old.stop()
            await asyncio.to_thread(old.thread.join, 15)
            self.listener = Listener(self)
            self.listener.start()


def list_mics():
    import sounddevice as sd
    default_in = sd.default.device[0]
    good_apis = ("MME", "Windows WASAPI", "ALSA", "Core Audio", "PulseAudio")
    return [{"index": i, "name": d["name"], "default": i == default_in}
            for i, d in enumerate(sd.query_devices())
            if d["max_input_channels"] > 0 and sd.query_hostapis(d["hostapi"])["name"] in good_apis]


# ---------------------------------------------------------------- web server
VIDEO_EXT = (".mp4", ".webm", ".mov", ".m4v", ".ogv", ".mkv")


def build_web(app: App):
    routes = web.RouteTableDef()
    web_dir = RES_DIR / "web"

    def page(name):
        async def handler(_):
            return web.FileResponse(web_dir / name, headers={"Cache-Control": "no-cache"})
        return handler

    routes.get("/")(page("panel.html"))
    routes.get("/screen")(page("screen.html"))
    routes.get("/ekran")(page("screen.html"))       # address used by the first Turkish builds

    @routes.get("/ws")
    async def ws_handler(request):
        ws = web.WebSocketResponse(heartbeat=20)
        await ws.prepare(request)
        is_screen = request.query.get("role", request.query.get("rol")) in ("screen", "ekran")
        group = app.screens if is_screen else app.panels
        group.add(ws)
        if is_screen:
            await ws.send_json({"type": "view", "view": app.view()})
            app.log("log_screen_on")
            app.broadcast_state()
        else:
            await ws.send_json({"type": "state", "state": app.state()})
        try:
            async for msg in ws:
                if is_screen and msg.type == WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                    except ValueError:
                        continue
                    if data.get("type") == "warn":
                        app.emit({"type": "warn", "msg": app.t("screen_warn", msg=str(data.get("msg", "")))})
        finally:
            group.discard(ws)
            if is_screen:
                app.log("log_screen_off")
                app.broadcast_state()
        return ws

    @routes.get("/api/state")
    async def get_state(_):
        return web.json_response(app.state())

    @routes.post("/api/settings")
    async def set_settings(request):
        body = await request.json()
        s = app.store.settings
        watched = ("engine", "whisperModel", "whisperDevice", "micDevice", "speechLang")
        before = tuple(s[k] for k in watched)
        for k, v in body.items():
            if k in DEFAULTS:
                s[k] = v
        app.store.save()
        if tuple(s[k] for k in watched) != before:
            asyncio.ensure_future(app.restart_listener())
        if s.get("listenAuto") and s.get("speechLang") and not app.listener.running and before[4] is None:
            app.listener.start()     # first run: start listening once a language has been chosen
        app.broadcast_state()
        return web.json_response({"ok": True})

    @routes.post("/api/listen")
    async def listen(request):
        on = bool((await request.json()).get("on"))
        app.store.settings["listenAuto"] = on
        app.store.save()
        if on:
            app.listener.start()
        else:
            app.listener.stop()
            app.set_listen_status("", "off", {})
        return web.json_response({"ok": True})

    @routes.post("/api/memes")
    async def save_meme(request):
        reader = await request.multipart()
        meta, upload = None, None
        async for part in reader:
            if part.name == "data":
                meta = json.loads(await part.text())
            elif part.name == "file" and part.filename:
                ext = Path(part.filename).suffix.lower()[:8] or ".bin"
                tmp = MEMES_DIR / f"upload-{uuid.uuid4().hex}{ext}"
                with open(tmp, "wb") as f:
                    while chunk := await part.read_chunk(1 << 16):
                        f.write(chunk)
                upload = (tmp, part.filename, ext)
        if meta is None:
            return web.json_response({"error": app.t("e_nodata")}, status=400)
        existing = app.store.get(meta.get("id")) if meta.get("id") else None
        m = dict(existing) if existing else {"id": uuid.uuid4().hex, "created": time.time(), "enabled": True}
        for k in ("title", "phrases", "commands", "duration", "volume", "start", "end", "enabled"):
            if k in meta:
                m[k] = meta[k]
        m["ver"] = int(time.time() * 1000)
        if upload:
            tmp, fname, ext = upload
            if existing and existing.get("file"):
                (MEMES_DIR / existing["file"]).unlink(missing_ok=True)
            m["file"] = f"{m['id']}-{m['ver']}{ext}"
            os.replace(tmp, MEMES_DIR / m["file"])
            m.update(name=fname, url=None, type="video" if ext in VIDEO_EXT else "image")
        elif meta.get("url"):
            if existing and existing.get("file"):
                (MEMES_DIR / existing["file"]).unlink(missing_ok=True)
            vid = re.search(r"\.(mp4|webm|mov|m4v|ogv)(\?|$)", meta["url"], re.I)
            m.update(url=meta["url"], file=None, name=meta["url"].split("/")[-1][:60], type="video" if vid else "image")
        elif not existing:
            return web.json_response({"error": app.t("e_nofile")}, status=400)
        if m["type"] == "image" and not m.get("duration"):
            m["duration"] = 4
        if existing:
            app.store.memes[app.store.memes.index(existing)] = m
        else:
            app.store.memes.append(m)
        app.store.save()
        app.broadcast_state()
        return web.json_response({"ok": True, "id": m["id"]})

    @routes.patch("/api/memes/{id}")
    async def patch_meme(request):
        m = app.store.get(request.match_info["id"])
        if m:
            body = await request.json()
            if "enabled" in body:
                m["enabled"] = bool(body["enabled"])
            app.store.save()
            app.broadcast_state()
        return web.json_response({"ok": bool(m)})

    @routes.delete("/api/memes/{id}")
    async def delete_meme(request):
        m = app.store.get(request.match_info["id"])
        if m:
            if m.get("file"):
                (MEMES_DIR / m["file"]).unlink(missing_ok=True)
            app.store.memes.remove(m)
            app.store.save()
            app.broadcast_state()
        return web.json_response({"ok": True})

    @routes.post("/api/memes/{id}/test")
    async def test_meme(request):
        m = app.store.get(request.match_info["id"])
        if m:
            app.trigger(m, source="test")
        return web.json_response({"ok": bool(m), "screens": len(app.screens)})

    @routes.post("/api/kick")
    async def kick_ctl(request):
        body = await request.json()
        s = app.store.settings
        if body.get("connect"):
            for k in ("kickChannel", "kickChatroom", "kickCustomKey"):
                if k in body:
                    s[k] = str(body[k]).strip()
            s["kickChannel"] = re.sub(r"^(https?://)?(www\.)?kick\.com/", "", s["kickChannel"], flags=re.I) \
                .split("/")[0].split("?")[0].lower()
            if not s["kickChannel"]:
                return web.json_response({"error": app.t("e_nochannel")}, status=400)
            s["kickAuto"] = True
            app.kick.connect()
        else:
            s["kickAuto"] = False
            app.kick.disconnect()
        app.store.save()
        app.broadcast_state()
        return web.json_response({"ok": True})

    @routes.post("/api/kick/test")
    async def kick_test(request):
        reason = app.kick.handle("test", (await request.json()).get("msg", ""), [{"type": "broadcaster"}], test=True)
        return web.json_response({"ok": reason is None, "reason": reason})

    @routes.post("/api/import")
    async def import_browser_export(request):
        """Imports the export file of the earlier browser-only version."""
        data = await request.json()
        n = 0
        for k, v in (data.get("settings") or {}).items():
            if k in ("fuzzy", "cooldown", "position", "size", "kickChannel", "kickChatroom", "kickWho",
                     "kickUserCooldown", "kickShowUser"):
                app.store.settings[k] = v
        for old in data.get("memes") or []:
            m = {"id": old.get("id") or uuid.uuid4().hex, "created": time.time(), "ver": int(time.time() * 1000) + n,
                 "enabled": True, "phrases": old.get("phrases") or [], "commands": old.get("commands") or [],
                 "duration": old.get("duration", 4), "volume": old.get("volume", 80),
                 "start": old.get("start", 0), "end": old.get("end", 0), "type": old.get("type", "image")}
            blob = old.get("blob")
            if isinstance(blob, str) and blob.startswith("data:"):
                head, b64 = blob.split(",", 1)
                ext = {"image/gif": ".gif", "image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp",
                       "video/mp4": ".mp4", "video/webm": ".webm", "video/quicktime": ".mov"}.get(head[5:].split(";")[0], ".bin")
                m["file"] = f"{m['id']}-{m['ver']}{ext}"
                (MEMES_DIR / m["file"]).write_bytes(base64.b64decode(b64))
                m["name"] = m["file"]
            elif old.get("url"):
                m["url"] = m["name"] = old["url"]
            else:
                continue
            prev = app.store.get(m["id"])
            if prev:
                if prev.get("file"):
                    (MEMES_DIR / prev["file"]).unlink(missing_ok=True)
                app.store.memes.remove(prev)
            app.store.memes.append(m)
            n += 1
        app.store.save()
        app.broadcast_state()
        return web.json_response({"ok": True, "count": n})

    wa = web.Application(client_max_size=1024 ** 3)
    wa.add_routes(routes)
    wa.router.add_static("/static", web_dir)
    wa.router.add_static("/memes", MEMES_DIR)    # supports Range requests, so videos can seek
    return wa


async def main(args, ready=None):
    """Runs the local server. `ready` (a dict with an Event) is filled in once it is up
    or found busy, so the window can open."""
    app = App(args)
    app.loop = asyncio.get_running_loop()
    runner = web.AppRunner(build_web(app), access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, "127.0.0.1", PORT).start()
    except OSError:
        print(f"\nPort {PORT} is busy — {APP_NAME} is probably already running.")
        if ready is not None:
            ready["busy"] = True
            ready["event"].set()
        elif not args.no_browser:
            webbrowser.open(f"http://localhost:{PORT}")
            await asyncio.sleep(3)
        return
    if ready is not None:
        ready["app"] = app
        ready["event"].set()
    bar = "─" * 58
    print(f"{bar}\n  {APP_NAME} {VERSION}\n{bar}")
    print(f"  Control panel / Ayar paneli : http://localhost:{PORT}")
    print(f"  OBS Browser Source          : http://localhost:{PORT}/screen")
    print(bar)
    if app.store.settings.get("listenAuto") and app.store.settings.get("speechLang"):
        app.listener.start()
    if app.store.settings.get("kickAuto") and app.store.settings.get("kickChannel"):
        app.kick.connect()
    if args.browser:
        webbrowser.open(f"http://localhost:{PORT}")
    await asyncio.Event().wait()


QUIT_TEXT = {
    "en": "Close KickMemeScreen? Memes stop appearing on stream until you open it again.",
    "tr": "KickMemeScreen kapatılsın mı? Tekrar açana kadar yayında meme çıkmaz.",
}


def run_window(args):
    """Desktop mode: the server runs in the background and the panel opens in the
    program's own window (Windows' built-in WebView2), not in a web browser."""

    import webview

    ready = {"event": threading.Event()}
    threading.Thread(target=lambda: asyncio.run(main(args, ready)), daemon=True).start()
    if not ready["event"].wait(30):
        raise RuntimeError("server did not start")
    lang = "en"
    try:
        lang = json.loads(SETTINGS_FILE.read_text("utf-8"))["settings"].get("uiLang") or "en"
    except Exception:
        pass
    webview.create_window(APP_NAME, f"http://localhost:{PORT}/", width=1320, height=860, min_size=(980, 640),
                          background_color="#0b0c0f", confirm_close=True, text_select=True)
    icon = RES_DIR / "web" / "icon.png"
    webview.start(private_mode=False, storage_path=str(DATA / "webview"),
                  localization={"global.quitConfirmation": QUIT_TEXT.get(lang, QUIT_TEXT["en"])},
                  icon=str(icon) if icon.exists() else None)
    app = ready.get("app")
    if app is not None:
        app.listener.stop()


def selftest():
    """Checks that a packaged build can load every part (run by the build workflow)."""
    from vosk import KaldiRecognizer, Model, SetLogLevel
    SetLogLevel(-1)
    for lang in ("tr", "en"):
        path = find_vosk_model(lang)
        assert path, f"bundled Vosk model missing: {lang}"
        KaldiRecognizer(Model(str(path)), SAMPLE_RATE)
        print(f"vosk {lang} ok:", path.name)
    import ctranslate2
    import faster_whisper  # noqa: F401
    print("whisper ok:", ctranslate2.__version__)
    import sounddevice as sd
    print("audio ok:", sd.get_portaudio_version()[1])
    import webview  # noqa: F401
    if sys.platform == "win32":
        import clr  # noqa: F401  (pythonnet, used by the window)
    print("window ok: pywebview", getattr(webview, "__version__", ""))
    for f in ("panel.html", "screen.html", "fonts.css", "icon.svg"):
        assert (RES_DIR / "web" / f).exists(), f"missing web/{f}"
    assert norm("O KÜFÜRÜ duydum!") == "o kufuru duydum" and matches("bu arada o kufur duydum", "o kufuru duydum", 0.75)
    print("SELFTEST OK")


if __name__ == "__main__":
    if sys.stdout is None or sys.stderr is None:
        # windowed build (no console): keep a log file next to the data instead
        DATA.mkdir(exist_ok=True)
        _log = open(DATA / "kickmemescreen.log", "w", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or _log
        sys.stderr = sys.stderr or _log
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")    # never crash on characters the console can't show
        except Exception:
            pass
    p = argparse.ArgumentParser(prog=APP_NAME)
    p.add_argument("--wav", help="listen to this 16 kHz mono WAV instead of the microphone (testing)")
    p.add_argument("--no-browser", action="store_true", help="run only the server, with no window (testing)")
    p.add_argument("--browser", action="store_true", help="open the panel in your web browser instead of a window")
    p.add_argument("--selftest", action="store_true", help="load every component and exit")
    p.add_argument("--version", action="version", version=f"{APP_NAME} {VERSION}")
    a = p.parse_args()
    if a.selftest:
        selftest()
        sys.exit(0)
    if not a.no_browser and not a.browser:
        try:
            run_window(a)
            os._exit(0)
        except Exception as e:  # no WebView2 / GUI available: fall back to the web browser
            print(f"Window could not open ({e!r}); using the web browser instead.")
            a.browser = True
    try:
        asyncio.run(main(a))
    except KeyboardInterrupt:
        pass
