"""KickMemeScreen — voice and chat triggered meme overlay for OBS.

Copyright (C) 2026 Anilmert0606 — https://github.com/Anilmert0606/KickMemeScreen
Licensed under the GNU GPL v3 with additional terms (keep the credit, use another
name for modified versions): see LICENSE and NOTICE.md.
SPDX-License-Identifier: GPL-3.0-only

Listens to your microphone (Vosk or Whisper, offline), matches what you say
and what viewers type in Kick chat against your memes, and shows the meme in
an OBS Browser Source (http://localhost:8765/screen). Everything is set up
from the local control panel at http://localhost:8765.
"""
import argparse
import asyncio
import base64
import hashlib
from html import escape as html_escape
import json
import os
import platform
import queue
import random
import re
import shutil
import subprocess
import sys
import tempfile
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
VERSION = "1.9.0"
REPO = "Anilmert0606/KickMemeScreen"
PORT = 8765
FROZEN = getattr(sys, "frozen", False)
APP_DIR = Path(sys.executable).parent if FROZEN else Path(__file__).parent
RES_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
DATA = APP_DIR / "data"
MEMES_DIR = DATA / "memes"
MODELS_DIR = DATA / "models"
SETTINGS_FILE = DATA / "settings.json"
STATS_FILE = DATA / "stats.json"
UPDATE_DIR = DATA / "update"
PACKS_DIR = RES_DIR / "packs"
SAMPLE_RATE = 16000
VOSK_MIN_CONF = 0.6       # a final word Vosk is less sure of than this doesn't fire a meme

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
    "exitAnimation": "shrink",
    "posX": 50,
    "posY": 50,
    "kickChannel": "",
    "kickChatroom": "",
    "kickCustomKey": "",
    "kickAuto": False,
    "kickWho": "all",
    "kickUserCooldown": 30,
    "kickShowUser": "1",
    "twitchChannel": "",
    "twitchAuto": False,
    "youtubeChannel": "",
    "youtubeAuto": False,
    "updateCheck": True,
    "queueMode": "queue",        # queue: one meme after another · together: on top of each other
    "fill": False,               # False, "fit" (whole meme, blurred sides) or "cover" (fills and crops)
    "hearLocal": True,           # the app plays meme sounds on this PC too, so the streamer hears them
    "rehearsal": False,          # memes show only in the app's preview, not on stream
    "blockedUsers": [],          # chat names whose commands are ignored
    "pointsOn": False, "pointsOnly": False, "pointsCd": 30, "pointsUserCd": 60, "pointsMax": 3,
              # Kick channel points: viewers spend points on a meme (needs "Connect with Kick")
    "cmdOn": False,              # voice commands for OBS ("Jarvis, game mode" → switch scene)
    "cmdWake": "",               # the word said before a command
    "cmds": [],                  # [{"id", "phrase", "action", "target"}]
    "obsPort": 4455,             # OBS WebSocket (only for voice commands)
    "obsPassword": "",
    "alerts": {},                # follow/sub/gift/raid → {"on", "text", "file", "type", "name", "volume", "duration", "start", "end", look}; empty text = the default text
    "chatAsked": False,
    "listOptIn": None,           # shown in the public list of streamers using the app: None = not asked yet
    "listId": "",                # random id of this copy, so only it can change or remove its channels there
    "listJoined": [],            # "platform:channel" entries this copy added to the list          # the "connect your chat" step was shown (first run, or first start of 1.5)
    "shortcut": {},              # the desktop shortcut made at first start (Windows build): {"exe", "lnk"}
}
ALERT_KINDS = ("follow", "sub", "gift", "raid")
ANIMATIONS = ("pop", "slide", "drop", "left", "right", "zoom", "spin", "shake", "fade")
EXIT_ANIMATIONS = ("shrink", "fade", "drop", "rise", "left", "right", "zoom", "spin")
LIST_URL = os.environ.get("KMS_LIST_URL") or "https://kms-list.mcwikidiscord.workers.dev"
EVENTS_URL = os.environ.get("KMS_EVENTS_URL") or "wss://kms-events.mcwikidiscord.workers.dev"   # opt-in list of streamers using the app
VIEW_KEYS = ("position", "posX", "posY", "size", "kickShowUser", "animation", "exitAnimation", "uiLang", "queueMode", "rehearsal", "hearLocal", "fill")
PLATFORMS = ("kick", "twitch", "youtube")

# ---------------------------------------------------------------- messages
MSG = {
    "en": {
        "off": "Off", "loading": "Loading speech model…", "listening": "Listening · {engine}",
        "dl": "Downloading the {lang} speech model (~{mb} MB, one time)… {pct}%",
        "whisper_prep": "Preparing Whisper “{size}” (downloaded once, can take a few minutes)…",
        "gpu_fallback": "Couldn't start on the graphics card ({err}); using the CPU instead.",
        "no_vosk": "Vosk has no model for this language. Switch the engine to Whisper.",
        "err": "Error: {err}", "teach_nolisten": "Start listening (Live page, Vosk engine) first, then try again.", "speech_err": "Speech recognition error: {err}",
        "kick_off": "Not connected", "kick_search": "Looking up the channel…", "kick_conn": "Connecting…",
        "kick_on": "Connected · {slug}", "kick_retry": "Connection lost, reconnecting…",
        "kick_fail": "Can't connect — see the log.", "kick_404": "Channel not found. Check the name or enter the chatroom ID.",
        "log_kick_channel": "Kick: channel {slug}", "log_kick_http": "Kick: couldn't read channel info (HTTP {code})",
        "log_kick_exc": "Kick: couldn't read channel info ({err})", "log_kick_room": "Kick: chatroom {room}",
        "log_kick_ev_on": "Kick: follow, sub and gift alerts are connected", "log_kick_ev_err": "Kick alerts (follow, sub, gift) couldn't connect: {err}",
        "log_cmd": "Voice command “{text}” → {what}", "why_points": "Memes only show with channel points right now", "pts_done": "Connected. You can close this tab and go back to the app.", "log_pts_on": "Kick channel points connected ({user})", "log_pts_err": "Kick channel points: {err}", "log_pts": "Channel points: {user} → {name}", "log_cmd_miss": "Heard the wake word, but no command in “{text}”. Check the command's words in Voice commands.", "log_cmd_err": "Voice command “{text}” didn't work: {err}", "cmd_do_scene": "scene “{target}”", "cmd_do_mute": "mute “{target}”", "cmd_do_unmute": "unmute “{target}”", "cmd_do_muteToggle": "mute / unmute “{target}”", "cmd_do_recStart": "start recording", "cmd_do_recStop": "stop recording", "obs_e_conn": "Couldn't reach OBS on port {port}. Is OBS open, with the WebSocket server turned on (Tools → WebSocket Server Settings)?", "obs_e_needpass": "OBS asks for a password: copy the Server Password from OBS (Tools → WebSocket Server Settings → Show Connect Info).", "obs_e_pass": "OBS didn't accept the password. Copy it again from Show Connect Info in OBS.", "obs_e_req": "OBS said: {err}", "obs_e_target": "Choose what this command should change.",
        "log_kick_joined": "Kick: joined the chat", "log_kick_error": "Kick returned an error: {data}",
        "log_kick_conn_err": "Kick connection error: {err}", "log_kick_fired": "Kick: {user} → {cmd}",
        "why_nomeme": "no meme uses this command", "why_perm": "this user isn't allowed to trigger memes",
        "why_user_cd": "per-viewer cooldown hasn't passed", "why_meme_cd": "this meme's cooldown hasn't passed",
        "why_disabled": "this meme is paused", "why_blocked": "this viewer is blocked",
        "no_screen": "The OBS screen isn't connected, so the meme couldn't be shown.",
        "log_voice": "Voice: “{text}” → {name}", "log_screen_on": "OBS screen connected",
        "log_screen_off": "OBS screen disconnected", "screen_warn": "OBS screen: {msg}",
        "e_nodata": "No data received", "e_nofile": "Choose a file or paste a link",
        "e_nochannel": "Enter the channel name",
        "chat_off": "Not connected", "chat_conn": "Connecting…", "chat_on": "Connected · {name}",
        "chat_retry": "Connection lost, reconnecting…", "chat_fail": "Can't connect — see the log.",
        "log_chat_joined": "{p}: joined the chat of {name}", "log_chat_conn_err": "{p} connection error: {err}",
        "log_chat_fired": "{p}: {user} → {cmd}",
        "tw_404": "Twitch channel not found. Check the name.",
        "yt_search": "Looking for the live stream…", "yt_notlive": "{name} isn't live right now. Checking again every minute…",
        "yt_nochat": "This stream has no live chat (it may be off or not live yet). Checking again every minute…",
        "yt_bad": "Paste your channel (youtube.com/@name) or the stream link.",
        "log_hotkey": "Shortcut {key} → {name}", "hotkey_taken": "Shortcut {key} is already used by another program. Pick another one.",
        "log_update": "New version available: {v}",
        "upd_dl": "Downloading the update… {pct}%", "upd_verify": "Checking the download…",
        "upd_restart": "Installing — the app restarts in a moment…",
        'upd_e_write': "Can't write to the app folder. Move the KickMemeScreen folder out of Program Files, or download the update by hand.",
        'upd_e_hash': "The download is damaged (the checksum doesn't match). Nothing was changed. Try again.",
        "upd_e": "Update failed: {err}. Nothing was changed.", "log_upd_start": "Updating to {v}…",
        'pack_bad': "This isn't a KickMemeScreen meme pack.",
        "pack_empty": "There are no memes to export.", "log_pack_in": "Meme pack: {n} added, {skip} already there",
        "log_pack_out": "Meme pack saved: {path}",
        "log_alert": "Alert ({p}): {text}", "alert_follow": "{user} just followed!", "alert_sub": "{user} subscribed!", "alert_gift": "{user} gifted {count} subs!", "alert_raid": "{user} is raiding with {viewers} viewers!", "sc_fail": "Couldn't make the shortcut: {err}", "log_shortcut": "Desktop shortcut: {path}",
    },
    "tr": {
        "off": "Kapalı", "loading": "Ses modeli yükleniyor…", "listening": "Dinliyor · {engine}",
        "dl": "{lang} ses modeli indiriliyor (~{mb} MB, bir kez)… %{pct}",
        "whisper_prep": "Whisper “{size}” hazırlanıyor (bir kez indirilir, birkaç dakika sürebilir)…",
        "gpu_fallback": "Ekran kartıyla başlatılamadı ({err}); işlemciyle devam ediliyor.",
        "no_vosk": "Vosk'un bu dil için modeli yok. Motoru Whisper yap.",
        "err": "Hata: {err}", "teach_nolisten": "Önce dinlemeyi başlat (Canlı sayfası, Vosk motoru), sonra tekrar dene.", "speech_err": "Ses tanıma hatası: {err}",
        "kick_off": "Bağlı değil", "kick_search": "Kanal aranıyor…", "kick_conn": "Bağlanıyor…",
        "kick_on": "Bağlı · {slug}", "kick_retry": "Bağlantı koptu, yeniden bağlanıyor…",
        "kick_fail": "Bağlanılamıyor — günlüğe bak.", "kick_404": "Kanal bulunamadı. Adı kontrol et ya da sohbet odası ID gir.",
        "log_kick_channel": "Kick: kanal {slug}", "log_kick_http": "Kick: kanal bilgisi alınamadı (HTTP {code})",
        "log_kick_exc": "Kick: kanal bilgisi alınamadı ({err})", "log_kick_room": "Kick: sohbet odası {room}",
        "log_kick_ev_on": "Kick: takip, abone ve hediye bildirimleri bağlandı", "log_kick_ev_err": "Kick bildirimleri (takip, abone, hediye) bağlanamadı: {err}",
        "log_cmd": "Sesli komut “{text}” → {what}", "why_points": "Şu an memeler sadece kanal puanıyla çıkıyor", "pts_done": "Bağlandı. Bu sekmeyi kapatıp programa dönebilirsin.", "log_pts_on": "Kick kanal puanları bağlandı ({user})", "log_pts_err": "Kick kanal puanları: {err}", "log_pts": "Kanal puanı: {user} → {name}", "log_cmd_miss": "Uyandırma kelimesi duyuldu ama “{text}” içinde komut bulunamadı. Sesli komutlar sayfasında komutun kelimelerine bak.", "log_cmd_err": "Sesli komut “{text}” çalışmadı: {err}", "cmd_do_scene": "“{target}” sahnesi", "cmd_do_mute": "“{target}” sesini kapat", "cmd_do_unmute": "“{target}” sesini aç", "cmd_do_muteToggle": "“{target}” sesini kapat / aç", "cmd_do_recStart": "kaydı başlat", "cmd_do_recStop": "kaydı durdur", "obs_e_conn": "OBS'e {port} portundan ulaşılamadı. OBS açık mı, WebSocket sunucusu açık mı (Araçlar → WebSocket Sunucu Ayarları)?", "obs_e_needpass": "OBS şifre istiyor: şifreyi OBS'ten kopyala (Araçlar → WebSocket Sunucu Ayarları → Bağlantı Bilgilerini Göster).", "obs_e_pass": "OBS şifreyi kabul etmedi. OBS'te Bağlantı Bilgilerini Göster'den tekrar kopyala.", "obs_e_req": "OBS şunu dedi: {err}", "obs_e_target": "Bu komutun neyi değiştireceğini seç.",
        "log_kick_joined": "Kick: sohbete katılındı", "log_kick_error": "Kick hata verdi: {data}",
        "log_kick_conn_err": "Kick bağlantı hatası: {err}", "log_kick_fired": "Kick: {user} → {cmd}",
        "why_nomeme": "bu komuta bağlı meme yok", "why_perm": "bu kullanıcının yetkisi yok",
        "why_user_cd": "kişi başı bekleme süresi dolmadı", "why_meme_cd": "memenin bekleme süresi dolmadı",
        "why_disabled": "bu meme duraklatılmış", "why_blocked": "bu izleyici engellenmiş",
        "no_screen": "OBS ekranı bağlı değil, meme gösterilemedi.",
        "log_voice": "Ses: “{text}” → {name}", "log_screen_on": "OBS ekranı bağlandı",
        "log_screen_off": "OBS ekranı ayrıldı", "screen_warn": "OBS ekranı: {msg}",
        "e_nodata": "Veri gelmedi", "e_nofile": "Bir dosya seç veya link yapıştır",
        "e_nochannel": "Kanal adını yaz",
        "chat_off": "Bağlı değil", "chat_conn": "Bağlanıyor…", "chat_on": "Bağlı · {name}",
        "chat_retry": "Bağlantı koptu, yeniden bağlanıyor…", "chat_fail": "Bağlanılamıyor — günlüğe bak.",
        "log_chat_joined": "{p}: {name} sohbetine katılındı", "log_chat_conn_err": "{p} bağlantı hatası: {err}",
        "log_chat_fired": "{p}: {user} → {cmd}",
        "tw_404": "Twitch kanalı bulunamadı. Adı kontrol et.",
        "yt_search": "Canlı yayın aranıyor…", "yt_notlive": "{name} şu an yayında değil. Her dakika tekrar bakılıyor…",
        "yt_nochat": "Bu yayının canlı sohbeti yok (kapalı ya da henüz başlamamış olabilir). Her dakika tekrar bakılıyor…",
        "yt_bad": "Kanalını (youtube.com/@ad) ya da yayın linkini yapıştır.",
        "log_hotkey": "Kısayol {key} → {name}", "hotkey_taken": "{key} kısayolunu başka bir program kullanıyor. Başka bir tuş seç.",
        "log_update": "Yeni sürüm var: {v}",
        "upd_dl": "Güncelleme indiriliyor… %{pct}", "upd_verify": "İndirilen dosya kontrol ediliyor…",
        "upd_restart": "Kuruluyor — program birazdan yeniden açılacak…",
        "upd_e_write": "Program klasörüne yazılamıyor. KickMemeScreen klasörünü Program Files dışına taşı ya da güncellemeyi elle indir.",
        "upd_e_hash": "İndirilen dosya bozuk (doğrulama tutmadı). Hiçbir şey değişmedi. Tekrar dene.",
        "upd_e": "Güncelleme başarısız: {err}. Hiçbir şey değişmedi.", "log_upd_start": "{v} sürümüne güncelleniyor…",
        "pack_bad": "Bu bir KickMemeScreen meme paketi değil.", "pack_empty": "Dışa aktarılacak meme yok.",
        "log_pack_in": "Meme paketi: {n} eklendi, {skip} zaten vardı", "log_pack_out": "Meme paketi kaydedildi: {path}",
        "log_alert": "Bildirim ({p}): {text}", "alert_follow": "{user} takip etti!", "alert_sub": "{user} abone oldu!", "alert_gift": "{user} {count} abonelik hediye etti!", "alert_raid": "{user} {viewers} kişiyle baskın yaptı!", "sc_fail": "Kısayol oluşturulamadı: {err}", "log_shortcut": "Masaüstü kısayolu: {path}",
    },
    "es": {
        "off": "Apagado", "loading": "Cargando el modelo de voz…", "listening": "Escuchando · {engine}",
        "dl": "Descargando el modelo de voz de {lang} (~{mb} MB, solo una vez)… {pct}%",
        "whisper_prep": "Preparando Whisper “{size}” (se descarga una vez, puede tardar unos minutos)…",
        "gpu_fallback": "No se pudo iniciar en la tarjeta gráfica ({err}); se usa el procesador.",
        "no_vosk": "Vosk no tiene modelo para este idioma. Cambia el motor a Whisper.", "err": "Error: {err}",
        "teach_nolisten": "Primero empieza a escuchar (página En vivo, motor Vosk) y vuelve a intentarlo.", "speech_err": "Error de reconocimiento de voz: {err}", "kick_off": "No conectado", "kick_search": "Buscando el canal…",
        "kick_conn": "Conectando…", "kick_on": "Conectado · {slug}", "kick_retry": "Se perdió la conexión, reconectando…",
        "kick_fail": "No se puede conectar — mira el registro.",
        "kick_404": "Canal no encontrado. Revisa el nombre o escribe el ID de la sala de chat.",
        "log_kick_channel": "Kick: canal {slug}", "log_kick_http": "Kick: no se pudo leer el canal (HTTP {code})",
        "log_kick_exc": "Kick: no se pudo leer el canal ({err})", "log_kick_room": "Kick: sala de chat {room}",
        "log_kick_ev_on": "Kick: alertas de follow, sub y regalo conectadas", "log_kick_ev_err": "Las alertas de Kick (follow, sub, regalo) no se conectaron: {err}",
        "log_cmd": "Comando de voz “{text}” → {what}", "why_points": "Ahora los memes solo salen con puntos del canal", "pts_done": "Conectado. Puedes cerrar esta pestaña y volver a la app.", "log_pts_on": "Puntos del canal de Kick conectados ({user})", "log_pts_err": "Puntos del canal de Kick: {err}", "log_pts": "Puntos del canal: {user} → {name}", "log_cmd_miss": "Se oyó la palabra de activación, pero no hay comando en “{text}”. Revisa las palabras del comando en Comandos de voz.", "log_cmd_err": "El comando de voz “{text}” no funcionó: {err}", "cmd_do_scene": "escena “{target}”", "cmd_do_mute": "silenciar “{target}”", "cmd_do_unmute": "activar “{target}”", "cmd_do_muteToggle": "silenciar / activar “{target}”", "cmd_do_recStart": "empezar a grabar", "cmd_do_recStop": "parar la grabación", "obs_e_conn": "No se pudo conectar con OBS en el puerto {port}. ¿Está OBS abierto, con el servidor WebSocket activado (Herramientas → Ajustes del servidor WebSocket)?", "obs_e_needpass": "OBS pide una contraseña: cópiala de OBS (Herramientas → Ajustes del servidor WebSocket → Mostrar información de conexión).", "obs_e_pass": "OBS no aceptó la contraseña. Vuelve a copiarla desde Mostrar información de conexión.", "obs_e_req": "OBS dijo: {err}", "obs_e_target": "Elige qué debe cambiar este comando.",
        "log_kick_joined": "Kick: conectado al chat", "log_kick_error": "Kick devolvió un error: {data}",
        "log_kick_conn_err": "Error de conexión con Kick: {err}", "log_kick_fired": "Kick: {user} → {cmd}",
        "why_nomeme": "ningún meme usa este comando", "why_perm": "este usuario no puede activar memes",
        "why_user_cd": "la espera por espectador no ha terminado", "why_meme_cd": "la espera de este meme no ha terminado",
        "why_disabled": "este meme está en pausa", "why_blocked": "este espectador está bloqueado",
        "no_screen": "La pantalla de OBS no está conectada, así que el meme no se pudo mostrar.",
        "log_voice": "Voz: “{text}” → {name}", "log_screen_on": "Pantalla de OBS conectada",
        "log_screen_off": "Pantalla de OBS desconectada", "screen_warn": "Pantalla de OBS: {msg}",
        "e_nodata": "No llegaron datos", "e_nofile": "Elige un archivo o pega un enlace",
        "e_nochannel": "Escribe el nombre del canal", "chat_off": "No conectado", "chat_conn": "Conectando…",
        "chat_on": "Conectado · {name}", "chat_retry": "Se perdió la conexión, reconectando…",
        "chat_fail": "No se puede conectar — mira el registro.", "log_chat_joined": "{p}: conectado al chat de {name}",
        "log_chat_conn_err": "Error de conexión con {p}: {err}", "log_chat_fired": "{p}: {user} → {cmd}",
        "tw_404": "Canal de Twitch no encontrado. Revisa el nombre.", "yt_search": "Buscando la transmisión en vivo…",
        "yt_notlive": "{name} no está en vivo ahora. Se vuelve a comprobar cada minuto…",
        "yt_nochat": "Esta transmisión no tiene chat en vivo (puede estar desactivado o aún no empezó). Se vuelve a comprobar cada minuto…",
        "yt_bad": "Pega tu canal (youtube.com/@nombre) o el enlace de la transmisión.", "log_hotkey": "Atajo {key} → {name}",
        "hotkey_taken": "Otro programa ya usa el atajo {key}. Elige otro.", "log_update": "Hay una nueva versión: {v}",
        "upd_dl": "Descargando la actualización… {pct}%", "upd_verify": "Comprobando la descarga…",
        "upd_restart": "Instalando — la app se reinicia en un momento…",
        "upd_e_write": "No se puede escribir en la carpeta de la app. Saca la carpeta de KickMemeScreen de Archivos de programa o descarga la actualización a mano.",
        "upd_e_hash": "La descarga está dañada (la suma de comprobación no coincide). No se cambió nada. Inténtalo de nuevo.",
        "upd_e": "La actualización falló: {err}. No se cambió nada.", "log_upd_start": "Actualizando a {v}…",
        "pack_bad": "Esto no es un paquete de memes de KickMemeScreen.", "pack_empty": "No hay memes para exportar.",
        "log_pack_in": "Paquete de memes: {n} añadidos, {skip} ya estaban",
        "log_pack_out": "Paquete de memes guardado: {path}",
        "log_alert": "Alerta ({p}): {text}", "alert_follow": "¡{user} te sigue!", "alert_sub": "¡{user} se suscribió!", "alert_gift": "¡{user} regaló {count} suscripciones!", "alert_raid": "¡{user} llega con una raid de {viewers} espectadores!", "sc_fail": "No se pudo crear el acceso directo: {err}", "log_shortcut": "Acceso directo en el escritorio: {path}",
    },
    "pt": {
        "off": "Desligado", "loading": "Carregando o modelo de voz…", "listening": "Ouvindo · {engine}",
        "dl": "Baixando o modelo de voz de {lang} (~{mb} MB, só uma vez)… {pct}%",
        "whisper_prep": "Preparando o Whisper “{size}” (baixado uma vez, pode levar alguns minutos)…",
        "gpu_fallback": "Não foi possível iniciar na placa de vídeo ({err}); usando o processador.",
        "no_vosk": "O Vosk não tem modelo para este idioma. Mude o motor para Whisper.", "err": "Erro: {err}",
        "teach_nolisten": "Comece a ouvir primeiro (página Ao vivo, motor Vosk) e tente de novo.", "speech_err": "Erro no reconhecimento de voz: {err}", "kick_off": "Não conectado",
        "kick_search": "Procurando o canal…", "kick_conn": "Conectando…", "kick_on": "Conectado · {slug}",
        "kick_retry": "Conexão perdida, reconectando…", "kick_fail": "Não foi possível conectar — veja o registro.",
        "kick_404": "Canal não encontrado. Confira o nome ou digite o ID da sala de chat.",
        "log_kick_channel": "Kick: canal {slug}", "log_kick_http": "Kick: não foi possível ler o canal (HTTP {code})",
        "log_kick_exc": "Kick: não foi possível ler o canal ({err})", "log_kick_room": "Kick: sala de chat {room}",
        "log_kick_ev_on": "Kick: alertas de follow, sub e presente conectados", "log_kick_ev_err": "Os alertas do Kick (follow, sub, presente) não conectaram: {err}",
        "log_cmd": "Comando de voz “{text}” → {what}", "why_points": "Agora os memes só aparecem com pontos do canal", "pts_done": "Conectado. Você pode fechar esta aba e voltar ao app.", "log_pts_on": "Pontos do canal da Kick conectados ({user})", "log_pts_err": "Pontos do canal da Kick: {err}", "log_pts": "Pontos do canal: {user} → {name}", "log_cmd_miss": "A palavra de ativação foi ouvida, mas não há comando em “{text}”. Confira as palavras do comando em Comandos de voz.", "log_cmd_err": "O comando de voz “{text}” não funcionou: {err}", "cmd_do_scene": "cena “{target}”", "cmd_do_mute": "silenciar “{target}”", "cmd_do_unmute": "ativar “{target}”", "cmd_do_muteToggle": "silenciar / ativar “{target}”", "cmd_do_recStart": "começar a gravar", "cmd_do_recStop": "parar a gravação", "obs_e_conn": "Não deu para conectar ao OBS na porta {port}. O OBS está aberto, com o servidor WebSocket ativado (Ferramentas → Configurações do servidor WebSocket)?", "obs_e_needpass": "O OBS pede uma senha: copie-a do OBS (Ferramentas → Configurações do servidor WebSocket → Mostrar informações de conexão).", "obs_e_pass": "O OBS não aceitou a senha. Copie de novo em Mostrar informações de conexão.", "obs_e_req": "O OBS disse: {err}", "obs_e_target": "Escolha o que este comando deve mudar.",
        "log_kick_joined": "Kick: entrou no chat", "log_kick_error": "O Kick retornou um erro: {data}",
        "log_kick_conn_err": "Erro de conexão com o Kick: {err}", "log_kick_fired": "Kick: {user} → {cmd}",
        "why_nomeme": "nenhum meme usa este comando", "why_perm": "este usuário não pode acionar memes",
        "why_user_cd": "a espera por espectador ainda não acabou", "why_meme_cd": "a espera deste meme ainda não acabou",
        "why_disabled": "este meme está pausado", "why_blocked": "este espectador está bloqueado",
        "no_screen": "A tela do OBS não está conectada, então o meme não pôde aparecer.",
        "log_voice": "Voz: “{text}” → {name}", "log_screen_on": "Tela do OBS conectada",
        "log_screen_off": "Tela do OBS desconectada", "screen_warn": "Tela do OBS: {msg}", "e_nodata": "Nenhum dado recebido",
        "e_nofile": "Escolha um arquivo ou cole um link", "e_nochannel": "Digite o nome do canal", "chat_off": "Não conectado",
        "chat_conn": "Conectando…", "chat_on": "Conectado · {name}", "chat_retry": "Conexão perdida, reconectando…",
        "chat_fail": "Não foi possível conectar — veja o registro.", "log_chat_joined": "{p}: entrou no chat de {name}",
        "log_chat_conn_err": "Erro de conexão com {p}: {err}", "log_chat_fired": "{p}: {user} → {cmd}",
        "tw_404": "Canal da Twitch não encontrado. Confira o nome.", "yt_search": "Procurando a live…",
        "yt_notlive": "{name} não está ao vivo agora. Verificando de novo a cada minuto…",
        "yt_nochat": "Esta live não tem chat ao vivo (pode estar desativado ou ainda não começou). Verificando de novo a cada minuto…",
        "yt_bad": "Cole seu canal (youtube.com/@nome) ou o link da live.", "log_hotkey": "Atalho {key} → {name}",
        "hotkey_taken": "Outro programa já usa o atalho {key}. Escolha outro.", "log_update": "Nova versão disponível: {v}",
        "upd_dl": "Baixando a atualização… {pct}%", "upd_verify": "Verificando o download…",
        "upd_restart": "Instalando — o app reinicia em instantes…",
        "upd_e_write": "Não é possível gravar na pasta do app. Tire a pasta do KickMemeScreen de Arquivos de Programas ou baixe a atualização manualmente.",
        "upd_e_hash": "O download está corrompido (a soma de verificação não confere). Nada foi alterado. Tente de novo.",
        "upd_e": "A atualização falhou: {err}. Nada foi alterado.", "log_upd_start": "Atualizando para {v}…",
        "pack_bad": "Isto não é um pacote de memes do KickMemeScreen.", "pack_empty": "Não há memes para exportar.",
        "log_pack_in": "Pacote de memes: {n} adicionados, {skip} já existiam", "log_pack_out": "Pacote de memes salvo: {path}",
        "log_alert": "Alerta ({p}): {text}", "alert_follow": "{user} começou a seguir!", "alert_sub": "{user} se inscreveu!", "alert_gift": "{user} deu {count} inscrições de presente!", "alert_raid": "{user} chegou com uma raid de {viewers} pessoas!", "sc_fail": "Não foi possível criar o atalho: {err}", "log_shortcut": "Atalho na área de trabalho: {path}",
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
        keys = ("id", "title", "phrases", "commands", "type", "duration", "volume", "start", "end", "name", "ver", "enabled",
                "hotkey", "animation", "exitAnimation", "position", "posX", "posY", "soundVolume", "soundName", "fill", "points")
        return {k: m.get(k) for k in keys} | {"src": src, "enabled": m.get("enabled", True),
                                              "soundSrc": f"/memes/{m['sound']}" if m.get("sound") else ""}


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


NO_SPACE_SCRIPT = re.compile(r"[\u0e00-\u0e7f\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]")   # Thai, Japanese, Chinese


def sound_fold(x):
    """Letters speech models swap for foreign names: "jarvis" comes out as "carvis" or "cervis"."""
    return x.translate(SOUND_FOLD)


SOUND_FOLD = str.maketrans({"j": "c", "w": "v", "q": "k", "x": "k", "y": "i", "e": "a", "o": "u"})


def wake_spots(words, wake):
    """Where the wake word is in the heard words: (start, end) pairs. Close is enough for longer
    words (speech models misspell names), and it may come out as two words ("jar vis")."""
    want = sound_fold(wake.replace(" ", ""))
    n = len(want)
    edits = 0 if n <= 4 else 1 if n <= 6 else 2
    for i in range(len(words)):
        for size in range(1, len(wake.split()) + 2):
            if i + size > len(words):
                break
            cand = sound_fold("".join(words[i:i + size]))
            if cand == want or (edits and cand[0] == want[0] and lev(cand, want) <= edits):
                yield i, i + size
                break


def cmd_words(phrase, wake):
    """A command's words without the wake word, if it was typed in too ("Jarvis oyun modu")."""
    words = norm(phrase).split()
    spot = next(iter(wake_spots(words, wake)), None)
    if spot and spot[0] == 0 and spot[1] < len(words):
        words = words[spot[1]:]
    return " ".join(words)


def cmd_match(rest, phrase):
    """A command after the wake word: its words in order, each with any Turkish-style ending
    ("mola ver" in "mola verelim") or, for longer words, a letter misheard. The wake word
    already says a command is coming, so this can be looser than a meme phrase."""
    if not phrase:
        return False
    if matches(rest, phrase, 0.7):
        return True
    heard, j = rest.split(), 0
    for w in phrase.split():
        while j < len(heard) and not (heard[j].startswith(w) and len(heard[j]) - len(w) <= 6
                                      or len(w) > 4 and heard[j][0] == w[0] and lev(heard[j][:len(w)], w) <= 1):
            j += 1
        if j == len(heard):
            return False
        j += 1
    return True


def max_edits(phrase, threshold):
    """How many letters may differ. Short words must be heard exactly: with one letter off,
    "adam" would also fire on "adım", "atam" or "dam"."""
    n = len(phrase.replace(" ", ""))
    cap = 0 if n <= 4 else 1 if n <= 8 else 2 if n <= 14 else 3
    if threshold < 0.7 and n > 3:      # "Loose" allows one more
        cap += 1
    return min(cap, int(n * (1 - threshold) + 1e-9))


def matches(text, phrase, threshold):
    """The phrase is said as whole words ("adam" is not in "adamakıllı" or "bir ada mı"),
    or, below "Exact", with a letter or two misheard in longer words."""
    if not phrase:
        return False
    if f" {phrase} " in f" {text} ":
        return True
    if NO_SPACE_SCRIPT.search(phrase):     # languages written without spaces
        return phrase.replace(" ", "") in text.replace(" ", "")
    if threshold >= 1:
        return False
    edits = max_edits(phrase, threshold)
    # word endings: "oyun" also in "oyuna", "kardeşim" in "kardeşimiz" (but "adam" not in "adamakıllı")
    suffix = 0 if threshold >= 0.8 or len(phrase) < 4 else 2 if len(phrase) == 4 else 3
    if not edits and not suffix:
        return False
    words, pw = text.split(), len(phrase.split())
    for size in range(max(1, pw - 1), pw + 2):
        for i in range(0, len(words) - size + 1):
            cand = " ".join(words[i:i + size])
            if cand[0] != phrase[0]:
                continue
            if edits and lev(cand, phrase) <= edits:
                return True
            if suffix and cand.startswith(phrase) and len(cand) - len(phrase) <= suffix:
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


def gram_norm(s):
    """Lower-case words as the speech model spells them (accents kept: "dayı", not "dayi")."""
    s = s.replace("İ", "i").replace("I", "ı").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]|_", " ", s)).strip()


def grammar_find(phrases, words):
    """Trigger phrases said as whole words, in order, in the phrase-only recogniser's words."""
    hits = []
    for p in phrases:
        pw = p.split()
        if any(words[i:i + len(pw)] == pw for i in range(len(words) - len(pw) + 1)):
            hits.append(p)
    return hits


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
        self.app.vocab_model = (lang, model)

        def loop():
            rec = KaldiRecognizer(model, SAMPLE_RATE)
            rec.SetWords(True)
            utt = [0]
            # Vosk's "only these words" mode hears short or rare trigger words the normal mode misses
            # ("krom", "kelle"), but on other speech it makes them up. So when it hears one, that bit of
            # audio is decoded once more with the trigger words AND the words the normal mode heard there:
            # the trigger only counts if it still wins ("kelle" beats "ile", but "kelime" beats "kelle").
            g = {"rec": None, "sig": None, "at": 0.0, "t0": 0.0, "utt": 0, "pending": []}
            clock = {"now": 0.0, "audio": [], "words": [], "part": ""}

            def known(p):
                return all(model.vosk_model_find_word(w) >= 0 for w in p.split())

            def regrammar():
                g["at"] = time.time()
                want = tuple(sorted({p for p in self.app.grammar_phrases() if p and known(p)}))
                if want == g["sig"]:
                    return
                g["sig"], g["rec"], g["t0"] = want, None, clock["now"]
                if want:
                    r = KaldiRecognizer(model, SAMPLE_RATE, json.dumps(list(want) + ["[unk]"], ensure_ascii=False))
                    r.SetWords(True)
                    g["rec"] = r

            def verify(p):
                a, b = p["start"] - 0.5, p["end"] + 0.5
                cand = {w["word"] for w in clock["words"] if w["end"] > a and w["start"] < b}
                if not cand and clock["part"]:
                    cand = set(clock["part"].split())
                pcm = b"".join(d for t, d in clock["audio"] if t + 0.25 > a and t < b)
                r = KaldiRecognizer(model, SAMPLE_RATE, json.dumps(sorted(set(p["sig"]) | cand) + ["[unk]"], ensure_ascii=False))
                r.SetWords(True)
                r.AcceptWaveform(pcm)
                res = json.loads(r.FinalResult()).get("result") or []
                words = [w["word"] for w in res if w.get("conf", 1) >= (0.65 if cand else 0.8)]
                return grammar_find(p["hits"], words)

            def chunk(data, _lvl):
                clock["audio"] = [x for x in clock["audio"] if clock["now"] - x[0] < 12] + [(clock["now"], data)]
                clock["now"] += len(data) / 2 / SAMPLE_RATE
                if rec.AcceptWaveform(data):
                    r = json.loads(rec.Result())
                    text = r.get("text", "")
                    clock["words"] = [w for w in clock["words"] if clock["now"] - w["end"] < 15] + (r.get("result") or [])
                    clock["part"] = ""
                    if text:
                        # words Vosk itself is unsure of are shown, but don't fire memes
                        sure = " ".join(w["word"] for w in r.get("result") or [] if w.get("conf", 1) >= VOSK_MIN_CONF) \
                            if r.get("result") else text
                        self.app.call(self.app.on_text, text, f"v{utt[0]}", True, sure)
                    utt[0] += 1
                else:
                    part = json.loads(rec.PartialResult()).get("partial", "")
                    clock["part"] = part
                    if part:
                        self.app.call(self.app.on_text, part, f"v{utt[0]}", False)
                if time.time() - g["at"] > 2:
                    regrammar()
                gr = g["rec"]
                if gr and gr.AcceptWaveform(data):
                    res = json.loads(gr.Result()).get("result") or []
                    hits = grammar_find(g["sig"], [w["word"] for w in res])
                    if hits:
                        g["pending"].append({"hits": hits, "sig": g["sig"], "start": g["t0"] + res[0]["start"],
                                             "end": g["t0"] + res[-1]["end"], "key": f"g{g['utt']}"})
                    g["utt"] += 1
                for p in list(g["pending"]):
                    # wait until the normal recogniser has finished these words (or 2 s, if it keeps going)
                    done = any(w["end"] >= p["end"] - 0.3 for w in clock["words"]) or not clock["part"]
                    if (done and clock["now"] > p["end"] + 0.3) or clock["now"] > p["end"] + 2:
                        g["pending"].remove(p)
                        hits = verify(p)
                        if hits:
                            self.app.call(self.app.on_grammar, hits, p["key"])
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
            return " ".join(x.text for x in segments if x.no_speech_prob < 0.6 and x.avg_logprob > -1.0).strip()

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


# ---------------------------------------------------------------- chat (Kick, Twitch, YouTube)
KICK_KEYS = [("34bf7a0ff419a2a775b9", "us2"), ("32cbd69e4b950bf97679", "us2")]
BROWSER_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                                 "Chrome/131.0 Safari/537.36", "Accept": "application/json"}


class ChatClient:
    """A read-only chat connection. Every message goes to App.on_chat(), which applies the shared rules."""
    platform = label = ""

    def __init__(self, app):
        self.app = app
        self.task = None

    @property
    def channel(self):
        return str(self.app.store.settings.get(self.platform + "Channel") or "").strip()

    def status(self, state, key, **kw):
        self.app.chat_state[self.platform] = (state, key, kw)
        self.app.emit({"type": "chat", "platform": self.platform, "state": state, "text": self.app.t(key, **kw)})

    def connect(self):
        self.disconnect()
        self.task = asyncio.ensure_future(self._guard())

    def disconnect(self):
        if self.task:
            self.task.cancel()
            self.task = None
        if getattr(self, "side", None):
            self.side.cancel()
            self.side = None
        self.status("", "chat_off")

    async def _guard(self):
        try:
            await self._run()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            self.app.log("log_chat_conn_err", {"p": self.label, "err": repr(e)})
            self.status("err", "chat_fail")

    def safe(self, fn, *a):
        """Reads an alert event; one odd event must never drop the chat connection."""
        try:
            fn(*a)
        except Exception as e:
            if self.app.args.chat_debug:
                print(f"[{self.platform}] event error: {e!r}")

    def event(self, kind, user, **vals):
        if self.app.args.chat_debug:
            print(f"[{self.platform}] alert {kind} {user} {vals}")
        self.app.alert(kind, self.platform, user, **vals)

    def message(self, user, content, roles):
        if self.app.args.chat_debug:
            print(f"[{self.platform}] {user} {sorted(roles)}: {content[:120]}")
        self.app.on_chat(self.platform, user, content, roles)

    async def _run(self):
        raise NotImplementedError


class Kick(ChatClient):
    """Kick's chat is served over Pusher; no login needed."""
    platform, label = "kick", "Kick"

    async def _run(self):
        s, log = self.app.store.settings, self.app.log
        slug = self.channel
        log("log_kick_channel", {"slug": slug})
        self.status("wait", "kick_search")
        async with ClientSession(timeout=ClientTimeout(total=15), trust_env=True) as http:
            manual = str(s["kickChatroom"]).isdigit()
            room = s["kickChatroom"] if manual else None
            chan = None             # the channel's own id: hosts come on its channel
            uid = None              # the streamer's user id: follows, subs and gifts come through Kick's official API
            for v in ("v2", "v1"):
                try:
                    async with http.get(f"https://kick.com/api/{v}/channels/{slug}", headers=BROWSER_HEADERS) as r:
                        if r.status == 200:
                            j = await r.json(content_type=None)
                            chan = j.get("id")
                            uid = uid or j.get("user_id")
                            room = room or (j.get("chatroom") or {}).get("id")
                        elif not manual:
                            log("log_kick_http", {"code": r.status})
                except Exception as e:
                    if not manual:
                        log("log_kick_exc", {"err": str(e)})
                if room and (chan or manual):
                    break
        if not room:
            self.status("err", "kick_404")
            return
        log("log_kick_room", {"room": room})
        if uid and not getattr(self, "side", None):
            self.side = asyncio.ensure_future(self._official(uid))
        keys = list(KICK_KEYS)
        if re.fullmatch(r"[a-z0-9]+", s.get("kickCustomKey") or "", re.I):
            keys.insert(0, (s["kickCustomKey"], "us2"))
        idx = fails = 0
        gifted = {}         # gift receivers: Kick may also announce them as new subs, which would show twice
        while True:
            key, cluster = keys[idx % len(keys)]
            self.status("wait", "chat_conn")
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
                            if chan:
                                await ws.send_json({"event": "pusher:subscribe", "data": {"auth": "", "channel": f"channel.{chan}"}})
                        elif name == "pusher_internal:subscription_succeeded" and ev.get("channel", "").startswith("chatrooms."):
                            fails = 0
                            self.status("on", "chat_on", name=slug)
                            log("log_chat_joined", {"p": self.label, "name": slug})
                        elif name == "pusher:ping":
                            await ws.send_json({"event": "pusher:pong", "data": {}})
                        elif name == "pusher:error":
                            log("log_kick_error", {"data": data})
                            if isinstance(data, dict) and 4000 <= (data.get("code") or 0) < 4100:
                                rejected = True     # app key retired: try the next one
                        elif name == "App\\Events\\ChatMessageEvent" and isinstance(data, dict):
                            sender = data.get("sender") or {}
                            types = {(b.get("type") or "").lower() for b in (sender.get("identity") or {}).get("badges") or []}
                            roles = set()
                            if types & {"broadcaster", "moderator", "staff"}:
                                roles.add("mod")
                            if types & {"subscriber", "founder", "vip", "og"}:
                                roles.add("sub")
                            self.message(sender.get("username") or sender.get("slug") or "?", data.get("content") or "", roles)
                        elif isinstance(data, dict) and name:
                            self.safe(self._kick_event, name.rsplit("\\", 1)[-1], data, gifted)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log("log_chat_conn_err", {"p": self.label, "err": str(e)})
            idx += rejected
            fails += 1
            too_many = fails >= len(keys) * 2
            self.status("err" if too_many else "wait", "chat_fail" if too_many else "chat_retry")
            await asyncio.sleep(30 if too_many else 3)

    def wants_events(self):
        alerts = self.app.store.settings.get("alerts") or {}
        return any((alerts.get(k) or {}).get("on") for k in ("follow", "sub", "gift")) or self.app.points.active()

    async def _official(self, uid):
        """Follows, subs and gifted subs. Kick doesn't send them on the chat connection any more; its official
        API sends them to our events server (server/events-worker), which passes them on right away.
        Only connected while one of those alerts is on; no Kick login is needed."""
        delay, gifted, said = 5, {}, None
        while True:
            if not self.wants_events():
                await asyncio.sleep(5)
                continue
            try:
                async with ClientSession(trust_env=True) as h, h.ws_connect(
                        f"{EVENTS_URL}/watch?b={uid}", timeout=15, autoping=True) as ws:
                    pinger = asyncio.ensure_future(self._ping(ws))
                    try:
                        async for msg in ws:
                            if msg.type != WSMsgType.TEXT:
                                break
                            if msg.data == "pong":
                                continue
                            ev = json.loads(msg.data)
                            if ev.get("type") == "ready":
                                delay = 5
                                if said != "on":
                                    said = "on"
                                    self.app.log("log_kick_ev_on", {})
                            elif ev.get("type") == "error":
                                if said != ev.get("error"):
                                    said = ev.get("error")
                                    self.app.log("log_kick_ev_err", {"err": said})
                            elif isinstance(ev.get("data"), dict):
                                self.safe(self._official_event, ev.get("type"), ev["data"], gifted)
                            if not self.wants_events():
                                break
                    finally:
                        pinger.cancel()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                err = str(e) or type(e).__name__
                if said != err:
                    said = err
                    self.app.log("log_kick_ev_err", {"err": err})
            await asyncio.sleep(delay)
            delay = min(delay * 2, 300)

    @staticmethod
    async def _ping(ws):
        while True:
            await asyncio.sleep(30)
            await ws.send_str("ping")

    def _official_event(self, kind, d, gifted):
        def name(u):
            u = u or {}
            return "" if u.get("is_anonymous") else str(u.get("username") or "")
        now = time.time()
        if kind == "channel.reward.redemption.updated":
            self.app.points.redeemed(d)
        elif kind == "channel.followed":
            if name(d.get("follower")):
                self.event("follow", name(d.get("follower")))
        elif kind in ("channel.subscription.new", "channel.subscription.renewal"):
            user = name(d.get("subscriber"))
            if user and now - gifted.get(user.lower(), 0) > 120:
                self.event("sub", user, months=d.get("duration") or 1)
        elif kind == "channel.subscription.gifts":
            names = [name(g) for g in d.get("giftees") or []]
            for n in names:
                if n:
                    gifted[n.lower()] = now
            if len(gifted) > 2000:
                gifted.clear()
            self.event("gift", name(d.get("gifter")) or "Anonymous", count=len(names) or 1)

    def _kick_event(self, name, d, gifted):
        """Follows, subs, gifted subs and hosts (Kick's raids), as kick.com's own page receives them."""
        now = time.time()
        if name == "FollowersUpdated":
            if d.get("username") and d.get("followed") is not False:
                self.event("follow", d["username"])
        elif name == "SubscriptionEvent":
            user = d.get("username") or ""
            if user and now - gifted.get(user.lower(), 0) > 120:
                self.event("sub", user, months=d.get("months") or 1)
        elif name == "GiftedSubscriptionsEvent":
            names = d.get("gifted_usernames") or []
            for n in names:
                gifted[str(n).lower()] = now
            if len(gifted) > 2000:
                gifted.clear()
            self.event("gift", d.get("gifter_username") or "Anonymous", count=len(names) or 1)
        elif name == "StreamHostEvent":
            if d.get("host_username"):
                self.event("raid", d["host_username"], viewers=d.get("number_viewers") or 0)


def twitch_channel(raw):
    raw = re.sub(r"^(https?://)?(www\.|m\.)?twitch\.tv/", "", raw.strip(), flags=re.I)
    return raw.split("/")[0].split("?")[0].lstrip("#@").lower()


def parse_irc(line):
    """'@tags :prefix COMMAND params :trailing' → (tags, prefix, command, trailing)."""
    tags = {}
    if line.startswith("@"):
        raw, _, line = line[1:].partition(" ")
        for kv in raw.split(";"):
            k, _, v = kv.partition("=")
            tags[k] = v
    prefix = ""
    if line.startswith(":"):
        prefix, _, line = line[1:].partition(" ")
    cmd, _, rest = line.partition(" ")
    trailing = rest[1:] if rest.startswith(":") else rest.partition(" :")[2]
    return tags, prefix, cmd, trailing


class Twitch(ChatClient):
    """Twitch chat over its public IRC websocket, as an anonymous read-only viewer."""
    platform, label = "twitch", "Twitch"

    async def _run(self):
        ch = twitch_channel(self.channel)
        fails = 0
        mystery = {}        # gifter → (subs still to come, time): one alert for "gifted 5 subs", not five
        while True:
            self.status("wait", "chat_conn")
            joined = False
            try:
                async with ClientSession(trust_env=True) as http, http.ws_connect(
                        "wss://irc-ws.chat.twitch.tv:443", timeout=15) as ws:
                    for line in ("CAP REQ :twitch.tv/tags twitch.tv/commands", "PASS SCHMOOPIIE",
                                 f"NICK justinfan{random.randint(10000, 99999)}", f"JOIN #{ch}"):
                        await ws.send_str(line)
                    started = time.time()
                    while True:
                        wait = max(1.0, 12 - (time.time() - started)) if not joined else 400
                        try:
                            msg = await ws.receive(timeout=wait)
                        except asyncio.TimeoutError:
                            if not joined:
                                self.status("err", "tw_404")
                                return
                            break       # Twitch pings every ~5 min; silence means the link died
                        if msg.type != WSMsgType.TEXT:
                            break
                        for line in msg.data.split("\r\n"):
                            if not line:
                                continue
                            if line.startswith("PING"):
                                await ws.send_str("PONG" + line[4:])
                                continue
                            tags, prefix, cmd, text = parse_irc(line)
                            if cmd == "ROOMSTATE" and not joined:
                                joined, fails = True, 0
                                self.status("on", "chat_on", name=ch)
                                self.app.log("log_chat_joined", {"p": self.label, "name": ch})
                            elif cmd == "PRIVMSG":
                                badges = {b.split("/")[0] for b in tags.get("badges", "").split(",") if b}
                                roles = set()
                                if badges & {"broadcaster", "moderator", "staff", "admin", "global_mod"} or tags.get("mod") == "1":
                                    roles.add("mod")
                                if badges & {"subscriber", "founder", "vip"}:
                                    roles.add("sub")
                                user = tags.get("display-name") or prefix.split("!")[0]
                                self.message(user, text, roles)
                            elif cmd == "USERNOTICE":
                                self.safe(self._notice, tags, mystery)
                            elif cmd == "RECONNECT":
                                break
                        else:
                            continue
                        break
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.app.log("log_chat_conn_err", {"p": self.label, "err": str(e)})
            fails += 1
            self.status("wait" if fails < 5 else "err", "chat_retry" if fails < 5 else "chat_fail")
            await asyncio.sleep(3 if fails < 5 else 30)

    def _notice(self, tags, mystery):
        kind, user = tags.get("msg-id"), tags.get("display-name") or tags.get("login") or ""
        now = time.time()
        if kind in ("sub", "resub"):
            self.event("sub", user, months=int(tags.get("msg-param-cumulative-months") or 1))
        elif kind == "submysterygift":
            n = int(tags.get("msg-param-mass-gift-count") or 1)
            mystery[tags.get("login") or user] = (n, now)
            self.event("gift", user or "Anonymous", count=n)
        elif kind == "subgift":
            who = tags.get("login") or user
            left, at = mystery.get(who, (0, 0))
            if left > 0 and now - at < 120:
                mystery[who] = (left - 1, at)       # part of a gift bomb that already had its alert
            else:
                self.event("gift", user or "Anonymous", count=1)
        elif kind == "raid":
            self.event("raid", tags.get("msg-param-displayName") or user, viewers=int(tags.get("msg-param-viewerCount") or 0))


YT_HEADERS = {**BROWSER_HEADERS, "Accept": "text/html,application/xhtml+xml,*/*", "Accept-Language": "en-US,en;q=0.9",
              "Cookie": "CONSENT=YES+cb; SOCS=CAI"}


def youtube_target(raw):
    """Returns ('video', id) or ('channel', path) for whatever the streamer pasted, or (None, None)."""
    raw = raw.strip()
    m = re.search(r"(?:[?&]v=|youtu\.be/|/live/|/embed/)([\w-]{11})", raw)
    if m:
        return "video", m.group(1)
    m = re.search(r"youtube\.com/(@[^/?#\s]+|channel/UC[\w-]{22}|c/[^/?#\s]+|user/[^/?#\s]+)", raw, re.I)
    if m:
        return "channel", m.group(1)
    if re.fullmatch(r"UC[\w-]{22}", raw):
        return "channel", "channel/" + raw
    name = raw.lstrip("@")
    return ("channel", "@" + name) if re.fullmatch(r"[\w.\-]{2,100}", name) else (None, None)


def _dig(obj, *path):
    for k in path:
        try:
            obj = obj[k]
        except (KeyError, IndexError, TypeError):
            return None
    return obj


def _yt_text(x):
    if not isinstance(x, dict):
        return ""
    return x.get("simpleText") or "".join(r.get("text") or "" for r in x.get("runs") or [])


class YouTube(ChatClient):
    """Reads a YouTube live chat the way the chat pop-out does (no API key or login).
    With a channel it waits for the channel to go live and follows each new stream."""
    platform, label = "youtube", "YouTube"

    @staticmethod
    def _live_id(html):
        """The video ID of a live stream on a channel page: the canonical link of /live, or the
        nearest video ID before a LIVE badge when the channel has several streams at once."""
        m = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/watch\?v=([\w-]{11})"', html)
        if m:
            return m.group(1)
        for badge in re.finditer(r'"style":"LIVE"|BADGE_STYLE_TYPE_LIVE_NOW|"overlayBadgeStyle":"LIVE', html):
            ids = re.findall(r'"(?:videoId|contentId)":"([\w-]{11})"', html[max(0, badge.start() - 30000):badge.start()])
            if ids:
                return ids[-1]
        return None

    async def _find_live(self, http, kind, ident):
        if kind == "video":
            return ident
        for tab in ("live", "streams"):
            async with http.get(f"https://www.youtube.com/{ident}/{tab}", headers=YT_HEADERS) as r:
                vid = self._live_id(await r.text())
            if vid:
                return vid
        return None

    @staticmethod
    def _initial_data(html):
        m = re.search(r'(?:window\["ytInitialData"\]|var ytInitialData|ytInitialData)\s*=\s*', html)
        if not m:
            return {}
        try:
            return json.JSONDecoder().raw_decode(html, m.end())[0]
        except ValueError:
            return {}

    async def _open_chat(self, http, vid):
        async with http.get(f"https://www.youtube.com/live_chat?is_popout=1&v={vid}", headers=YT_HEADERS) as r:
            html = await r.text()
        ver = re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', html) or re.search(r'"clientVersion":"([^"]+)"', html)
        key = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html)
        chat = _dig(self._initial_data(html), "contents", "liveChatRenderer") or {}
        # prefer "Live chat" (every message) over the default "Top chat", which hides some
        items = _dig(chat, "header", "liveChatHeaderRenderer", "viewSelector", "sortFilterSubMenuRenderer", "subMenuItems") or []
        cont = _dig(items[-1], "continuation", "reloadContinuationData", "continuation") if items else None
        if not cont:
            for c in chat.get("continuations") or []:
                cont = next((v.get("continuation") for v in c.values() if isinstance(v, dict) and v.get("continuation")), None)
                if cont:
                    break
        return cont, (ver.group(1) if ver else "2.20250101.00.00"), (key.group(1) if key else None)

    async def _run(self):
        kind, ident = youtube_target(self.channel)
        if not kind:
            self.status("err", "yt_bad")
            return
        shown = ident if kind == "channel" else self.channel
        while True:
            self.status("wait", "yt_search")
            try:
                async with ClientSession(timeout=ClientTimeout(total=20), trust_env=True) as http:
                    vid = await self._find_live(http, kind, ident)
                    if not vid:
                        self.status("wait", "yt_notlive", name=shown)
                        await asyncio.sleep(60)
                        continue
                    cont, ver, key = await self._open_chat(http, vid)
                    if not cont:
                        self.status("wait", "yt_nochat")
                        await asyncio.sleep(60)
                        continue
                    url = "https://www.youtube.com/youtubei/v1/live_chat/get_live_chat?prettyPrint=false" + (f"&key={key}" if key else "")
                    ctx = {"client": {"clientName": "WEB", "clientVersion": ver, "hl": "en", "gl": "US"}}
                    first = True
                    while cont:
                        async with http.post(url, json={"context": ctx, "continuation": cont},
                                             headers={**BROWSER_HEADERS, "Origin": "https://www.youtube.com"}) as r:
                            j = await r.json(content_type=None) if r.status == 200 else {}
                        lcc = _dig(j, "continuationContents", "liveChatContinuation")
                        if not lcc:
                            break
                        if first:
                            self.status("on", "chat_on", name=shown)
                            self.app.log("log_chat_joined", {"p": self.label, "name": shown})
                        for a in ([] if first else lcc.get("actions") or []):   # the first batch is old messages
                            item = _dig(a, "addChatItemAction", "item") or {}
                            self.safe(self._yt_event, item)
                            r_ = item.get("liveChatTextMessageRenderer")
                            if not r_:
                                continue
                            text = "".join(x.get("text") or ((_dig(x, "emoji", "shortcuts") or [""])[0])
                                           for x in _dig(r_, "message", "runs") or [])
                            roles = set()
                            for b in r_.get("authorBadges") or []:
                                br = b.get("liveChatAuthorBadgeRenderer") or {}
                                if _dig(br, "icon", "iconType") in ("OWNER", "MODERATOR"):
                                    roles.add("mod")
                                elif br.get("customThumbnail"):
                                    roles.add("sub")     # channel member
                            self.message(_dig(r_, "authorName", "simpleText") or "?", text, roles)
                        first = False
                        nxt = next((v for c in (lcc.get("continuations") or [])[:1] for v in c.values() if isinstance(v, dict)), {})
                        cont = nxt.get("continuation")
                        await asyncio.sleep(min(max((nxt.get("timeoutMs") or 3000) / 1000, 1.0), 6.0))
                # the stream ended or the chat closed: look for the next one
                self.status("wait", "yt_notlive", name=shown)
                await asyncio.sleep(30 if kind == "channel" else 60)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.app.log("log_chat_conn_err", {"p": self.label, "err": str(e)})
                self.status("wait", "chat_retry")
                await asyncio.sleep(15)

    def _yt_event(self, item):
        """New members (YouTube's subscribers) and gifted memberships."""
        m = item.get("liveChatMembershipItemRenderer")
        if m:
            head = _yt_text(m.get("headerPrimaryText"))         # "Member for 3 months" on a milestone
            months = int((re.search(r"\d+", head) or [1])[0]) if head else 1
            self.event("sub", _yt_text(m.get("authorName")), months=months)
            return
        g = item.get("liveChatSponsorshipsGiftPurchaseAnnouncementRenderer")
        if g:
            hd = _dig(g, "header", "liveChatSponsorshipsHeaderRenderer") or {}
            n = re.search(r"\d+", _yt_text(hd.get("primaryText")))
            self.event("gift", _yt_text(hd.get("authorName")) or "?", count=int(n.group(0)) if n else 1)


CHAT_CLASSES = {"kick": Kick, "twitch": Twitch, "youtube": YouTube}


# ---------------------------------------------------------------- global shortcuts (Windows)
HOTKEY_MODS = {"CTRL": 0x2, "ALT": 0x1, "SHIFT": 0x4, "WIN": 0x8}
HOTKEY_KEYS = {**{chr(c): c for c in range(0x41, 0x5B)}, **{str(d): 0x30 + d for d in range(10)},
               **{f"F{n}": 0x6F + n for n in range(1, 25)}, **{f"NUM{d}": 0x60 + d for d in range(10)},
               "NUM*": 0x6A, "NUM+": 0x6B, "NUM-": 0x6D, "NUM.": 0x6E, "NUM/": 0x6F,
               "SPACE": 0x20, "PAGEUP": 0x21, "PAGEDOWN": 0x22, "END": 0x23, "HOME": 0x24, "LEFT": 0x25, "UP": 0x26,
               "RIGHT": 0x27, "DOWN": 0x28, "INSERT": 0x2D, "DELETE": 0x2E, "PAUSE": 0x13, "SCROLLLOCK": 0x91}


def parse_hotkey(text):
    """'Ctrl+Shift+1' → (modifiers, virtual key), or None."""
    parts = [p.strip().upper() for p in str(text or "").split("+") if p.strip()]
    if not parts or parts[-1] not in HOTKEY_KEYS or any(p not in HOTKEY_MODS for p in parts[:-1]):
        return None
    mods = 0
    for p in parts[:-1]:
        mods |= HOTKEY_MODS[p]
    return mods, HOTKEY_KEYS[parts[-1]]


class Hotkeys:
    """System-wide shortcuts through Windows' RegisterHotKey: they work while a game has focus,
    need no admin rights and do not read any other keys."""
    supported = sys.platform == "win32"

    def __init__(self, app):
        self.app = app
        self.thread = None
        self.tid = None

    def apply(self):
        if not self.supported:
            return
        self.stop()
        binds = {}
        for m in self.app.store.memes:
            hk = parse_hotkey(m.get("hotkey")) if m.get("enabled", True) else None
            if hk and hk not in binds:
                binds[hk] = m["id"]
        if binds:
            ready = threading.Event()
            self.thread = threading.Thread(target=self._loop, args=(binds, ready), daemon=True)
            self.thread.start()
            ready.wait(3)

    def stop(self):
        if self.thread and self.tid:
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)    # WM_QUIT
            self.thread.join(2)
        self.thread = self.tid = None

    def _loop(self, binds, ready):
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)     # creates this thread's message queue
        self.tid = ctypes.windll.kernel32.GetCurrentThreadId()
        ids, taken = {}, []
        for i, ((mods, vk), mid) in enumerate(binds.items(), 1):
            if user32.RegisterHotKey(None, i, mods | 0x4000, vk):    # 0x4000: no auto-repeat
                ids[i] = mid
            else:
                taken.append(mid)
        ready.set()
        for mid in taken:
            self.app.call(self.app.hotkey_taken, mid)
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312 and msg.wParam in ids:     # WM_HOTKEY
                self.app.call(self.app.on_hotkey, ids[msg.wParam])
        for i in ids:
            user32.UnregisterHotKey(None, i)


# ---------------------------------------------------------------- stats
class Stats:
    """How often each meme fired and who triggered the most: this stream (since the app opened) and all time."""

    def __init__(self):
        self.all = self._empty()
        try:
            if STATS_FILE.exists():
                self.all.update(json.loads(STATS_FILE.read_text("utf-8")))
        except Exception as e:
            print("stats.json could not be read:", e)
        self.session = self._empty()

    @staticmethod
    def _empty():
        return {"since": time.time(), "memes": {}, "viewers": {}, "sources": {}}

    def add(self, mid, source, by):
        for s in (self.all, self.session):
            s["memes"][mid] = s["memes"].get(mid, 0) + 1
            s["sources"][source] = s["sources"].get(source, 0) + 1
            if by:
                k = f"{source}:{by}"
                s["viewers"][k] = s["viewers"].get(k, 0) + 1
        if len(self.all["viewers"]) > 5000:      # keep the file small
            top = sorted(self.all["viewers"].items(), key=lambda kv: -kv[1])[:2000]
            self.all["viewers"] = dict(top)
        self.save()

    def reset(self, scope):
        if scope in ("all", "both"):
            self.all = self._empty()
            self.save()
        if scope in ("session", "both"):
            self.session = self._empty()

    def save(self):
        tmp = STATS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.all, ensure_ascii=False), "utf-8")
        os.replace(tmp, STATS_FILE)

    def public(self):
        def cut(s):
            return {**s, "viewers": dict(sorted(s["viewers"].items(), key=lambda kv: -kv[1])[:50])}
        return {"session": cut(self.session), "all": cut(self.all)}


# ---------------------------------------------------------------- meme packs
PACK_EXT = ".kmspack"
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".avif", ".apng")
AUDIO_EXT = (".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac", ".opus", ".weba")
PACK_KEYS = ("title", "phrases", "commands", "duration", "volume", "start", "end", "hotkey", "animation",
             "exitAnimation", "position", "posX", "posY", "soundVolume", "soundName", "name", "url", "fill")


class PackError(Exception):
    pass


def _sha1(data):
    return hashlib.sha1(data).hexdigest()


def clean_pack_meme(e):
    """Only known keys with sane types and sizes: a pack comes from someone else."""
    m = {}
    text = lambda v, n: str(v)[:n] if isinstance(v, (str, int, float)) else None
    num = lambda v, lo, hi: min(max(float(v), lo), hi) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    if (v := text(e.get("title"), 80)) is not None:
        m["title"] = v
    if (v := text(e.get("name"), 80)) is not None:
        m["name"] = v
    m["phrases"] = [str(p)[:200] for p in (e.get("phrases") or []) if isinstance(p, str) and p.strip()][:30]
    cmds = []
    for c in e.get("commands") or []:
        if isinstance(c, str) and (c := re.sub(r"\s+", "", c.lower())[:40]):
            cmds.append(c if c.startswith("!") else "!" + c)
    m["commands"] = cmds[:30]
    for k, lo, hi in (("duration", 0, 600), ("volume", 0, 100), ("start", 0, 86400), ("end", 0, 86400),
                      ("posX", 0, 100), ("posY", 0, 100), ("soundVolume", 0, 100)):
        if (v := num(e.get(k), lo, hi)) is not None:
            m[k] = v
    for k in ("animation", "exitAnimation"):
        if isinstance(e.get(k), str) and re.fullmatch(r"[a-z]{0,12}", e[k]):
            m[k] = e[k]
    if e.get("position") == "custom":
        m["position"] = "custom"
    if e.get("fill") in (True, "fit", "cover"):
        m["fill"] = e["fill"]
    if isinstance(e.get("hotkey"), str) and parse_hotkey(e["hotkey"]):
        m["hotkey"] = e["hotkey"]
    if isinstance(e.get("soundName"), str):
        m["soundName"] = e["soundName"][:80]
    if isinstance(e.get("url"), str) and re.match(r"https?://", e["url"]):
        m["url"] = e["url"][:2000]
    return m


def export_pack(memes, dest):
    """Writes the memes (with their media and sounds) to one .kmspack file (a zip)."""
    items = []
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for i, m in enumerate(memes, 1):
            e = {k: m.get(k) for k in PACK_KEYS if m.get(k) not in (None, "", [])}
            e["type"] = m.get("type", "image")
            for k, tag in (("file", ""), ("sound", "-sfx")):
                f = MEMES_DIR / m[k] if m.get(k) else None
                if f and f.exists():
                    arc = f"media/{i:03d}{tag}{f.suffix.lower()}"
                    # media is already compressed: store it as is
                    z.write(f, arc, compress_type=zipfile.ZIP_STORED)
                    e[k] = arc
            if e.get("file") or e.get("url"):
                items.append(e)
        if not items:
            raise PackError("pack_empty")
        z.writestr("pack.json", json.dumps({"app": APP_NAME, "format": 1, "version": VERSION,
                                            "created": time.strftime("%Y-%m-%d %H:%M"), "memes": items},
                                           ensure_ascii=False, indent=1))
    return len(items)


def import_pack(store, src):
    """Adds the memes of a pack (a .kmspack/.zip file or a folder). Memes whose picture or
    video is already in the list are skipped. Returns (added, skipped)."""
    src = Path(src)
    z = None
    if src.is_dir():
        def read(name):
            p = (src / name).resolve()
            if src.resolve() not in p.parents:
                raise PackError("pack_bad")
            return p.read_bytes()
    else:
        try:
            z = zipfile.ZipFile(src)
        except zipfile.BadZipFile:
            raise PackError("pack_bad")
        if sum(i.file_size for i in z.infolist()) > 4 * 1024 ** 3:
            raise PackError("pack_bad")
        read = z.read
    try:
        try:
            manifest = json.loads(read("pack.json").decode("utf-8"))
        except (KeyError, FileNotFoundError, ValueError):
            raise PackError("pack_bad")
        if not isinstance(manifest, dict) or manifest.get("app") != APP_NAME or not isinstance(manifest.get("memes"), list):
            raise PackError("pack_bad")
        have = {_sha1((MEMES_DIR / m["file"]).read_bytes()) for m in store.memes
                if m.get("file") and (MEMES_DIR / m["file"]).exists()}
        have_urls = {m.get("url") for m in store.memes if m.get("url")}
        used_keys = {m.get("hotkey") for m in store.memes if m.get("hotkey")}
        added = skipped = 0
        for e in manifest["memes"][:1000]:
            if not isinstance(e, dict):
                continue
            m = clean_pack_meme(e)
            if not m["phrases"] and not m["commands"]:
                continue
            ver = int(time.time() * 1000) + added
            m.update(id=uuid.uuid4().hex, created=time.time(), ver=ver, enabled=True)
            fname = e.get("file")
            if isinstance(fname, str) and re.fullmatch(r"media/[\w.\-]{1,80}", fname):
                ext = Path(fname).suffix.lower()
                if ext not in IMAGE_EXT + VIDEO_EXT + AUDIO_EXT:
                    continue
                data = read(fname)
                h = _sha1(data)
                if h in have:
                    skipped += 1
                    continue
                have.add(h)
                m["file"] = f"{m['id']}-{ver}{ext}"
                (MEMES_DIR / m["file"]).write_bytes(data)
                m["type"] = "video" if ext in VIDEO_EXT else "audio" if ext in AUDIO_EXT else "image"
                m.pop("url", None)
            elif m.get("url"):
                if m["url"] in have_urls:
                    skipped += 1
                    continue
                have_urls.add(m["url"])
                m["type"] = ("video" if re.search(r"\.(mp4|webm|mov|m4v|ogv)(\?|$)", m["url"], re.I)
                             else "audio" if re.search(r"\.(mp3|wav|ogg|m4a|aac|flac|opus)(\?|$)", m["url"], re.I) else "image")
            else:
                continue
            sname = e.get("sound")
            if isinstance(sname, str) and re.fullmatch(r"media/[\w.\-]{1,80}", sname) and Path(sname).suffix.lower() in AUDIO_EXT:
                m["sound"] = f"{m['id']}-{ver}-sfx{Path(sname).suffix.lower()}"
                (MEMES_DIR / m["sound"]).write_bytes(read(sname))
            if m.get("hotkey") in used_keys:
                m.pop("hotkey")
            elif m.get("hotkey"):
                used_keys.add(m["hotkey"])
            if m["type"] == "image" and not m.get("duration"):
                m["duration"] = 4
            store.memes.append(m)
            added += 1
        return added, skipped
    finally:
        if z:
            z.close()


def downloads_dir():
    d = Path.home() / "Downloads"
    return d if d.is_dir() else Path.home()


def reveal_file(path):
    """Shows the file in Explorer (Windows) so it is easy to send to someone."""
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", str(path)])
    except Exception:
        pass


# ---------------------------------------------------------------- one-click update (Windows build)
class UpdateError(Exception):
    def __init__(self, key, **kw):
        super().__init__(key)
        self.key, self.kw = key, kw


UPDATE_SCRIPT = r"""@echo off
chcp 65001 >nul
set "SRC={src}"
set "DST={dst}"
set "LOG={log}"
echo [%date% %time%] waiting for the app to close >> "%LOG%"
set n=0
:wait
tasklist /FI "PID eq {pid}" /NH 2>nul | find /I "KickMemeScreen" >nul || goto closed
set /a n+=1
if %n% GEQ 20 echo [%date% %time%] the app did not close, ending it >> "%LOG%"
if %n% GEQ 20 taskkill /F /PID {pid} >nul 2>&1
ping -n 2 127.0.0.1 >nul
goto wait
:closed
echo [%date% %time%] copying >> "%LOG%"
robocopy "%SRC%\_internal" "%DST%\_internal" /MIR /R:20 /W:1 /NFL /NDL /NJH /NJS /NP >> "%LOG%" 2>&1
robocopy "%SRC%" "%DST%" /R:20 /W:1 /NFL /NDL /NJH /NJS /NP >> "%LOG%" 2>&1
echo [%date% %time%] starting the new version >> "%LOG%"
cd /d "%DST%"
start "" "%DST%\KickMemeScreen.exe"
rmdir /s /q "{tmp}"
(goto) 2>nul & del "%~f0"
"""


class Updater:
    def __init__(self, app):
        self.app = app
        self.busy = False

    @staticmethod
    def supported():
        return FROZEN and sys.platform == "win32"

    def status(self, phase, key=None, **kw):
        self.app.emit({"type": "updating", "phase": phase, "text": self.app.t(key, **kw) if key else ""})

    async def _fetch(self, http, url, dest, progress=None):
        if not url.startswith("https://"):
            shutil.copy(url, dest)          # a local file (only used by the build tests)
            return
        async with http.get(url) as r:
            r.raise_for_status()
            total, done, last = int(r.headers.get("Content-Length") or 0), 0, -1
            with open(dest, "wb") as f:
                async for chunk in r.content.iter_chunked(1 << 16):
                    f.write(chunk)
                    done += len(chunk)
                    if progress and total and (pct := done * 100 // total) != last:
                        last = pct
                        progress(pct)

    async def install(self):
        u = self.app.update
        if self.busy or not u or not u.get("zip") or not u.get("sums") or not self.supported():
            return
        self.busy = True
        self.app.log("log_upd_start", {"v": u["version"]})
        try:
            try:
                probe = APP_DIR / ".kms-write-test"
                probe.write_text("x")
                probe.unlink()
            except OSError:
                raise UpdateError("upd_e_write")
            shutil.rmtree(UPDATE_DIR, ignore_errors=True)
            UPDATE_DIR.mkdir(parents=True)
            zip_path, sums = UPDATE_DIR / "update.zip", UPDATE_DIR / "SHA256SUMS.txt"
            self.status("dl", "upd_dl", pct=0)
            async with ClientSession(timeout=ClientTimeout(total=None, sock_connect=30, sock_read=120), trust_env=True,
                                     headers={"User-Agent": f"{APP_NAME}/{VERSION}"}) as http:
                await self._fetch(http, u["sums"], sums)
                await self._fetch(http, u["zip"], zip_path, lambda p: self.status("dl", "upd_dl", pct=p))
            self.status("verify", "upd_verify")
            want = next((ln.split()[0].lower() for ln in sums.read_text("utf-8", "replace").splitlines()
                         if ln.strip().endswith("KickMemeScreen-Windows.zip")), None)

            def sha256(p):
                h = hashlib.sha256()
                with open(p, "rb") as f:
                    while b := f.read(1 << 20):
                        h.update(b)
                return h.hexdigest()

            if not want or want != await asyncio.to_thread(sha256, zip_path):
                raise UpdateError("upd_e_hash")

            def unpack():
                with zipfile.ZipFile(zip_path) as z:
                    z.extractall(UPDATE_DIR / "new")
                zip_path.unlink()
            await asyncio.to_thread(unpack)
            new = UPDATE_DIR / "new" / "KickMemeScreen"
            if not (new / "KickMemeScreen.exe").exists() or not (new / "_internal").is_dir():
                raise UpdateError("upd_e_hash")
            script = Path(tempfile.gettempdir()) / f"kickmemescreen-update-{os.getpid()}.cmd"
            script.write_text(UPDATE_SCRIPT.format(src=new, dst=APP_DIR, log=DATA / "update.log", pid=os.getpid(),
                                                   tmp=UPDATE_DIR).replace("\n", "\r\n"), "utf-8")
            self.status("restart", "upd_restart")
            subprocess.Popen(["cmd.exe", "/d", "/c", str(script)], cwd=tempfile.gettempdir(), close_fds=True,
                             creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
            await asyncio.sleep(1.5)
            self.app.listener.stop()
            self.app.hotkeys.stop()
            hard_exit(0)
        except UpdateError as e:
            self.status("error", e.key, **e.kw)
            self.app.log(e.key, e.kw)
        except Exception as e:
            self.status("error", "upd_e", err=str(e) or type(e).__name__)
            self.app.log("upd_e", {"err": str(e) or type(e).__name__})
        shutil.rmtree(UPDATE_DIR, ignore_errors=True)
        self.busy = False


def hard_exit(code=0):
    """Ends the program at once. On Windows os._exit runs the shutdown code of every loaded DLL,
    and with the window's .NET and WebView2 loaded that can wait forever: the window then stays,
    frozen on "Reconnecting…", and the update never starts. TerminateProcess skips that."""
    if sys.platform == "win32":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            for f in (sys.stdout, sys.stderr):
                try:
                    f.flush()
                except Exception:
                    pass
            k.TerminateProcess(k.GetCurrentProcess(), code)
        except Exception:
            pass
    os._exit(code)


# ---------------------------------------------------------------- Kick channel points
AUTH_FILE = DATA / "kick-auth.json"
KICK_API = os.environ.get("KMS_KICK_API") or "https://api.kick.com/public/v1"


class Points:
    """Viewers spend Kick channel points on a meme. The streamer connects with Kick once (only for this);
    the app then keeps one Kick reward per meme that has a price, and shows the meme when it is redeemed.
    A redemption the app can't show (meme turned off or deleted) is rejected, so the viewer gets the points back."""

    def __init__(self, app):
        self.app = app
        self.auth = {}
        self.task = None
        self.pending = {}           # login state → PKCE verifier
        try:
            self.auth = json.loads(AUTH_FILE.read_text("utf-8"))
        except Exception:
            pass

    def save(self):
        AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
        AUTH_FILE.write_text(json.dumps(self.auth), "utf-8")

    def active(self):
        return bool(self.app.store.settings.get("pointsOn") and self.auth.get("refresh"))

    def public(self):
        return {"user": self.auth.get("user") or "", "error": self.auth.get("error") or ""} if self.auth.get("refresh") else None

    def login_url(self):
        verifier = base64.urlsafe_b64encode(os.urandom(48)).rstrip(b"=").decode()
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = f"{PORT}.{uuid.uuid4().hex}"
        self.pending = {state: verifier}
        return f"{EVENTS_URL.replace('wss://', 'https://').replace('ws://', 'http://')}/auth/start?state={state}&challenge={challenge}"

    async def _token(self, body):
        base = EVENTS_URL.replace("wss://", "https://").replace("ws://", "http://")
        async with ClientSession(timeout=ClientTimeout(total=20), trust_env=True) as h, h.post(base + "/auth/token", json=body) as r:
            j = await r.json(content_type=None)
            if r.status != 200 or not j.get("access_token"):
                raise RuntimeError(j.get("error_description") or j.get("error") or j.get("message") or f"HTTP {r.status}")
        self.auth.update(access=j["access_token"], refresh=j.get("refresh_token") or self.auth.get("refresh"),
                         exp=time.time() + int(j.get("expires_in") or 3600) - 120)

    async def finish(self, state, code):
        verifier = self.pending.pop(state, None)
        if not verifier or not code:
            raise RuntimeError("login expired, try again")
        await self._token({"code": code, "verifier": verifier})
        me = await self.call("GET", "/users")
        u = ((me or {}).get("data") or [{}])[0]
        self.auth.update(user=u.get("name") or "", uid=u.get("user_id"), error="")
        subs = await self.call("GET", "/events/subscriptions")
        if not any(x.get("event") == "channel.reward.redemption.updated" for x in (subs or {}).get("data") or []):
            await self.call("POST", "/events/subscriptions", {"events": [{"name": "channel.reward.redemption.updated", "version": 1}], "method": "webhook"})
        self.save()
        self.app.log("log_pts_on", {"user": self.auth["user"]})
        self.sync_soon()

    async def logout(self):
        self.app.store.settings["pointsOn"] = False
        await self.sync()               # removes the app's rewards from Kick
        self.auth = {}
        AUTH_FILE.unlink(missing_ok=True)

    async def call(self, method, path, body=None, again=True):
        if time.time() > self.auth.get("exp", 0):
            await self._token({"refresh_token": self.auth.get("refresh")})
            self.save()
        async with ClientSession(timeout=ClientTimeout(total=20), trust_env=True) as h, h.request(
                method, KICK_API + path, json=body, headers={"Authorization": "Bearer " + self.auth["access"]}) as r:
            if r.status == 401 and again:
                self.auth["exp"] = 0
                return await self.call(method, path, body, False)
            txt = await r.text()
            if r.status == 404:
                return None
            if r.status >= 400:
                raise RuntimeError((json.loads(txt).get("message") if txt.startswith("{") else txt[:200]) or f"HTTP {r.status}")
            return json.loads(txt) if txt else {}

    def sync_soon(self):
        if self.auth.get("refresh") and (not self.task or self.task.done()):
            self.task = asyncio.ensure_future(self._sync_later())

    async def _sync_later(self):
        await asyncio.sleep(1)
        await self.sync()

    async def sync(self):
        """One Kick reward per meme with a price (while the feature is on); none otherwise."""
        if not self.auth.get("refresh"):
            return
        on, owned, err = self.app.store.settings.get("pointsOn"), set(self.auth.get("ids") or []), ""
        try:
            for m in self.app.store.memes:
                want = on and m.get("enabled", True) and int(m.get("points") or 0) > 0
                title = ("Meme: " + (m.get("title") or (m.get("phrases") or m.get("commands") or [m.get("name") or "?"])[0]))[:50]
                sig = f"{title}|{m.get('points')}"
                rid = m.get("rewardId")
                if want and rid and m.get("rewardSig") == sig:
                    continue
                if want and rid:
                    if await self.call("PATCH", f"/channels/rewards/{rid}", {"title": title, "cost": int(m["points"]), "is_enabled": True}) is None:
                        rid = None
                if want and not rid:
                    r = await self.call("POST", "/channels/rewards", {"title": title, "cost": int(m["points"]), "description": "KickMemeScreen",
                                                                       "should_redemptions_skip_request_queue": False})
                    rid = (r.get("data") or {}).get("id")
                if not want and rid:
                    await self.call("DELETE", f"/channels/rewards/{rid}")
                    owned.discard(rid)
                    rid = None
                m["rewardId"], m["rewardSig"] = rid, sig if rid else None
                if rid:
                    owned.add(rid)
            used = {m.get("rewardId") for m in self.app.store.memes}
            for rid in owned - used:            # rewards of deleted memes
                await self.call("DELETE", f"/channels/rewards/{rid}")
            owned &= used
        except Exception as e:
            err = str(e) or type(e).__name__
            self.app.log("log_pts_err", {"err": err})
        self.auth.update(ids=sorted(x for x in owned if x), error=err)
        if self.auth.get("refresh"):
            self.save()
        self.app.store.save()
        self.app.broadcast_state()

    def redeemed(self, d):
        if d.get("status") != "pending" or not self.auth.get("refresh"):
            return
        rid, red = (d.get("reward") or {}).get("id"), d.get("id")
        m = next((m for m in self.app.store.memes if rid and m.get("rewardId") == rid), None)
        user = str((d.get("redeemer") or {}).get("username") or "")
        s, now = self.app.store.settings, time.time()
        num = lambda k, d: int(s.get(k, d)) if str(s.get(k, d)).isdigit() else d
        u = user.lower()
        self.recent = [x for x in getattr(self, "recent", []) if now - x < 60]
        self.users = getattr(self, "users", {})
        ok = bool(m and self.active() and m.get("enabled", True)
                  and now - self.users.get(u, 0) >= num("pointsUserCd", 60)          # one viewer can't spam
                  and len(self.recent) < (num("pointsMax", 3) or 999))               # not too many in a minute
        if ok:
            self.users[u] = now
            self.recent.append(now)
            if num("pointsCd", 30):         # the reward rests on Kick: nobody can spend points on it meanwhile
                asyncio.ensure_future(self._rest(rid, num("pointsCd", 30)))
            self.app.log("log_pts", {"user": user, "name": m.get("title") or m.get("name") or "meme"})
            self.app.trigger(m, by=user, source="points", text=(d.get("reward") or {}).get("title") or "")
        if red and (m or rid in (self.auth.get("ids") or [])):     # not shown: the viewer gets the points back
            asyncio.ensure_future(self._answer(red, ok))

    async def _rest(self, rid, secs):
        try:
            await self.call("PATCH", f"/channels/rewards/{rid}", {"is_paused": True})
            await asyncio.sleep(secs)
            await self.call("PATCH", f"/channels/rewards/{rid}", {"is_paused": False})
        except Exception as e:
            self.app.log("log_pts_err", {"err": str(e) or type(e).__name__})

    async def _answer(self, red, ok):
        try:
            await self.call("POST", "/channels/rewards/redemptions/" + ("accept" if ok else "reject"), {"ids": [red]})
        except Exception as e:
            self.app.log("log_pts_err", {"err": str(e) or type(e).__name__})


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


# ---------------------------------------------------------------- app
class App:
    def __init__(self, args):
        self.args = args
        self.store = Store()
        self.loop = None
        self.panels, self.screens, self.previews = set(), set(), set()
        self.listener = Listener(self)
        self.teach_until, self.taught_at, self.vocab_model = 0, 0.0, None
        self.chats = {p: CHAT_CLASSES[p](self) for p in PLATFORMS}
        self.chat_state = {p: ("", "chat_off", {}) for p in PLATFORMS}
        self.user_last = {}
        self.hotkeys = Hotkeys(self)
        self.stats = Stats()
        self.update = None
        self.updater = Updater(self)
        self.points = Points(self)
        self.last_fired = {}
        self.fired_keys = set()
        self.partial_hits = set()
        self.last_cmd = {}
        self.listen_state = ("", "off", {})
        self.logs = []          # (time, key, params)
        self.history = []       # recent triggers
        self.alert_seen = {}    # (kind, platform, user) → time, so one event that arrives twice shows once
        self._list_task, self._list_again = None, False
        self._alerts_from_memes()

    @property
    def lang(self):
        return self.store.settings.get("uiLang") or "en"

    def t(self, key, /, **kw):   # "/": a message may have its own {key}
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

    def on_text(self, text, key, final, sure=None):
        """Speech: final=False is Vosk's running guess, which it often corrects a moment later.
        A guess fires a meme only once two guesses in a row contain the phrase, so a word heard
        wrongly for a split second doesn't. sure: the final text without the words Vosk was unsure of."""
        self.emit({"type": "transcript", "text": text, "final": final})
        if final and text and time.time() < self.teach_until:
            self.teach_until = 0          # "Teach by voice": the editor adds how the app heard the phrase
            self.taught_at = time.time()
            self.emit({"type": "taught", "text": text})
            return
        n = norm(text if sure is None else sure)
        if not n:
            return
        s, now = self.store.settings, time.time()
        seen, self.partial_hits = self.partial_hits, set()
        if s.get("cmdOn") and self.voice_command(n, text, key, final, seen, norm(text)):
            return      # "Jarvis, game mode" is for OBS: no meme from the same words
        for m in self.store.memes:
            k = key + "|" + m["id"]
            if (not m.get("enabled", True) or k in self.fired_keys
                    or now - self.last_fired.get(m["id"], 0) < float(s["cooldown"])):
                continue
            hit = next((p for p in m.get("phrases", []) if matches(n, norm(p), float(s["fuzzy"]))), None)
            if hit and not final and key.startswith("v") and k not in seen:
                self.partial_hits.add(k)      # wait for the next guess
                continue
            if hit:
                self.fired_keys.add(k)
                self.log("log_voice", {"text": text if len(text) < 80 else text[:77] + "…",
                                       "name": m.get("title") or m.get("name") or "meme"})
                self.trigger(m, source="voice", text=text, phrase=hit)
        if len(self.fired_keys) > 2000:
            self.fired_keys.clear()

    def grammar_phrases(self):
        """What the phrase-only recogniser listens for: meme phrases and "wake word + command"."""
        s = self.store.settings
        out = [gram_norm(p) for m in self.store.memes if m.get("enabled", True) for p in m.get("phrases", [])]
        wake = gram_norm(s.get("cmdWake") or "")
        if s.get("cmdOn") and wake:
            out += [gram_norm(c["phrase"]) if norm(c["phrase"]).startswith(norm(wake)) else f"{wake} {gram_norm(c['phrase'])}"
                    for c in s.get("cmds") or [] if c.get("phrase")]
        return out

    def on_grammar(self, hits, key):
        """Trigger words the phrase-only recogniser heard and the normal one agrees with."""
        s, now = self.store.settings, time.time()
        if now - self.taught_at < 3:
            return      # that was you teaching a phrase, not saying it on stream
        for p in hits:
            n = norm(p)
            if s.get("cmdOn") and self.voice_command(n, p, key, True, set(), n):
                continue
            for m in self.store.memes:
                if not m.get("enabled", True) or not any(norm(x) == n for x in m.get("phrases", [])):
                    continue
                if now - self.last_fired.get(m["id"], 0) < max(3.0, float(s["cooldown"])):
                    continue      # the normal recogniser already fired it for these words
                self.log("log_voice", {"text": p, "name": m.get("title") or m.get("name") or "meme"})
                self.emit({"type": "transcript", "text": p, "final": True})
                self.trigger(m, source="voice", text=p, phrase=p)

    def voice_command(self, n, text, key, final, seen, full=None):
        """The wake word, then a command said right after it. Returns True when it is a command
        (or will be, once Vosk's next guess still has it), so the same words don't fire a meme."""
        s = self.store.settings
        wake, cmds = norm(s.get("cmdWake") or ""), [c for c in s.get("cmds") or [] if c.get("phrase")]
        if not wake or not cmds:
            return False
        # the wake word decides; after it, Vosk's less sure words count too ("sure" drops them)
        words = (full or n).split()
        heard = False
        for i, end in wake_spots(words, wake):
            heard = True
            rest = " ".join(words[end:])
            c = next((c for c in cmds if cmd_match(rest, cmd_words(c["phrase"], wake))), None)
            if not c:
                continue
            k = key + "|cmd|" + c["id"]
            if k in self.fired_keys:
                return True
            if not final and key.startswith("v") and k not in seen:
                self.partial_hits.add(k)      # wait for the next guess
                return True
            if time.time() - self.last_cmd.get(c["id"], 0) < 4:
                return True
            self.fired_keys.add(k)
            self.last_cmd[c["id"]] = time.time()
            self.emit({"type": "cmdhit", "id": c["id"], "text": text})
            asyncio.ensure_future(self.run_cmd(c, text))
            return True
        if heard and final and time.time() - self.last_cmd.get("", 0) > 2:
            self.last_cmd[""] = time.time()      # the wake word, but no command: say so in the log
            self.log("log_cmd_miss", {"text": text if len(text) < 80 else text[:77] + "…"})
        return False

    async def run_cmd(self, c, text=""):
        """Does a voice command in OBS. Returns an error message, or None when it worked."""
        what = self.t("cmd_do_" + c["action"], target=c.get("target") or "")
        short = text if len(text) < 60 else text[:57] + "…"
        try:
            req = obs_request(c)
            await obs_call(self.store.settings, [req])
        except ObsError as e:
            err = self.t(e.key, **e.kw)
            self.log("log_cmd_err", {"text": short or c["phrase"], "err": err})
            self.emit({"type": "cmd", "ok": False, "text": err})
            return err
        self.log("log_cmd", {"text": short or c["phrase"], "what": what})
        self.emit({"type": "cmd", "ok": True, "text": what})
        return None

    def can_trigger(self, roles):
        who = self.store.settings["kickWho"]
        return who == "all" or "mod" in roles or (who == "sub" and "sub" in roles)

    def on_chat(self, platform, user, content, roles, test=False):
        """A chat message from any platform. Returns None when a meme fired (or the message
        was not a command), otherwise a translated reason."""
        first = (content.strip().split() or [""])[0].lower()
        if not first.startswith("!"):
            return None
        t = self.t
        m = next((m for m in self.store.memes if first in (m.get("commands") or [])), None)
        if not m:
            return t("why_nomeme")
        if not m.get("enabled", True):
            return t("why_disabled")
        if self.store.settings.get("pointsOnly") and self.points.active() and not test:
            return t("why_points")
        if not test and user.lower().lstrip("@") in {str(b).lower().lstrip("@") for b in self.store.settings.get("blockedUsers") or []}:
            return t("why_blocked")
        if not self.can_trigger(roles):
            return t("why_perm")
        s, now, u = self.store.settings, time.time(), f"{platform}:{user.lower()}"
        if not test and now - self.user_last.get(u, 0) < float(s["kickUserCooldown"]):
            return t("why_user_cd")
        if now - self.last_fired.get(m["id"], 0) < float(s["cooldown"]):
            return t("why_meme_cd")
        if not test:
            self.user_last[u] = now
            if len(self.user_last) > 5000:
                self.user_last = {k: v for k, v in self.user_last.items() if now - v < 600}
        self.log("log_chat_fired", {"p": self.chats[platform].label, "user": user, "cmd": first})
        self.trigger(m, user, source="test" if test else platform, text=first, phrase=first)
        return None

    def alert(self, kind, platform, user, test=False, text=None, **vals):
        """A follow, sub, gift or raid: shows the streamer's own photo, video or sound with their text.
        Alerts skip cooldowns and permissions and wait their turn in the screen's queue."""
        if kind not in ALERT_KINDS:
            return False
        cfg = (self.store.settings.get("alerts") or {}).get(kind) or {}
        user = str(user or "").strip().lstrip("@")[:60] or "?"
        if not test:
            if not cfg.get("on"):
                return False
            name = user.lower()
            if name in {str(b).lower().lstrip("@") for b in self.store.settings.get("blockedUsers") or []}:
                return False
            now, key = time.time(), (kind, platform, name)
            # a follow is shown once an hour per viewer (unfollow/follow spam); other events only merge duplicates
            if now - self.alert_seen.get(key, 0) < (3600 if kind == "follow" else 15):
                return False
            self.alert_seen[key] = now
            if len(self.alert_seen) > 5000:
                self.alert_seen = {k: v for k, v in self.alert_seen.items() if now - v < 3600}
        tpl = str((text if text is not None else cfg.get("text")) or "").strip() or self.t("alert_" + kind)
        fill = {"user": user, "months": vals.get("months") or 1, "count": vals.get("count") or 1, "viewers": vals.get("viewers") or 0}
        msg = tpl
        for k, v in fill.items():
            msg = msg.replace("{" + k + "}", str(v))
        msg = msg[:200]
        m = self.alert_media(kind)
        self.log("log_alert", {"p": self.chats[platform].label if platform in self.chats else "Test", "text": msg})
        if not self.screens and not self.rehearsal:
            self.emit({"type": "warn", "msg": self.t("no_screen")})
        self.emit({"type": "show", "meme": m, "by": None, "view": self.view(),
                   "alert": {"kind": kind, "text": msg, "look": alert_look(cfg),
                             "duration": m["duration"] if m else alert_timing(cfg, "")["duration"]}}, self.targets())
        item = {"id": None, "time": time.strftime("%H:%M:%S"), "source": "test" if test else platform,
                "by": user, "text": msg, "phrase": None, "rehearsal": self.rehearsal, "alert": kind}
        self.history = (self.history + [item])[-30:]
        self.emit({"type": "fired", "item": item, "stats": None})
        return True

    def _alerts_from_memes(self):
        """1.5.0 let an alert pick one of the memes; alerts now have their own file. Copy it over once."""
        alerts, changed = self.store.settings.get("alerts") or {}, False
        for kind, cfg in alerts.items():
            if not isinstance(cfg, dict) or "meme" not in cfg:
                continue
            changed, m = True, self.store.get(cfg.pop("meme") or "")
            if m and m.get("file") and not cfg.get("file") and (MEMES_DIR / m["file"]).exists():
                ext = Path(m["file"]).suffix
                cfg["file"] = f"alert-{kind}-{int(time.time() * 1000)}{ext}"
                shutil.copyfile(MEMES_DIR / m["file"], MEMES_DIR / cfg["file"])
                cfg.update(type=m.get("type") or "image", name=m.get("name") or m["file"], volume=m.get("volume", 80))
                changed = True
        if changed:
            self.store.save()

    def alert_media(self, kind):
        """The photo, video or sound the streamer uploaded for this alert, shaped like a meme for the screen."""
        cfg = (self.store.settings.get("alerts") or {}).get(kind) or {}
        f = cfg.get("file")
        if not f or not (MEMES_DIR / f).exists():
            return None
        t = cfg.get("type") or "image"
        tm = alert_timing(cfg, t)
        out = {"id": "alert-" + kind, "type": t, "src": f"/memes/{f}", "volume": cfg.get("volume", 80),
               "name": cfg.get("name") or f, **tm, **alert_look(cfg)}
        snd = cfg.get("sound")
        if t != "audio" and snd and (MEMES_DIR / snd).exists():
            # its own sound instead of the video's (or with a picture): the video plays muted
            out.update(soundSrc=f"/memes/{snd}", soundVolume=cfg.get("soundVolume", 80),
                       soundName=cfg.get("soundName") or snd, muteVideo=True)
            if t == "image" and not cfg.get("duration"):
                out["duration"] = 0         # a picture stays until its sound is over
        return out

    def list_channels(self):
        """The connected channels as the public list stores them ("platform:name")."""
        s, out = self.store.settings, set()
        for p in PLATFORMS:
            raw = str(s.get(p + "Channel") or "").strip()
            if not raw or not s.get(p + "Auto"):
                continue
            if p == "youtube":
                kind, ident = youtube_target(raw)
                name = ident[1:] if kind == "channel" and ident.startswith("@") else ""
            elif p == "twitch":
                name = twitch_channel(raw)
            else:
                name = raw.lower()
            if re.fullmatch(r"[A-Za-z0-9_.-]{2,40}", name or ""):
                out.add(f"{p}:{name}")
        return out

    def sync_list(self):
        """Adds the streamer's channels to the public list (only after they said yes), and takes
        them off again when they say no or disconnect a channel."""
        if self.args.wav or self.args.no_browser and not os.environ.get("KMS_LIST_TEST"):
            return
        if self._list_task and not self._list_task.done():
            self._list_again = True
            return
        self._list_task = asyncio.ensure_future(self._sync_list())

    async def _sync_list(self):
        s = self.store.settings
        if not s.get("listId"):
            s["listId"] = uuid.uuid4().hex
        want = self.list_channels() if s.get("listOptIn") else set()
        joined = set(s.get("listJoined") or [])
        try:
            async with ClientSession(timeout=ClientTimeout(total=20), trust_env=True) as http:
                for entry in sorted(joined - want) + sorted(want):
                    p, name = entry.split(":", 1)
                    path = "/join" if entry in want else "/leave"
                    async with http.post(LIST_URL + path, json={"platform": p, "channel": name, "id": s["listId"]},
                                         headers={"User-Agent": f"{APP_NAME}/{VERSION}"}) as r:
                        if r.status == 200:
                            joined = joined | {entry} if path == "/join" else joined - {entry}
                        elif r.status == 409:
                            joined.discard(entry)       # someone else's copy already lists this channel
                        else:
                            print(f"List {path} {entry}: HTTP {r.status}")
        except Exception as e:
            print(f"List update failed: {e!r}")       # offline: tried again at the next start
        s["listJoined"] = sorted(joined)
        self.store.save()
        if self._list_again:
            self._list_again = False
            self.sync_list()

    def on_hotkey(self, mid):
        m = self.store.get(mid)
        if m and m.get("enabled", True):
            self.log("log_hotkey", {"key": m.get("hotkey"), "name": m.get("title") or m.get("name") or "meme"})
            self.trigger(m, source="hotkey", text=m.get("hotkey") or "", phrase=m.get("hotkey"))

    def hotkey_taken(self, mid):
        m = self.store.get(mid) or {}
        self.log("hotkey_taken", {"key": m.get("hotkey")})
        self.emit({"type": "warn", "msg": self.t("hotkey_taken", key=m.get("hotkey"))})

    def memes_changed(self):
        self.store.save()
        self.hotkeys.apply()
        self.points.sync_soon()
        self.broadcast_state()

    @property
    def rehearsal(self):
        return bool(self.store.settings.get("rehearsal"))

    def targets(self):
        """Where memes go: the OBS screen(s) and the app's preview, or only the preview while rehearsing."""
        return set(self.previews) if self.rehearsal else self.screens | self.previews

    def trigger(self, m, by=None, source="test", text="", phrase=None):
        self.last_fired[m["id"]] = time.time()
        counted = source != "test" and not self.rehearsal
        if counted:
            self.stats.add(m["id"], source, by)
        if not self.screens and not self.rehearsal:
            self.emit({"type": "warn", "msg": self.t("no_screen")})
        self.emit({"type": "show", "meme": Store.public(m), "by": by, "view": self.view()}, self.targets())
        item = {"id": m["id"], "time": time.strftime("%H:%M:%S"), "source": source, "by": by, "text": text,
                "phrase": phrase, "rehearsal": self.rehearsal}
        self.history = (self.history + [item])[-30:]
        self.emit({"type": "fired", "item": item, "stats": self.stats.public() if counted else None})

    def recap(self):
        """The end-of-stream card: top viewers and memes of this stream."""
        st = self.stats.session
        memes = []
        for mid, n in sorted(st["memes"].items(), key=lambda kv: -kv[1]):
            m = self.store.get(mid)
            if m:
                p = Store.public(m)
                memes.append({"title": m.get("title") or (m.get("phrases") or m.get("commands") or [m.get("name") or "meme"])[0],
                              "src": p["src"], "type": p["type"], "n": n})
            if len(memes) == 3:
                break
        viewers = [{"name": k.split(":", 1)[1], "platform": k.split(":", 1)[0], "n": n}
                   for k, n in sorted(st["viewers"].items(), key=lambda kv: -kv[1])[:5]]
        data = {"memes": memes, "viewers": viewers, "total": sum(st["sources"].values())}
        self.emit({"type": "recap", "data": data, "view": self.view()}, self.targets())
        return data

    def state(self):
        try:
            devices, audio_ok = list_mics(), True
        except Exception:
            devices, audio_ok = [], bool(self.args.wav)
        ls = self.listen_state
        return {
            "version": VERSION, "settings": self.store.settings,
            "memes": [Store.public(m) for m in self.store.memes],
            "listen": {"state": ls[0], "text": self.t(ls[1], **ls[2]), "running": self.listener.running},
            "chats": {p: {"state": st[0], "text": self.t(st[1], **st[2])} for p, st in self.chat_state.items()},
            "hotkeys": Hotkeys.supported, "points": self.points.public(), "update": self.update, "stats": self.stats.public(),
            "selfUpdate": Updater.supported(), "shortcut": Updater.supported(), "listUrl": LIST_URL,
            "alertMedia": {k: self.alert_media(k) for k in ALERT_KINDS}, "os": f"{platform.system()} {platform.release()} ({platform.version()})",
            "starter": (PACKS_DIR / "starter" / "pack.json").exists(), "window": dict(WINDOW),
            "screens": len(self.screens), "devices": devices, "audioOk": audio_ok,
            "logs": [self.render_log(e) for e in self.logs], "history": self.history,
            "langs": [{"code": c, "name": v[0], "vosk": bool(v[1]),
                       "voskReady": bool(v[1]) and find_vosk_model(c) is not None, "voskMB": v[2]}
                      for c, v in LANGS.items()],
        }

    def broadcast_state(self):
        self.emit({"type": "state", "state": self.state()})
        self.emit({"type": "view", "view": self.view()}, self.screens | self.previews)

    async def check_update_once(self):
        """Asks GitHub for the latest release. Returns its version, or raises when GitHub can't be reached."""
        test = os.environ.get("KMS_UPDATE_TEST")     # build tests: {"tag", "zip", "sums"} with local files
        if test:
            t = json.loads(test)
            j = {"tag_name": t["tag"], "assets": [{"name": "KickMemeScreen-Windows.zip", "browser_download_url": t["zip"]},
                                                  {"name": "SHA256SUMS.txt", "browser_download_url": t["sums"]}]}
        else:
            j = await latest_release()
        tag = str(j.get("tag_name") or "")
        if tag and version_tuple(tag) > version_tuple(VERSION) and (self.update or {}).get("version") != tag.lstrip("v"):
            assets = {a.get("name"): a.get("browser_download_url") for a in j.get("assets") or []}
            self.update = {"version": tag.lstrip("v"), "url": j.get("html_url") or f"https://github.com/{REPO}/releases/latest",
                           "zip": assets.get("KickMemeScreen-Windows.zip"), "sums": assets.get("SHA256SUMS.txt")}
            self.log("log_update", {"v": self.update["version"]})
            self.broadcast_state()
        return tag.lstrip("v")

    async def check_updates(self):
        await asyncio.sleep(5)
        while True:
            if self.store.settings.get("updateCheck", True) and not self.args.wav:
                try:
                    await self.check_update_once()
                except Exception:
                    pass        # offline or rate-limited: try again later
            await asyncio.sleep(30 * 60)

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
        role = request.query.get("role", request.query.get("rol"))
        is_screen = role in ("screen", "ekran")
        is_preview = role == "preview"          # the small copy of the OBS screen inside the app
        group = app.screens if is_screen else app.previews if is_preview else app.panels
        group.add(ws)
        if is_screen:
            await ws.send_json({"type": "view", "view": app.view()})
            app.log("log_screen_on")
            app.broadcast_state()
        elif is_preview:
            await ws.send_json({"type": "view", "view": app.view()})
        else:
            await ws.send_json({"type": "state", "state": app.state()})
            if request.query.get("app") and WINDOW["state"] == "installing":
                # the program's own window is up: the browser tab used meanwhile can be closed
                WINDOW.update(state="opened", err="")
                app.emit({"type": "window", "window": dict(WINDOW)})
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
        was_rehearsal = bool(s.get("rehearsal"))
        for k, v in body.items():
            if k in ("shortcut", "listId", "listJoined"):
                continue
            if k == "listOptIn":
                v = bool(v)
            if k == "cmdOn":
                v = bool(v)
            if k == "cmdWake":
                v = str(v or "").strip()[:40]
            if k == "obsPassword":
                v = str(v or "")[:200]
            if k == "obsPort":
                try:
                    v = max(1, min(65535, int(v)))
                except (TypeError, ValueError):
                    v = 4455
            if k == "cmds":
                v = [{"id": re.sub(r"[^\w-]", "", str(c.get("id") or uuid.uuid4().hex))[:40] or uuid.uuid4().hex,
                      "phrase": str(c.get("phrase") or "").strip()[:60],
                      "action": c.get("action") if c.get("action") in OBS_ACTIONS else "scene",
                      "target": str(c.get("target") or "")[:120]}
                     for c in (v if isinstance(v, list) else []) if isinstance(c, dict)][:50]
            if k == "alerts":
                old = s.get("alerts") or {}
                vol = lambda y: max(0, min(100, int(y) if str(y).isdigit() else 80))
                v = {kind: {**{f: (old.get(kind) or {}).get(f) for f in ("file", "type", "name", "sound", "soundName")
                               if (old.get(kind) or {}).get(f)},
                            "on": bool(x.get("on")), "text": str(x.get("text") or "").strip()[:160],
                            "volume": vol(x.get("volume", 80)), "soundVolume": vol(x.get("soundVolume", 80)),
                            **alert_look(x), **alert_timing(x)}
                     for kind, x in (v.items() if isinstance(v, dict) else []) if kind in ALERT_KINDS and isinstance(x, dict)}
            if k == "blockedUsers":
                v = sorted({str(x).strip().lstrip("@").lower()[:60] for x in (v if isinstance(v, list) else []) if str(x).strip()})[:500]
            if k in DEFAULTS:
                s[k] = v
        app.store.save()
        if "pointsOn" in body:
            app.points.sync_soon()
        if "listOptIn" in body:
            app.sync_list()
        if was_rehearsal != bool(s.get("rehearsal")):
            app.last_fired.clear()   # rehearsal tries must not hold memes back on stream
            app.user_last.clear()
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
        meta, upload, sound = None, None, None
        async for part in reader:
            if part.name == "data":
                meta = json.loads(await part.text())
            elif part.name in ("file", "sound") and part.filename:
                ext = Path(part.filename).suffix.lower()[:8] or ".bin"
                tmp = MEMES_DIR / f"upload-{uuid.uuid4().hex}{ext}"
                with open(tmp, "wb") as f:
                    while chunk := await part.read_chunk(1 << 16):
                        f.write(chunk)
                if part.name == "file":
                    upload = (tmp, part.filename, ext)
                else:
                    sound = (tmp, part.filename, ext)
        try:
            return await _save_meme(meta, upload, sound)
        finally:
            for x in (upload, sound):
                if x and x[0].exists():
                    remove_file(x[0])

    async def _save_meme(meta, upload, sound):
        if meta is None:
            return web.json_response({"error": app.t("e_nodata")}, status=400)
        existing = app.store.get(meta.get("id")) if meta.get("id") else None
        m = dict(existing) if existing else {"id": uuid.uuid4().hex, "created": time.time(), "enabled": True}
        for k in ("title", "phrases", "commands", "duration", "volume", "start", "end", "enabled", "hotkey",
                  "animation", "exitAnimation", "position", "posX", "posY", "soundVolume", "fill"):
            if k in meta:
                m[k] = meta[k]
        if "points" in meta:
            try:
                m["points"] = max(0, min(10_000_000, int(meta["points"] or 0)))
            except (TypeError, ValueError):
                m["points"] = 0
        if m.get("fill") not in (True, "fit", "cover"):
            m.pop("fill", None)
        m["ver"] = int(time.time() * 1000)
        if m.get("hotkey"):     # one shortcut, one meme: it moves from the meme that had it
            for o in app.store.memes:
                if o["id"] != m["id"] and o.get("hotkey") == m["hotkey"]:
                    o["hotkey"] = ""
        if sound or meta.get("removeSound"):
            if m.get("sound"):
                remove_file(MEMES_DIR / m["sound"])
            m["sound"] = None
        if sound:
            tmp, fname, ext = sound
            m["sound"] = f"{m['id']}-{m['ver']}-sfx{ext}"
            m["soundName"] = fname[:80]
            os.replace(tmp, MEMES_DIR / m["sound"])
        if upload:
            tmp, fname, ext = upload
            if existing and existing.get("file"):
                remove_file(MEMES_DIR / existing["file"])
            m["file"] = f"{m['id']}-{m['ver']}{ext}"
            os.replace(tmp, MEMES_DIR / m["file"])
            m.update(name=fname, url=None, type="video" if ext in VIDEO_EXT else "audio" if ext in AUDIO_EXT else "image")
        elif meta.get("url"):
            if existing and existing.get("file"):
                remove_file(MEMES_DIR / existing["file"])
            vid = re.search(r"\.(mp4|webm|mov|m4v|ogv)(\?|$)", meta["url"], re.I)
            aud = re.search(r"\.(mp3|wav|ogg|m4a|aac|flac|opus)(\?|$)", meta["url"], re.I)
            m.update(url=meta["url"], file=None, name=meta["url"].split("/")[-1][:60],
                     type="video" if vid else "audio" if aud else "image")
        elif not existing:
            return web.json_response({"error": app.t("e_nofile")}, status=400)
        if m["type"] == "image" and not m.get("duration"):
            m["duration"] = 4
        if m["type"] == "audio" and m.get("sound"):     # a sound meme has no separate sound effect
            remove_file(MEMES_DIR / m["sound"])
            m["sound"] = None
        if existing:
            app.store.memes[app.store.memes.index(existing)] = m
        else:
            app.store.memes.append(m)
        app.memes_changed()
        return web.json_response({"ok": True, "id": m["id"]})

    @routes.patch("/api/memes/{id}")
    async def patch_meme(request):
        m = app.store.get(request.match_info["id"])
        if m:
            body = await request.json()
            if "enabled" in body:
                m["enabled"] = bool(body["enabled"])
            app.memes_changed()
        return web.json_response({"ok": bool(m)})

    @routes.post("/api/memes/{id}/phrase")
    async def add_phrase(request):
        """Adds a phrase to a meme ("it heard this, it should have fired that")."""
        m = app.store.get(request.match_info["id"])
        p = re.sub(r"\s+", " ", str((await request.json()).get("phrase") or "")).strip()[:200]
        if not m or not p:
            return web.json_response({"ok": False})
        if norm(p) not in {norm(x) for x in m.get("phrases", [])}:
            m["phrases"] = (m.get("phrases", []) + [p])[:30]
            app.memes_changed()
        return web.json_response({"ok": True})

    @routes.delete("/api/memes/{id}")
    async def delete_meme(request):
        m = app.store.get(request.match_info["id"])
        if m:
            for k in ("file", "sound"):
                if m.get(k):
                    remove_file(MEMES_DIR / m[k])
            app.store.memes.remove(m)
            app.memes_changed()
        return web.json_response({"ok": True})

    @routes.post("/api/memes/{id}/test")
    async def test_meme(request):
        m = app.store.get(request.match_info["id"])
        if m:
            app.trigger(m, source="test")
        return web.json_response({"ok": bool(m), "screens": len(app.screens) or (1 if app.rehearsal else 0)})

    @routes.post("/api/alerts/test")
    async def alert_test(request):
        b = await request.json()
        ok = app.alert(str(b.get("kind")), "test", "Viewer123", test=True,
                       text=str(b.get("text") or "")[:160], months=3, count=5, viewers=42)
        return web.json_response({"ok": ok, "screens": len(app.screens) or (1 if app.rehearsal else 0)})

    @routes.post("/api/alerts/{kind}/media")
    async def alert_media_upload(request):
        """The alert's own photo, GIF, video or sound (uploaded like a meme's). With ?slot=sound:
        a separate sound that plays instead of the video's own sound (or with a picture)."""
        kind = request.match_info["kind"]
        if kind not in ALERT_KINDS:
            raise web.HTTPNotFound()
        slot = "sound" if request.query.get("slot") == "sound" else "file"
        ok_ext = AUDIO_EXT + VIDEO_EXT if slot == "sound" else IMAGE_EXT + VIDEO_EXT + AUDIO_EXT
        tmp = None
        async for part in await request.multipart():
            if part.name == "file" and part.filename:
                ext = Path(part.filename).suffix.lower()[:8]
                if ext not in ok_ext:
                    return web.json_response({"error": app.t("e_nofile")}, status=400)
                tmp = MEMES_DIR / f"upload-{uuid.uuid4().hex}{ext}"
                with open(tmp, "wb") as f:
                    while chunk := await part.read_chunk(1 << 16):
                        f.write(chunk)
                name = part.filename
        if not tmp:
            return web.json_response({"error": app.t("e_nofile")}, status=400)
        alerts = app.store.settings.setdefault("alerts", {})
        cfg = alerts.setdefault(kind, {})
        ext = tmp.suffix
        if slot == "sound":
            if cfg.get("sound"):
                remove_file(MEMES_DIR / cfg["sound"])
            cfg["sound"] = f"alert-{kind}-{int(time.time() * 1000)}-sfx{ext}"
            os.replace(tmp, MEMES_DIR / cfg["sound"])
            cfg["soundName"] = name[:80]
            app.store.save()
            app.broadcast_state()
            return web.json_response({"ok": True})
        if cfg.get("file"):
            remove_file(MEMES_DIR / cfg["file"])
        cfg["file"] = f"alert-{kind}-{int(time.time() * 1000)}{ext}"
        os.replace(tmp, MEMES_DIR / cfg["file"])
        cfg.update(name=name[:80], type="video" if ext in VIDEO_EXT else "audio" if ext in AUDIO_EXT else "image")
        cfg.pop("meme", None)
        app.store.save()
        app.broadcast_state()
        return web.json_response({"ok": True})

    @routes.delete("/api/alerts/{kind}/media")
    async def alert_media_delete(request):
        kind = request.match_info["kind"]
        cfg = (app.store.settings.get("alerts") or {}).get(kind) or {}
        slot = "sound" if request.query.get("slot") == "sound" else "file"
        if cfg.get(slot):
            remove_file(MEMES_DIR / cfg[slot])
        for f in (("sound", "soundName") if slot == "sound" else ("file", "type", "name", "meme")):
            cfg.pop(f, None)
        app.store.save()
        app.broadcast_state()
        return web.json_response({"ok": True})

    @routes.post("/api/obs/check")
    async def obs_check(request):
        """Voice commands page: is OBS reachable, and which scenes and sound sources does it have."""
        body = await request.json() if request.can_read_body else {}
        cfg = dict(app.store.settings)
        for k in ("obsPort", "obsPassword"):
            if k in body:
                cfg[k] = body[k]
        try:
            ver, scenes, inputs = await obs_call(cfg, [("GetVersion", {}), ("GetSceneList", {}), ("GetInputList", {})])
        except ObsError as e:
            return web.json_response({"error": app.t(e.key, **e.kw)}, status=400)
        return web.json_response({
            "ok": True, "version": ver.get("obsVersion"),
            "scenes": [x.get("sceneName") for x in reversed(scenes.get("scenes") or [])],
            "inputs": [x.get("inputName") for x in inputs.get("inputs") or []
                       if AUDIO_KINDS.search(str(x.get("inputKind") or x.get("unversionedInputKind") or ""))],
        })

    @routes.post("/api/cmds/run")
    async def cmd_run(request):
        body = await request.json()
        c = next((c for c in app.store.settings.get("cmds") or [] if c.get("id") == body.get("id")), None)
        if not c:
            return web.json_response({"error": "?"}, status=404)
        err = await app.run_cmd(c, c.get("phrase") or "")
        return web.json_response({"error": err}, status=400) if err else web.json_response({"ok": True})

    @routes.post("/api/shortcut")
    async def shortcut(_):
        if not Updater.supported():
            return web.json_response({"error": app.t("sc_fail", err="Windows")}, status=400)
        try:
            lnk = await asyncio.to_thread(make_shortcut)
        except Exception as e:
            return web.json_response({"error": app.t("sc_fail", err=str(e) or type(e).__name__)}, status=400)
        app.store.settings["shortcut"] = {"exe": str(Path(sys.executable).resolve()), "lnk": lnk}
        app.store.save()
        app.log("log_shortcut", {"path": lnk})
        return web.json_response({"ok": True, "path": lnk})

    @routes.post("/api/recap")
    async def recap(_):
        return web.json_response({"ok": True, **app.recap()})

    @routes.post("/api/chat/{platform}")
    async def chat_ctl(request):
        platform = request.match_info["platform"]
        if platform not in PLATFORMS:
            raise web.HTTPNotFound()
        body = await request.json()
        s, client = app.store.settings, app.chats[platform]
        if body.get("connect"):
            if platform == "kick":
                for k in ("kickChatroom", "kickCustomKey"):
                    if k in body:
                        s[k] = str(body[k]).strip()
                body["channel"] = re.sub(r"^(https?://)?(www\.)?kick\.com/", "", str(body.get("channel", "")).strip(),
                                         flags=re.I).split("/")[0].split("?")[0].lower()
            elif platform == "twitch":
                body["channel"] = twitch_channel(str(body.get("channel", "")))
            s[platform + "Channel"] = str(body.get("channel", "")).strip()
            if not s[platform + "Channel"]:
                return web.json_response({"error": app.t("e_nochannel")}, status=400)
            s[platform + "Auto"] = True
            client.connect()
        else:
            s[platform + "Auto"] = False
            client.disconnect()
        app.store.save()
        app.sync_list()
        app.broadcast_state()
        return web.json_response({"ok": True})

    @routes.post("/api/teach")
    async def teach(request):
        if not app.listener.running or app.store.settings.get("engine") != "vosk":
            return web.json_response({"error": app.t("teach_nolisten")}, status=400)
        app.teach_until = time.time() + 8
        return web.json_response({"ok": True})

    @routes.post("/api/vocab")
    async def vocab(request):
        """Words of the trigger phrases the speech model doesn't know (it can't write them out)."""
        lang = app.store.settings.get("speechLang") or "en"
        if app.store.settings.get("engine") != "vosk":
            return web.json_response({"missing": []})
        if not app.vocab_model or app.vocab_model[0] != lang:
            path = find_vosk_model(lang)
            if not path:
                return web.json_response({"missing": []})
            from vosk import Model, SetLogLevel
            SetLogLevel(-1)
            app.vocab_model = (lang, await asyncio.get_running_loop().run_in_executor(None, Model, str(path)))
        model = app.vocab_model[1]
        words = {w for p in (await request.json()).get("phrases", []) for w in gram_norm(str(p)).split()}
        return web.json_response({"missing": sorted(w for w in words if model.vosk_model_find_word(w) < 0)})

    @routes.post("/api/chat-test")
    async def chat_test(request):
        reason = app.on_chat("kick", "test", (await request.json()).get("msg", ""), {"mod"}, test=True)
        return web.json_response({"ok": reason is None, "reason": reason})

    @routes.post("/api/stats/reset")
    async def stats_reset(request):
        app.stats.reset((await request.json()).get("scope", "session"))
        app.broadcast_state()
        return web.json_response({"ok": True})

    @routes.post("/api/open")
    async def open_link(request):
        """Opens a release page in the real web browser (links can't leave the app window)."""
        url = str((await request.json()).get("url", ""))
        if url.startswith((f"https://github.com/{REPO}/", "https://anilmert0606.github.io/KickMemeScreen/")):
            webbrowser.open(url)
        return web.json_response({"ok": True})

    @routes.post("/api/kick/login")
    async def kick_login(_):
        url = app.points.login_url()
        webbrowser.open(url)
        return web.json_response({"url": url})

    @routes.get("/kick/auth")
    async def kick_auth(request):
        q = request.query
        try:
            if q.get("error"):
                raise RuntimeError(q["error"])
            await app.points.finish(q.get("state", ""), q.get("code", ""))
            ok, msg = True, app.t("pts_done")
        except Exception as e:
            ok, msg = False, str(e) or type(e).__name__
            app.log("log_pts_err", {"err": msg})
        app.broadcast_state()
        page = (f'<!doctype html><meta charset="utf-8"><title>KickMemeScreen</title><body style="font:18px system-ui;background:#0b0c0f;'
                f'color:#eee;display:grid;place-items:center;height:90vh;text-align:center"><div><h2>{"✓" if ok else "✕"} KickMemeScreen</h2>'
                f'<p>{html_escape(msg)}</p></div>')
        return web.Response(text=page, content_type="text/html")

    @routes.post("/api/kick/logout")
    async def kick_logout(_):
        await app.points.logout()
        app.store.save()
        app.broadcast_state()
        return web.json_response({"ok": True})

    @routes.post("/api/update/check")
    async def update_check(_):
        """The "Check now" button in Settings."""
        try:
            latest = await app.check_update_once()
        except Exception as e:
            return web.json_response({"error": str(e) or type(e).__name__}, status=502)
        return web.json_response({"current": VERSION, "latest": latest, "update": (app.update or {}).get("version")})

    @routes.post("/api/update/install")
    async def update_install(_):
        if not Updater.supported() or not app.update:
            return web.json_response({"ok": False})
        asyncio.ensure_future(app.updater.install())
        return web.json_response({"ok": True})

    @routes.post("/api/pack/export")
    async def pack_export(request):
        body = await request.json() if request.can_read_body else {}
        ids = body.get("ids")
        memes = [m for m in app.store.memes if not ids or m["id"] in ids]
        dest = downloads_dir() / f"KickMemeScreen-memes-{time.strftime('%Y%m%d-%H%M')}{PACK_EXT}"
        try:
            n = await asyncio.to_thread(export_pack, memes, dest)
        except PackError as e:
            dest.unlink(missing_ok=True)
            return web.json_response({"error": app.t(str(e))}, status=400)
        app.log("log_pack_out", {"path": str(dest)})
        reveal_file(dest)
        return web.json_response({"ok": True, "path": str(dest), "count": n})

    @routes.post("/api/pack/import")
    async def pack_import(request):
        reader = await request.multipart()
        tmp = None
        async for part in reader:
            if part.name == "file":
                tmp = DATA / f"pack-{uuid.uuid4().hex}.zip"
                with open(tmp, "wb") as f:
                    while chunk := await part.read_chunk(1 << 16):
                        f.write(chunk)
        if not tmp:
            return web.json_response({"error": app.t("e_nofile")}, status=400)
        try:
            added, skipped = await asyncio.to_thread(import_pack, app.store, tmp)
        except PackError as e:
            return web.json_response({"error": app.t(str(e))}, status=400)
        finally:
            tmp.unlink(missing_ok=True)
        app.log("log_pack_in", {"n": added, "skip": skipped})
        app.memes_changed()
        return web.json_response({"ok": True, "added": added, "skipped": skipped})

    @routes.post("/api/pack/starter")
    async def pack_starter(_):
        try:
            added, skipped = await asyncio.to_thread(import_pack, app.store, PACKS_DIR / "starter")
        except PackError as e:
            return web.json_response({"error": app.t(str(e))}, status=400)
        app.memes_changed()
        return web.json_response({"ok": True, "added": added, "skipped": skipped})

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
                    remove_file(MEMES_DIR / prev["file"])
                app.store.memes.remove(prev)
            app.store.memes.append(m)
            n += 1
        app.memes_changed()
        return web.json_response({"ok": True, "count": n})

    wa = web.Application(client_max_size=1024 ** 3, middlewares=[json_errors])
    wa.add_routes(routes)
    wa.router.add_static("/static", web_dir)
    wa.router.add_static("/memes", MEMES_DIR)    # supports Range requests, so videos can seek
    if PACKS_DIR.is_dir():
        wa.router.add_static("/packs", PACKS_DIR)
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
    for p, client in app.chats.items():
        if app.store.settings.get(p + "Auto") and app.store.settings.get(p + "Channel"):
            client.connect()
    if not args.no_browser:
        asyncio.ensure_future(auto_shortcut(app))
    if app.store.settings.get("listOptIn"):
        app.loop.call_later(20, app.sync_list)   # keeps the channel on the list (it drops off after 30 days unused)
    app.hotkeys.apply()
    asyncio.ensure_future(app.check_updates())
    asyncio.ensure_future(retry_deletes())
    try:
        clean_memes_dir(app.store)
    except Exception:
        pass
    if args.browser:
        webbrowser.open(f"http://localhost:{PORT}")
    await asyncio.Event().wait()


QUIT_TEXT = {
    "en": "Close KickMemeScreen? Memes stop appearing on stream until you open it again.",
    "tr": "KickMemeScreen kapatılsın mı? Tekrar açana kadar yayında meme çıkmaz.",
    "es": "¿Cerrar KickMemeScreen? Los memes dejan de salir en el directo hasta que lo vuelvas a abrir.",
    "pt": "Fechar o KickMemeScreen? Os memes param de aparecer na live até você abrir de novo.",
}


# The program's own window needs Microsoft's WebView2 (built into Windows 11, missing on some
# Windows 10 PCs). When it is missing the app installs it by itself, once, and meanwhile the
# panel is shown in the web browser. WINDOW tells the panel what is going on.
WINDOW = {"state": None, "err": ""}     # state: None | installing | failed | opened
WEBVIEW2_URL = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"   # Microsoft's Evergreen bootstrapper


def webview2_version():
    """The installed WebView2 Runtime version (Windows), or None."""
    if sys.platform != "win32":
        return "n/a"
    import winreg
    key = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for root, path in ((winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\{key}"),
                       (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\{key}"),
                       (winreg.HKEY_CURRENT_USER, rf"SOFTWARE\{key}")):
        try:
            with winreg.OpenKey(root, path) as k:
                v = str(winreg.QueryValueEx(k, "pv")[0])
                if v and v != "0.0.0.0":
                    return v
        except OSError:
            pass
    return None


PREPARING_TEXT = {
    "en": "KickMemeScreen is getting ready for its first start (about a minute).\n\nIt is installing Microsoft's free WebView2 component, which Windows needs for the app window. The app opens by itself when it's done.",
    "tr": "KickMemeScreen ilk açılış için hazırlanıyor (yaklaşık 1 dakika).\n\nProgram penceresi için Windows'un ihtiyaç duyduğu, Microsoft'un ücretsiz WebView2 bileşeni kuruluyor. Bitince program kendiliğinden açılacak.",
    "es": "KickMemeScreen se está preparando para su primer inicio (alrededor de un minuto).\n\nEstá instalando el componente gratuito WebView2 de Microsoft, que Windows necesita para la ventana de la app. La app se abrirá sola al terminar.",
    "pt": "O KickMemeScreen está se preparando para o primeiro início (cerca de um minuto).\n\nEstá instalando o componente gratuito WebView2 da Microsoft, que o Windows precisa para a janela do app. O app abre sozinho quando terminar.",
}


def preparing_box(lang):
    """A small Windows message box shown while WebView2 is installed. Returns a function that closes it."""
    if sys.platform != "win32":
        return lambda: None
    import ctypes
    title = f"{APP_NAME} {VERSION}"
    text = PREPARING_TEXT.get(lang, PREPARING_TEXT["en"])
    threading.Thread(target=lambda: ctypes.windll.user32.MessageBoxW(0, text, title, 0x40 | 0x40000), daemon=True).start()

    def close():
        for _ in range(20):
            hwnd = ctypes.windll.user32.FindWindowW(None, title)
            if hwnd:
                ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)    # WM_CLOSE
                return
            time.sleep(0.1)
    return close


def ui_lang():
    try:
        return json.loads(SETTINGS_FILE.read_text("utf-8"))["settings"].get("uiLang") or "en"
    except Exception:
        return "en"


def set_window(ready, state, err=""):
    WINDOW.update(state=state, err=err)
    app = ready.get("app")
    if app is not None and app.loop is not None:
        app.call(app.emit, {"type": "window", "window": dict(WINDOW)})


def install_webview2():
    """Downloads Microsoft's WebView2 installer, checks that Microsoft signed it and runs it
    silently (per user, no admin needed). Returns an error text, or None when it worked."""
    if os.environ.get("KMS_WEBVIEW2_TEST"):            # build tests: pretend the install worked
        time.sleep(3)
        return None
    exe = Path(tempfile.gettempdir()) / f"MicrosoftEdgeWebview2Setup-{os.getpid()}.exe"
    no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        req = Request(WEBVIEW2_URL, headers={"User-Agent": f"{APP_NAME}/{VERSION}"})
        with urlopen(req, timeout=60) as r, open(exe, "wb") as f:
            shutil.copyfileobj(r, f)
        ps = ("$s = Get-AuthenticodeSignature -LiteralPath $env:KMS_FILE; "
              "Write-Output ($s.Status.ToString() + '|' + $s.SignerCertificate.Subject)")
        env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}   # a PowerShell 7 path breaks 5.1
        env["KMS_FILE"] = str(exe)
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps],
                           capture_output=True, text=True, timeout=60, creationflags=no_window, env=env)
        out = r.stdout.strip()
        if not out.startswith("Valid|") or "O=Microsoft Corporation" not in out:
            return f"the installer is not signed by Microsoft ({(out or r.stderr.strip())[:160]})"
        subprocess.run([str(exe), "/silent", "/install"], timeout=900, creationflags=no_window)
        for _ in range(15):
            if webview2_version():
                return None
            time.sleep(1)
        return "WebView2 was not installed"
    except Exception as e:
        return str(e) or type(e).__name__
    finally:
        try:
            exe.unlink(missing_ok=True)
        except OSError:
            pass


def unblock_own_files():
    """A zip downloaded from the internet and unpacked with Windows Explorer marks every file inside
    as "from the internet" (a Zone.Identifier stream). .NET then refuses to load the window's DLLs
    ("Failed to resolve Python.Runtime.Loader.Initialize"). Remove that mark from the program's own
    DLLs, like Properties → Unblock does."""
    if not (FROZEN and sys.platform == "win32"):
        return
    n = 0
    for root, _, files in ([] if os.environ.get("KMS_KEEP_MARKS") else os.walk(RES_DIR)):   # build test
        for f in files:
            if f.lower().endswith(".dll"):
                try:
                    os.remove(os.path.join(root, f) + ":Zone.Identifier")
                    n += 1
                except OSError:
                    pass
    if n:
        print(f"Unblocked {n} files downloaded from the internet.")
    # If a mark can't be removed (some folders, some unzip tools), .NET still loads the DLLs when
    # KickMemeScreen.exe.config allows it. The build ships this file; older copies get it here.
    cfg = Path(sys.executable + ".config")
    if not cfg.exists():
        try:
            cfg.write_text(EXE_CONFIG, encoding="utf-8")
        except OSError:
            pass


EXE_CONFIG = ('<?xml version="1.0" encoding="utf-8"?>\n<configuration>\n  <runtime>\n'
              '    <loadFromRemoteSources enabled="true"/>\n  </runtime>\n</configuration>\n')


def load_dotnet():
    """The window needs .NET Framework (pythonnet). pywebview, when that fails, tries .NET Core
    instead, which then fails with a misleading "System.Windows.Forms not found"; so try
    .NET Framework first here and keep its real error for the message."""
    if sys.platform != "win32":
        return None
    import pythonnet
    try:
        pythonnet.load("netfx")
        return None
    except Exception as e:
        print(f".NET Framework could not load: {e!r}")
        pythonnet._RUNTIME = None       # let pywebview try its other way
        return str(e) or type(e).__name__


async def latest_release():
    """The latest release from GitHub's API. GitHub allows only 60 API calls an hour per internet address,
    and many people share one address (mobile data, some home internet), so when the API says no,
    the release page's redirect (github.com/.../releases/latest → .../tag/v1.2.3) tells the version too."""
    head = {"User-Agent": f"{APP_NAME}/{VERSION}"}
    async with ClientSession(timeout=ClientTimeout(total=15), trust_env=True, headers=head) as http:
        err = None
        try:
            async with http.get(f"https://api.github.com/repos/{REPO}/releases/latest",
                                headers={"Accept": "application/vnd.github+json"}) as r:
                if r.status == 200:
                    return await r.json()
                err = f"HTTP {r.status}"
        except Exception as e:
            err = str(e) or type(e).__name__
        try:
            async with http.get(f"https://github.com/{REPO}/releases/latest", allow_redirects=False) as r:
                m = re.search(r"/releases/tag/(v?[\d.]+)$", r.headers.get("Location", ""))
        except Exception:
            m = None
        if not m:
            raise RuntimeError(err)
        tag = m.group(1)
        dl = f"https://github.com/{REPO}/releases/download/{tag}/"
        return {"tag_name": tag, "html_url": f"https://github.com/{REPO}/releases/tag/{tag}",
                "assets": [{"name": n, "browser_download_url": dl + n} for n in ("KickMemeScreen-Windows.zip", "SHA256SUMS.txt")]}


OBS_ACTIONS = ("scene", "mute", "unmute", "muteToggle", "recStart", "recStop")


class ObsError(Exception):
    def __init__(self, key, **kw):
        super().__init__(key)
        self.key, self.kw = key, kw


def obs_request(c):
    """A voice command as an OBS WebSocket (v5) request."""
    a, target = c.get("action"), c.get("target") or ""
    if a in ("recStart", "recStop"):
        return ("StartRecord" if a == "recStart" else "StopRecord"), {}
    if not target:
        raise ObsError("obs_e_target")
    if a == "scene":
        return "SetCurrentProgramScene", {"sceneName": target}
    if a == "muteToggle":
        return "ToggleInputMute", {"inputName": target}
    return "SetInputMute", {"inputName": target, "inputMuted": a == "mute"}


async def obs_call(settings, requests):
    """Connects to OBS's own WebSocket server (Tools → WebSocket Server Settings, OBS 28 or later),
    sends the requests and returns their answers. One short connection each time: nothing stays open."""
    port = settings.get("obsPort") or 4455
    async with ClientSession(timeout=ClientTimeout(total=10)) as http:
        try:
            ws = await http.ws_connect(f"ws://127.0.0.1:{port}", protocols=("obswebsocket.json",), timeout=5)
        except Exception:
            raise ObsError("obs_e_conn", port=port)
        async with ws:
            try:
                hello = await ws.receive_json(timeout=5)
            except Exception:
                raise ObsError("obs_e_conn", port=port)
            ident = {"rpcVersion": 1, "eventSubscriptions": 0}
            auth = (hello.get("d") or {}).get("authentication")
            if auth:
                pw = settings.get("obsPassword") or ""
                if not pw:
                    raise ObsError("obs_e_needpass")
                secret = base64.b64encode(hashlib.sha256((pw + auth["salt"]).encode()).digest()).decode()
                ident["authentication"] = base64.b64encode(hashlib.sha256((secret + auth["challenge"]).encode()).digest()).decode()
            await ws.send_json({"op": 1, "d": ident})
            msg = await ws.receive(timeout=5)
            if msg.type != WSMsgType.TEXT:
                raise ObsError("obs_e_pass" if ws.close_code == 4009 or auth else "obs_e_conn", port=port)
            out = []
            for i, (rtype, data) in enumerate(requests):
                await ws.send_json({"op": 6, "d": {"requestType": rtype, "requestId": str(i), "requestData": data or {}}})
                while True:
                    r = await ws.receive_json(timeout=5)
                    if r.get("op") == 7 and (r.get("d") or {}).get("requestId") == str(i):
                        break
                st = r["d"].get("requestStatus") or {}
                if not st.get("result"):
                    raise ObsError("obs_e_req", err=st.get("comment") or f"code {st.get('code')}")
                out.append(r["d"].get("responseData") or {})
            return out


AUDIO_KINDS = re.compile(r"wasapi|pulse|alsa|coreaudio|jack|audio|sndio|oss_input", re.I)


PENDING_DELETE = set()


def remove_file(path):
    """Deletes a meme's old file. On Windows a file can't be deleted while it is still being sent
    (a video the panel or OBS has open): then it is deleted a little later instead of the save failing."""
    try:
        Path(path).unlink(missing_ok=True)
    except OSError:
        PENDING_DELETE.add(Path(path))


async def retry_deletes():
    while True:
        await asyncio.sleep(30)
        for p in list(PENDING_DELETE):
            try:
                p.unlink(missing_ok=True)
                PENDING_DELETE.discard(p)
            except OSError:
                pass


def clean_memes_dir(store):
    """Leftovers of the app's own files that nothing uses any more (an upload cut off, an old file
    that couldn't be deleted before the app closed)."""
    used = {m.get(k) for m in store.memes for k in ("file", "sound")}
    used |= {a.get(k) for a in (store.settings.get("alerts") or {}).values() if isinstance(a, dict) for k in ("file", "sound")}
    own = re.compile(r"^(upload-[0-9a-f]{32}|[0-9a-f]{32}-\d+(-sfx)?|alert-(follow|sub|gift|raid)-\d+(-sfx)?)\.\w{1,8}$")
    for f in MEMES_DIR.glob("*"):
        if f.is_file() and f.name not in used and own.match(f.name) and time.time() - f.stat().st_mtime > 600:
            remove_file(f)


@web.middleware
async def json_errors(request, handler):
    """An unexpected error in /api/ answers with its message as JSON (the panel shows it), not an HTML page."""
    try:
        return await handler(request)
    except web.HTTPException:
        raise
    except Exception as e:
        if not request.path.startswith("/api/"):
            raise
        import traceback
        traceback.print_exc()
        return web.json_response({"error": f"{type(e).__name__}: {e}"[:300]}, status=500)


def alert_timing(x, kind=None):
    """How long an alert stays on screen and, for a video or sound, which part plays.
    duration 0 means: a video or sound plays to its end (images and text use 5 seconds)."""
    def num(v, hi):
        try:
            v = float(v)
        except (TypeError, ValueError):
            return 0.0
        return round(max(0.0, min(hi, v)), 1) if v == v else 0.0
    d, start, end = num(x.get("duration", 0), 60), num(x.get("start", 0), 3600), num(x.get("end", 0), 3600)
    if end and end <= start:
        end = 0.0
    if kind is None:            # what gets saved
        return {"duration": d, "start": start, "end": end}
    if kind in ("video", "audio"):
        return {"duration": d, "start": start, "end": end}
    return {"duration": d or 5, "start": 0, "end": 0}


def alert_look(x):
    """An alert's own entrance, exit, spot on screen, size and size mode (like a meme's own look)."""
    out = {}
    if x.get("animation") in ANIMATIONS:
        out["animation"] = x["animation"]
    if x.get("exitAnimation") in EXIT_ANIMATIONS:
        out["exitAnimation"] = x["exitAnimation"]
    if x.get("position") == "custom":
        try:
            out.update(position="custom", posX=max(0.0, min(100.0, float(x.get("posX", 50)))),
                       posY=max(0.0, min(100.0, float(x.get("posY", 50)))))
        except (TypeError, ValueError):
            pass
    if x.get("fill") in ("fit", "cover"):
        out["fill"] = x["fill"]
    try:
        size = int(float(x.get("size") or 0))
    except (TypeError, ValueError):
        size = 0
    if size > 0:
        out["size"] = max(10, min(100, size))
    return out


def make_shortcut():
    """Puts a KickMemeScreen shortcut on the desktop (or points the existing one at this copy).
    Returns the shortcut's path. The desktop folder is asked from Windows, so a desktop moved
    to OneDrive works too."""
    ps = ("$l = Join-Path ([Environment]::GetFolderPath('Desktop')) 'KickMemeScreen.lnk'; "
          "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($l); $s.TargetPath = $env:KMS_EXE; "
          "$s.WorkingDirectory = $env:KMS_DIR; $s.IconLocation = $env:KMS_EXE + ',0'; "
          "$s.Description = 'KickMemeScreen'; $s.Save(); Write-Output $l")
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    env.update(KMS_EXE=str(Path(sys.executable).resolve()), KMS_DIR=str(APP_DIR.resolve()))
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       capture_output=True, text=True, timeout=60, env=env,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    lines = (r.stdout or "").strip().splitlines()
    if r.returncode or not lines or not Path(lines[-1]).exists():
        raise RuntimeError((r.stderr or "").strip().splitlines()[-1][:200] if (r.stderr or "").strip() else "PowerShell")
    return lines[-1]


async def auto_shortcut(app):
    """The first time this program starts, it puts a shortcut on the desktop. When it is started from
    another folder later (a new version unpacked elsewhere), the shortcut is pointed at it, unless
    the streamer deleted it: then it stays deleted."""
    if not Updater.supported():
        return
    s, exe = app.store.settings, str(Path(sys.executable).resolve())
    rec = s.get("shortcut") if isinstance(s.get("shortcut"), dict) else {}
    if rec.get("exe") == exe:
        return
    if rec and not Path(str(rec.get("lnk") or "")).exists():
        s["shortcut"] = {**rec, "exe": exe}
        app.store.save()
        return
    try:
        lnk = await asyncio.to_thread(make_shortcut)
    except Exception as e:
        print(f"Could not make the desktop shortcut: {e!r}")
        return
    s["shortcut"] = {"exe": exe, "lnk": lnk}
    app.store.save()
    app.log("log_shortcut", {"path": lnk})


def replace_older_instance(url):
    """When another copy is already running and it is an older version (for example one left running
    in the background before an update was unpacked over it), close it so this version takes over.
    Returns True when the port is free again."""
    if sys.platform != "win32":
        return False
    try:
        with urlopen(f"{url}/api/state", timeout=5) as r:
            other = json.load(r).get("version") or "0"
    except Exception:
        return False
    if other == VERSION:
        return False
    no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, timeout=15,
                             creationflags=no_window).stdout
        pids = {ln.split()[-1] for ln in out.splitlines()
                if f"127.0.0.1:{PORT} " in ln and "LISTEN" in ln.upper() and ln.split()[-1].isdigit()}
        for pid in pids - {str(os.getpid())}:
            info = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True,
                                  text=True, timeout=15, creationflags=no_window).stdout
            if "kickmemescreen" in info.lower():         # only ever close KickMemeScreen itself
                print(f"Closing an older KickMemeScreen ({other}, process {pid}) that was still running.")
                subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True, timeout=15, creationflags=no_window)
    except Exception as e:
        print(f"Could not close the older copy: {e!r}")
        return False
    for _ in range(40):                                   # wait until the port is free
        try:
            with urlopen(f"{url}/api/state", timeout=1):
                pass
        except Exception:
            return True
        time.sleep(0.25)
    return False


def start_server(args, ready):
    """Runs the server in a background thread and waits until it is up (or found busy)."""
    t = threading.Thread(target=lambda: asyncio.run(main(args, ready)), daemon=True)
    ready["thread"] = t
    t.start()
    if not ready["event"].wait(30):
        raise RuntimeError("server did not start")


def run_window(args, ready):
    """Desktop mode: the panel opens in the program's own window (Windows' WebView2), not in
    a web browser. The server is already running in the background (start_server)."""

    unblock_own_files()
    # meme sounds in the app's preview play without a click first
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--autoplay-policy=no-user-gesture-required"
    netfx_err = load_dotnet()
    try:
        open_window()
    except Exception as e:
        if netfx_err:
            raise RuntimeError(f".NET Framework: {netfx_err} ({e})") from e
        raise
    app = ready.get("app")
    if app is not None:
        app.listener.stop()
        app.hotkeys.stop()


def open_window():
    import webview

    if os.environ.get("KMS_WINDOW_FAIL"):               # build tests: act as if the window can't open
        raise RuntimeError("window test failure")
    lang = ui_lang()
    webview.create_window(APP_NAME, f"http://localhost:{PORT}/?app", width=1320, height=860, min_size=(980, 640),
                          background_color="#0b0c0f", confirm_close=True, text_select=True)
    icon = RES_DIR / "web" / "icon.png"
    webview.start(private_mode=False, storage_path=str(DATA / "webview"),
                  localization={"global.quitConfirmation": QUIT_TEXT.get(lang, QUIT_TEXT["en"])},
                  icon=str(icon) if icon.exists() else None)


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
    assert (PACKS_DIR / "starter" / "pack.json").exists(), "missing the starter pack"
    print("starter pack ok")
    assert norm("O KÜFÜRÜ duydum!") == "o kufuru duydum" and matches("bu arada o kufur duydum", "o kufuru duydum", 0.75)
    assert parse_hotkey("Ctrl+Shift+1") == (0x6, 0x31) and parse_hotkey("F9") == (0, 0x78) and parse_hotkey("Ctrl+?") is None
    assert youtube_target("https://www.youtube.com/@LofiGirl/streams") == ("channel", "@LofiGirl")
    assert youtube_target("https://youtu.be/jfKfPfyJRdk") == ("video", "jfKfPfyJRdk")
    assert twitch_channel("https://www.twitch.tv/SomeOne?x=1") == "someone"
    print("chat & shortcuts ok")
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
    p.add_argument("--chat-debug", action="store_true", help="print every chat message (testing)")
    p.add_argument("--version", action="version", version=f"{APP_NAME} {VERSION}")
    a = p.parse_args()
    if a.selftest:
        selftest()
        sys.exit(0)
    if not a.no_browser and not a.browser:
        ready = {"event": threading.Event()}
        try:
            start_server(a, ready)
        except Exception as e:
            print(f"Server could not start ({e!r})")
            hard_exit(1)
        url = f"http://localhost:{PORT}"
        if ready.get("busy") and replace_older_instance(url):
            ready = {"event": threading.Event()}
            try:
                start_server(a, ready)
            except Exception as e:
                print(f"Server could not start ({e!r})")
                hard_exit(1)
        if ready.get("busy"):                           # already running: just show it
            try:
                with urlopen(f"{url}/api/state", timeout=5) as r:
                    if json.load(r).get("window", {}).get("state") == "installing":
                        hard_exit(0)                     # the first start is still getting ready; it opens by itself
            except Exception:
                pass
            if webview2_version():
                try:
                    run_window(a, ready)
                    hard_exit(0)
                except Exception:
                    pass
            webbrowser.open(url)
            hard_exit(0)
        if not webview2_version() or os.environ.get("KMS_WEBVIEW2_TEST"):
            # no WebView2 yet: install it by itself (a small message says what's going on), then open the window
            print("WebView2 is missing; installing it.")
            set_window(ready, "installing")
            close_box = preparing_box(ui_lang())
            err = install_webview2()
            close_box()
            if err:
                print(f"WebView2 install failed: {err}")
        if webview2_version():
            try:
                run_window(a, ready)
                hard_exit(0)
            except Exception as e:  # the window can't open: keep the panel in the web browser
                import traceback
                print(f"Window could not open ({e!r}); using the web browser instead.")
                traceback.print_exc()
                set_window(ready, "failed", str(e) or type(e).__name__)
        else:
            set_window(ready, "failed", "WebView2")
        webbrowser.open(url)
        try:
            ready["thread"].join()      # keep the server running; it ends when the program is closed
        except KeyboardInterrupt:
            pass
        hard_exit(0)
    try:
        asyncio.run(main(a))
    except KeyboardInterrupt:
        pass
