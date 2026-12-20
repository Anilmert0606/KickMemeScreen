<div align="center">

<img src="docs/icon.png" width="96" alt="KickMemeScreen icon">

# KickMemeScreen

**Say it on stream, and the meme pops up.**<br>
A free Windows app that shows memes in OBS when you say a phrase, when viewers type a command, or when they spend Kick channel points.

[![Download](https://img.shields.io/github/v/release/Anilmert0606/KickMemeScreen?label=Download%20for%20Windows&style=for-the-badge&color=c6ff3d&labelColor=0b0c0f)](https://github.com/Anilmert0606/KickMemeScreen/releases/latest)

[![Scanned on VirusTotal](https://img.shields.io/badge/VirusTotal-scanned%20every%20release-394EFF?style=for-the-badge&logo=virustotal&logoColor=white&labelColor=0b0c0f)](https://github.com/Anilmert0606/KickMemeScreen/releases/latest#verify-it)
[![Built by GitHub Actions](https://img.shields.io/badge/built%20by-GitHub%20Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white&labelColor=0b0c0f)](https://github.com/Anilmert0606/KickMemeScreen/actions/workflows/build.yml)
[![Signed provenance](https://img.shields.io/badge/build-signed%20provenance-c6ff3d?style=for-the-badge&logo=sigstore&logoColor=white&labelColor=0b0c0f)](#is-it-safe)

[![Build](https://img.shields.io/github/actions/workflow/status/Anilmert0606/KickMemeScreen/build.yml?label=build&labelColor=0b0c0f)](https://github.com/Anilmert0606/KickMemeScreen/actions/workflows/build.yml)
[![Downloads](https://img.shields.io/github/downloads/Anilmert0606/KickMemeScreen/total?labelColor=0b0c0f&color=ff4d8d)](https://github.com/Anilmert0606/KickMemeScreen/releases)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-c6ff3d?labelColor=0b0c0f)](#license)
![Offline speech](https://img.shields.io/badge/speech-100%25%20offline-c6ff3d?labelColor=0b0c0f)

**English** · [Türkçe](#türkçe) · 🌐 [Website](https://anilmert0606.github.io/KickMemeScreen/)

<img src="docs/demo.gif" alt="Demo: you say “I heard that” and the meme pops up in OBS; a viewer types !tea and the tea meme slides in" width="100%">

</div>

## Features

- 🎙️ **Voice triggers.** Say a phrase and its meme pops up. Speech recognition runs offline on your PC, in 18 languages.
- 💬 **Chat commands.** Viewers type `!bruh` in Kick, Twitch or YouTube chat. No login needed.
- ⭐ **Kick channel points.** Give a meme a price; viewers buy it with points. Spam limits are built in.
- 🔔 **Alerts.** Follows, subs, gifted subs and raids show your own picture, video or sound with your own text.
- 🎮 **Voice commands for OBS.** “Jarvis, game mode” switches the scene. You can also mute a source or start recording.
- 🎯 **Drag to place.** Set each meme's spot, size and entrance and exit effects on a live preview.
- ⌨️ **Shortcuts, queue, stats.** Hotkeys that work in game, memes that wait their turn, and the top memes and viewers of your stream.
- 🔄 **One-click updates.** Your memes and settings stay.

<table>
<tr><td><img src="docs/live.png" alt="Live page"></td><td><img src="docs/memes.png" alt="Your memes"></td></tr>
<tr><td><img src="docs/chat.png" alt="Chat and channel points"></td><td><img src="docs/alerts.png" alt="Alerts"></td></tr>
<tr><td><img src="docs/voice.png" alt="Voice commands for OBS"></td><td><img src="docs/settings.png" alt="On-screen look"></td></tr>
</table>

## Get started

1. Download **`KickMemeScreen-Windows.zip`** from [**Releases**](https://github.com/Anilmert0606/KickMemeScreen/releases/latest), unzip it and run **`KickMemeScreen.exe`**. Nothing to install.
2. In OBS, add a **Browser** source with the address `http://localhost:8765/screen` (the app's **OBS** page shows it with pictures).
3. Click **New meme**, add a picture or video, and type its phrase or `!command`.
4. Click the mic and say it. 🎉

<details>
<summary><b>Run from source (Windows, macOS, Linux)</b></summary>

```bash
git clone https://github.com/Anilmert0606/KickMemeScreen
cd KickMemeScreen
python -m pip install -r requirements.txt   # Python 3.10+
python app.py
```
On Linux, install PortAudio first: `sudo apt install libportaudio2`.
</details>

## Is it safe?

- 📖 **Open source.** The whole app is [`app.py`](app.py) and the files in [`web/`](web/).
- 🏗️ **Built by GitHub.** Releases are built by a [public workflow](.github/workflows/build.yml) and carry a signed build attestation: `gh attestation verify KickMemeScreen-Windows.zip --repo Anilmert0606/KickMemeScreen`
- 🛡️ **VirusTotal and SHA-256.** Every release links its VirusTotal reports and lists its checksum.
- 🔒 **Local.** The app listens only on `127.0.0.1`, and your voice never leaves your PC.

> Windows may say *“Windows protected your PC”* because the app isn't code-signed yet. Click **More info → Run anyway**.

### Code signing policy

We have applied to the [SignPath Foundation](https://signpath.org) for free code signing. Until that is approved, releases are not code-signed (see the warning note above).

- **Committers and reviewers:** [Anilmert0606](https://github.com/Anilmert0606)
- **Approvers:** [Anilmert0606](https://github.com/Anilmert0606)
- Release files are built only by the public [build workflow](.github/workflows/build.yml) from this repository's source code.

**Privacy:** This program does not send any information to other networked systems unless the person using it asks for it. It only goes online to read the chats you connect, to download a speech model once, to check GitHub for a new version (you can turn this off), and to download an update when you click it. If a Kick alert is on, it sends your Kick channel's user id to our events server, which passes on Kick's follow, sub and gift events. If you connect Kick for channel points, the login is saved only on your PC and the events server only trades the login code. If you agree to be listed, it sends your channel name to the public list of streamers. Speech is processed on your PC and never uploaded.

## FAQ

**Memes don't show up in OBS.** Follow the pictures on the app's **OBS** page, and keep the Browser source at the top of the list.

**It doesn't catch my phrase.** Check **What it hears** on the Live page. Short, distinctive phrases work best. In **Settings → Speech recognition → Advanced** you can loosen the matching or switch to Whisper.

**I see the meme sound but not the video.** Some phone videos use HEVC (H.265). Convert the video to H.264 MP4 or WebM.

**Where is my data?** It's in the `data/` folder next to the app. Copy it to back up everything.

## Credits

[Vosk](https://alphacephei.com/vosk/) · [faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [aiohttp](https://github.com/aio-libs/aiohttp) · [sounddevice](https://github.com/spatialaudio/python-sounddevice) · Space Grotesk & JetBrains Mono fonts (SIL OFL).<br>
KickMemeScreen is an independent project and is **not affiliated with or endorsed by Kick, Twitch, YouTube or OBS**.

## License

Copyright © 2026 [Anilmert0606](https://github.com/Anilmert0606). KickMemeScreen is free and open source under the [GNU GPL v3](LICENSE), with [additional terms](NOTICE.md):

- ✅ You may use it on stream, study the code, change it and share your changes.
- 📌 Copies and modified versions must **keep the credit** to the original author and repository, stay open source under GPLv3, and say that they are modified.
- 🚫 You may not present it as your own work, or re-upload it under the **KickMemeScreen name or logo**.

Official downloads come only from this repository's [Releases](https://github.com/Anilmert0606/KickMemeScreen/releases). Each has a signed build attestation, so you can tell an official build from a copy.

---

<div align="center">

## Türkçe

</div>

**Yayında söyle, meme ekrana gelsin.** Bir cümle söylediğinde, izleyici komut yazdığında ya da Kick kanal puanı harcadığında memeyi OBS'te gösteren ücretsiz bir Windows programı.

<img src="docs/demo-tr.gif" alt="Demo: “He dayı” dersin, meme OBS'te çıkar; izleyici !çay yazar, çay memesi gelir" width="100%">

### Özellikler
- 🎙️ **Sesle tetikleme.** Cümleyi söyle, meme gelsin. Ses tanıma bilgisayarında, internetsiz çalışır; 18 dil.
- 💬 **Sohbet komutları.** İzleyiciler Kick, Twitch veya YouTube sohbetine `!bruh` yazar. Giriş gerekmez.
- ⭐ **Kick kanal puanı.** Memeye fiyat ver, izleyiciler puanla alsın. Spam sınırları hazır.
- 🔔 **Bildirimler.** Takip, abone, hediye abonelik ve baskında kendi resmin, videon ya da sesin, kendi yazınla çıkar.
- 🎮 **OBS için sesli komutlar.** “Jarvis, oyun modu” dersin, sahne değişir. Ses kaynağını kapatıp kayıt da başlatabilirsin.
- 🎯 **Sürükle bırak.** Her memenin yerini, boyutunu ve giriş-çıkış efektini canlı önizlemede ayarla.
- ⌨️ **Kısayol, kuyruk, istatistik.** Oyundayken çalışan kısayollar, sırayla gelen memeler, yayının en çok çıkan memeleri ve izleyicileri.
- 🔄 **Tek tıkla güncelleme.** Memelerin ve ayarların kalır.

<table>
<tr><td><img src="docs/live-tr.png" alt="Canlı"></td><td><img src="docs/memes-tr.png" alt="Memeler"></td></tr>
<tr><td><img src="docs/chat-tr.png" alt="Sohbet ve kanal puanı"></td><td><img src="docs/alerts-tr.png" alt="Bildirimler"></td></tr>
<tr><td><img src="docs/voice-tr.png" alt="OBS için sesli komutlar"></td><td><img src="docs/settings-tr.png" alt="Ekrandaki görünüm"></td></tr>
</table>

### Kurulum
1. [**Releases**](https://github.com/Anilmert0606/KickMemeScreen/releases/latest) sayfasından **`KickMemeScreen-Windows.zip`** dosyasını indir, klasöre çıkar ve **`KickMemeScreen.exe`**'yi aç. Kurulum yok.
2. OBS'te **Tarayıcı** kaynağı ekle, adres: `http://localhost:8765/screen` (programdaki **OBS** sayfası resimle gösterir).
3. **Yeni meme**'ye tıkla, resim veya video ekle, cümlesini ya da `!komut`unu yaz.
4. Mikrofona tıkla ve söyle. 🎉

### Güvenli mi?
- 📖 **Açık kaynak.** Kodun tamamı bu repoda.
- 🏗️ **GitHub derliyor.** Sürümler [herkese açık bir iş akışıyla](.github/workflows/build.yml) GitHub sunucularında derlenir ve imzalı derleme kanıtı taşır.
- 🛡️ **VirusTotal ve SHA-256.** Her sürüm sayfasında VirusTotal raporları ve dosya özeti var.
- 🔒 **Yerel.** Program sadece `127.0.0.1`'de çalışır, sesin bilgisayarından çıkmaz. Kick girişi sadece kanal puanı için gerekir ve sadece senin bilgisayarında saklanır.

> Windows *“Bilgisayarınız korundu”* diyebilir; program henüz kod imzalı değil. **Ek bilgi → Yine de çalıştır**'a tıkla.

KickMemeScreen bağımsız bir projedir. **Kick, Twitch, YouTube veya OBS ile bağlantısı yoktur.**

### Lisans
Telif © 2026 [Anilmert0606](https://github.com/Anilmert0606). KickMemeScreen, [GNU GPL v3](LICENSE) ve [ek şartlarla](NOTICE.md) açık kaynaktır:
- ✅ Yayında kullanabilir, kodu inceleyebilir, değiştirebilir ve paylaşabilirsin.
- 📌 Kopyalar ve değiştirilmiş sürümler **orijinal yazara ve repoya verilen krediyi korumak**, GPLv3 ile açık kaynak kalmak ve değiştirildiğini belirtmek zorundadır.
- 🚫 Programı kendi eserin gibi gösteremez, **KickMemeScreen adı veya logosuyla** yeniden yayınlayamazsın.

Resmi indirmeler sadece bu reponun [Releases](https://github.com/Anilmert0606/KickMemeScreen/releases) sayfasındadır. Her birinde imzalı derleme kanıtı var, böylece resmi sürüm kopyasından ayırt edilebilir.
