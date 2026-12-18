<div align="center">

<img src="docs/icon.png" width="96" alt="KickMemeScreen icon">

# KickMemeScreen

**Say it on stream, and the meme pops up.**<br>
KickMemeScreen listens to your mic and shows the matching meme in OBS the moment you say a trigger phrase. Viewers can fire memes too, with chat commands like `!bruh` in **Kick, Twitch or YouTube** chat.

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

<img src="docs/examples.png" alt="Say “I heard that” and the I heard that meme pops up; viewers type !tea for the tea meme" width="100%">

</div>

---

## What it does

<img src="docs/live.png" alt="Live view: what it hears, highlighted trigger phrases, recent triggers" width="100%">

- 🎙️ **Voice triggers.** Say *"I heard that"* and the *I heard that* meme appears. Speech recognition runs **on your PC**, and your voice is never uploaded.
- 💬 **Chat commands on Kick, Twitch and YouTube.** Viewers type `!bruh` and the meme plays. Limit it to everyone, subs and VIPs, or mods, with a per-viewer cooldown. It only reads chat, so you don't log in. For YouTube, paste your channel once: it joins the chat by itself whenever you go live.
- ⌨️ **Keyboard shortcuts.** Give a meme a shortcut like `Ctrl+Shift+1` or `F9`. It works even while your game has focus (Windows).
- 🖼️ **Photos, GIFs and videos, plus sound effects.** Upload or paste a file, or use a link. Add an optional sound that plays with the meme. For long videos you can **play only a part** (for example 1:20 to 1:25).
- 🎯 **Drag it where you want it.** Drag the meme on a preview of your stream, pick its size, and choose from **9 entrance and 8 exit animations**. Each meme can also have its own spot and animations.
- 📊 **Stream stats.** See which memes fired most and which viewers triggered the most, for this stream or all time, and copy a summary to share.
- 🎬 **Made for OBS.** Add one Browser Source with a transparent background. You don't need a chroma key or window capture.
- 🌍 **18 speech languages.** English, Türkçe, Español, Deutsch, Français, Português, Italiano, Русский, Українська, Polski, Nederlands, العربية, فارسی, हिन्दी, 日本語, 한국어, 中文 and Tiếng Việt. The app itself is in **English, Türkçe, Español and Português**.
- ⚡ **Two engines.** **Vosk** is light and reacts while you're still talking. **Whisper** is more accurate and can run on an NVIDIA GPU.
- 🔔 **Alerts.** When someone follows, subscribes, gifts subs or raids, show your own photo, GIF, video or sound with your own text, like “{user} just followed!”. Works with Kick, Twitch and YouTube.
- 🖥️ **Desktop shortcut.** The app puts a shortcut on your desktop the first time it starts.
- 🧺 **Meme queue.** When several memes fire at once, they show one after another instead of piling up.
- 👀 **Preview and rehearsal.** The app shows what your viewers see. In rehearsal mode memes show only there, so you can test without going on stream.
- 🔊 **Sound-only memes.** Upload an mp3 or wav and it just plays the sound.
- ➕ **Add many at once.** Drop a folder's worth of files. Each becomes a meme named after its file.
- ⊘ **Block viewers** who spam commands, on every platform at once.
- 🏁 **End-of-stream card** with the top viewers and memes, shown on stream with one click.
- 📦 **Meme packs.** Export your memes as one `.kmspack` file and share it. Friends import it with one click.
- 🔄 **One-click updates.** When a new version is out, click the notice. The app downloads it, checks the checksum and restarts. It never updates without your click.
- 🐞 **Report a problem** opens a GitHub issue with your version and log filled in.

<table>
<tr><th>Your memes</th><th>Add or edit a meme</th></tr>
<tr><td><img src="docs/memes.png" alt="Meme library"></td><td><img src="docs/editor.png" alt="Meme editor: shortcut, sound effect and its own look"></td></tr>
<tr><th>Drag to place, entrance and exit animations</th><th>Stream stats</th></tr>
<tr><td><img src="docs/settings.png" alt="On-screen look settings with drag-to-place preview"></td><td><img src="docs/stats.png" alt="Stats: most triggered memes and most active viewers"></td></tr>
<tr><th colspan="2">Kick, Twitch and YouTube chat</th></tr>
<tr><td colspan="2"><img src="docs/chat.png" alt="Chat connections for Kick, Twitch and YouTube"></td></tr>
</table>

## How it works

<img src="docs/flow.png" alt="1. You say “Don't even try” 2. KickMemeScreen hears it and finds the meme 3. The meme pops up in OBS" width="100%">

```mermaid
flowchart LR
    Mic[🎙️ Your mic] --> STT["Speech-to-text<br/>Vosk / Whisper<br/>(offline, on your PC)"]
    Chat[💬 Kick · Twitch · YouTube<br/>!commands] --> App
    Keys[⌨️ Shortcuts] --> App
    STT -- "“I heard that”" --> App[KickMemeScreen]
    App -- matching meme --> Screen["localhost:8765/screen<br/>(OBS Browser Source)"]
    Screen --> Stream[📺 Your stream]
    Panel[⚙️ App window<br/>memes & settings] <--> App
```

## Get started (Windows)

1. Download **`KickMemeScreen-Windows.zip`** from [**Releases**](https://github.com/Anilmert0606/KickMemeScreen/releases/latest).
2. Unzip it anywhere, for example to `Documents\KickMemeScreen`, and run **`KickMemeScreen.exe`**. It opens in its own window, with no browser and nothing to install.
3. Pick your language, click **New meme**, add an image or video, and type the phrases that should trigger it.
4. Add it to **OBS** (the app's **OBS setup** page shows every step with pictures): go to **Sources → + → Browser**, untick *Local file*, and enter:
   ```
   http://localhost:8765/screen
   ```
   Set the width and height to your canvas size (for example 1920 × 1080). To hear video memes in OBS, tick **Control audio via OBS**.
5. Click the mic and say your phrase. 🎉

> Keep KickMemeScreen open while you stream. Minimised is fine. It listens to your mic by itself.<br>
> Turkish and English speech models are included. Other languages download once (about 40–90 MB) when you first pick them.

<details>
<summary><b>Whisper on an NVIDIA GPU</b></summary>

Choose **Whisper** and set the device to **GPU (CUDA)** in Settings. The GPU needs CUDA 12 and cuDNN 9 installed. If they're missing, the app falls back to CPU by itself. On CPU, the `base` or `small` models are a good balance.
</details>

<details>
<summary><b>Run from source (Windows, macOS, Linux)</b></summary>

```bash
git clone https://github.com/Anilmert0606/KickMemeScreen
cd KickMemeScreen
python -m pip install -r requirements.txt   # Python 3.10+
python app.py
```
On Linux, install PortAudio first: `sudo apt install libportaudio2`. If no window toolkit is available, the panel opens in your web browser instead (`--browser` forces this). Speech models download into `data/models/` on first use.
</details>

## Is it safe?

New `.exe` files from the internet deserve suspicion, so here is how you can check this one yourself instead of trusting me:

| | |
|---|---|
| 📖 **Open source** | Every line is in this repo. The whole app is [`app.py`](app.py) and two HTML files in [`web/`](web/). |
| 🏗️ **Built by GitHub, not on my PC** | Release files are built by [this public workflow](.github/workflows/build.yml) on GitHub's servers. Every run and its full log are in the [Actions tab](https://github.com/Anilmert0606/KickMemeScreen/actions). |
| 🔏 **Signed build provenance** | Each release zip has a [GitHub artifact attestation](https://docs.github.com/en/actions/security-for-github-actions/using-artifact-attestations) linking it to the exact commit and workflow run. To check it: `gh attestation verify KickMemeScreen-Windows.zip --repo Anilmert0606/KickMemeScreen` |
| #️⃣ **SHA-256 checksums** | Each release lists the zip's hash and includes `SHA256SUMS.txt`. In PowerShell, compare it with `Get-FileHash KickMemeScreen-Windows.zip`. |
| 🛡️ **VirusTotal** | Every release is uploaded to VirusTotal automatically and its notes link to the reports (see *Verify it* on the [latest release](https://github.com/Anilmert0606/KickMemeScreen/releases/latest)). You can also upload the zip yourself at [virustotal.com](https://www.virustotal.com). |
| 🎙️ **Voice commands for OBS** | Say your own wake word and a command (“Jarvis, game mode”) to switch scenes, mute or unmute a sound source, or start and stop recording. Uses OBS's built-in WebSocket server (OBS 28+); the Voice commands page shows how to turn it on. Optional. |
| 🔒 **Local only** | The server listens on `127.0.0.1`, so other devices can't reach it. Speech never leaves your PC. The only network requests are reading the chats you connect (Kick, Twitch, YouTube), downloading speech models once (from alphacephei.com or huggingface.co), a version check on GitHub that you can turn off, Kick follow, sub and gift alerts (while one of them is on, the app tells our events server which Kick channel to listen to; see `server/events-worker`), and, only if you say yes to it, adding your channel name to the public list of streamers (see `server/list-worker.js`). |

> **About warnings.** Windows SmartScreen may show *"Windows protected your PC"* because the app is new and not code-signed (a certificate costs hundreds of dollars a year). Click **More info → Run anyway**. Apps packaged with PyInstaller sometimes get 1–3 generic detections on VirusTotal from heuristic engines. These are known false positives. If you'd rather not run the `.exe`, [run it from source](#get-started-windows) with Python.

### Code signing policy

We have applied to the [SignPath Foundation](https://signpath.org) for free code signing. Until that is approved, releases are not code-signed (see the warning note above).

- **Committers and reviewers:** [Anilmert0606](https://github.com/Anilmert0606)
- **Approvers:** [Anilmert0606](https://github.com/Anilmert0606)
- Release files are built only by the public [build workflow](.github/workflows/build.yml) from this repository's source code.

**Privacy:** This program does not send any information to other networked systems unless the person using it asks for it: reading the chats you connect (Kick, Twitch, YouTube), downloading speech models once, a version check on GitHub that you can turn off in Settings, downloading an update when you click it, the Kick channel's user id to our events server while a Kick follow, sub or gift alert is on (Kick only sends these through its official API, so the server receives them from Kick and passes them on), and, only if you agree to be listed, your channel name (platform and name, nothing else) for the public list of streamers on the website. Speech is processed on your PC and never uploaded.

## FAQ

**The meme sound plays, but I can't see the picture.** Some phone videos use HEVC (H.265), which OBS's browser can't decode. Convert the video to H.264 MP4 or WebM.

**It doesn't catch my phrase.** In Settings, set **Matching** to *Loose*, or switch to **Whisper**. Short and distinctive phrases work best. Check **What it hears** on the Live page to see what the recogniser understood.

**Does it work with Twitch or YouTube?** Yes. Voice triggers work with any platform, because they use your mic and OBS. Chat commands work in Kick, Twitch and YouTube chat. You can connect several at once.

**Memes don't show up in OBS.** Open the app's **OBS setup** page and follow the pictures. Add the Browser Source only once, and keep it at the top of the Sources list.

**Alerts don't show up.** Alerts arrive through the chat connection: connect your channel on the **Chat** page and turn the alert on in **Alerts**. Twitch and YouTube don't share follows without signing in, so follow alerts come from Kick.

**How do I share my memes?** On the **Memes** page click **Export pack**. The `.kmspack` file lands in your Downloads folder. Your friend clicks **Import pack**.

**YouTube says I'm not live.** Paste your channel link (`youtube.com/@yourname`). While you're offline, the app checks every minute and joins the chat as soon as your stream starts. You can also paste the link of the stream itself.

**A shortcut doesn't work.** Another program may already use that key combination, and the app will tell you so. Pick a different one. Shortcuts work on Windows.

**Where is my data?** It's in the `data/` folder next to the app. To move or back up everything, copy that folder.

## Credits

[Vosk](https://alphacephei.com/vosk/) · [faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [aiohttp](https://github.com/aio-libs/aiohttp) · [sounddevice](https://github.com/spatialaudio/python-sounddevice) · Space Grotesk & JetBrains Mono fonts (SIL OFL).<br>
KickMemeScreen is an independent project and is **not affiliated with or endorsed by Kick, Twitch or YouTube**.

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

**Yayında söyle, meme ekrana gelsin.** KickMemeScreen mikrofonunu dinler. Ayarladığın bir cümleyi söylediğinde, ona bağlı meme anında OBS'te çıkar. İzleyiciler de **Kick, Twitch veya YouTube** sohbetine `!bruh` gibi komutlar yazarak meme gösterebilir.

<img src="docs/demo-tr.gif" alt="Demo: “He dayı” dersin, meme OBS'te çıkar; izleyici !çay yazar, çay memesi gelir" width="100%">

<img src="docs/examples-tr.png" alt="Cümleyi söyle, meme ekrana gelsin" width="100%">

<img src="docs/live-tr.png" alt="Türkçe arayüz" width="100%">

### Özellikler
- 🎙️ **Sesle tetikleme.** *"He dayı"* dediğinde ilgili meme gelir. Ses tanıma **senin bilgisayarında** çalışır, sesin internete gönderilmez.
- 💬 **Kick, Twitch ve YouTube sohbet komutları.** Kimin tetikleyebileceğini seçebilirsin (herkes, abone ve VIP'ler ya da moderatörler). İzleyici başına bekleme süresi var. Giriş yapman gerekmez. YouTube'da kanalını bir kez yapıştırman yeterli; yayına girince sohbete kendiliğinden bağlanır.
- ⌨️ **Kısayol tuşları.** Bir memeye `Ctrl+Shift+1` veya `F9` gibi bir kısayol ver. Oyun açıkken de çalışır (Windows).
- 🖼️ **Fotoğraf, GIF, video ve ses efekti.** Dosya yükle, yapıştır ya da link ver. İstersen memeyle birlikte çalacak bir ses efekti ekle. Uzun bir videonun **sadece bir kısmını** (örneğin 1:20–1:25) oynatabilirsin.
- 🎯 **Sürükle bırak konum.** Memeyi yayın önizlemesinde istediğin yere sürükle, boyutunu seç. **9 giriş ve 8 çıkış efekti** var. Her memeye ayrı konum ve efekt de verebilirsin.
- 📊 **Yayın istatistikleri.** Hangi memenin en çok çıktığını, en çok tetikleyen izleyicileri gör, özeti kopyalayıp paylaş.
- 🎬 **OBS'e tek Tarayıcı Kaynağı** olarak eklenir. Arka planı şeffaftır, yeşil perde gerekmez.
- 🌍 **18 dilde ses tanıma.** Ses tanıma için iki motor var: hızlı **Vosk** ve daha isabetli **Whisper**.
- 🔔 **Bildirimler.** Biri takip ettiğinde, abone olduğunda, abonelik hediye ettiğinde ya da baskın yaptığında yüklediğin fotoğraf, GIF, video ya da ses kendi yazınla çıkar (örneğin “{user} takip etti!”). Kick, Twitch ve YouTube'da çalışır.
- 🖥️ **Masaüstü kısayolu.** Program ilk açılışta masaüstüne kısayol koyar.
- 🧺 **Meme kuyruğu.** Aynı anda birkaç meme gelirse üst üste binmez, sırayla çıkar.
- 👀 **Önizleme ve prova modu.** Program, izleyicilerin ne gördüğünü gösterir. Prova modunda memeler sadece orada çıkar; yayına gitmeden deneyebilirsin.
- 🔊 **Sadece sesli memeler.** mp3 ya da wav yükle, ekrana bir şey gelmeden sadece ses çalsın.
- ➕ **Toplu ekleme.** Birden çok dosyayı bırak; her biri dosya adıyla meme olur.
- ⊘ **İzleyici engelleme.** Komut spamlayanları tüm platformlarda tek seferde engelle.
- 🏁 **Yayın sonu kartı.** En çok meme atanları ve en çok çıkan memeleri tek tıkla yayında göster.
- 📦 **Meme paketleri.** Memelerini tek bir `.kmspack` dosyası olarak dışa aktar, arkadaşına gönder; o da tek tıkla içe aktarsın.
- 🔄 **Tek tıkla güncelleme.** Yeni sürüm çıkınca bildirime tıkla; program indirir, doğrular ve yeniden açılır. Sen tıklamadan güncellemez.
- 🐞 **Sorun bildir** butonu sürümün ve günlüğün doldurulmuş bir GitHub kaydı açar.
- 🌐 **Arayüz dilleri:** Türkçe, İngilizce, İspanyolca ve Portekizce. Tanıtım sitesi: https://anilmert0606.github.io/KickMemeScreen/

<img src="docs/flow-tr.png" alt="1. “He dayı” dersin 2. KickMemeScreen duyar ve memeyi bulur 3. Meme OBS'te yayına gelir" width="100%">

<img src="docs/stats-tr.png" alt="Yayın istatistikleri" width="100%">

### Kurulum
1. [**Releases**](https://github.com/Anilmert0606/KickMemeScreen/releases/latest) sayfasından **`KickMemeScreen-Windows.zip`** dosyasını indir.
2. Zip'i bir klasöre çıkar ve **`KickMemeScreen.exe`** dosyasını çalıştır. Program kendi penceresinde açılır; tarayıcı gerekmez, kurulum yok.
3. Dili seç. **Yeni meme**'ye tıkla, resim veya video ekle ve tetikleyici cümleleri yaz.
4. **OBS**'e ekle (programdaki **OBS kurulumu** sayfası her adımı resimle gösterir): **Kaynaklar → + → Tarayıcı** yolunu izle. *Yerel dosya* seçeneğini kapat ve adres olarak `http://localhost:8765/screen` yaz. Boyutu yayın çözünürlüğüne göre ayarla (örneğin 1920 × 1080).
5. Mikrofona tıkla ve cümleni söyle. 🎉

> Yayın boyunca KickMemeScreen'i açık tut, küçültebilirsin. Mikrofonu program kendisi dinler. Türkçe ve İngilizce ses modelleri programla birlikte gelir.

### Virüs var mı?
Kendin kontrol edebilirsin:
- **Açık kaynak.** Kodun tamamı bu repoda.
- **GitHub derliyor.** `.exe` benim bilgisayarımda değil, GitHub'ın sunucularında [herkese açık bir iş akışıyla](.github/workflows/build.yml) derleniyor. Her derlemenin kaydı [Actions](https://github.com/Anilmert0606/KickMemeScreen/actions) sekmesinde.
- **İmzalı kaynak kanıtı.** `gh attestation verify KickMemeScreen-Windows.zip --repo Anilmert0606/KickMemeScreen` komutu, dosyanın bu repodan derlendiğini doğrular.
- **SHA-256.** Her sürüm sayfasında dosyanın özeti var. PowerShell'de `Get-FileHash KickMemeScreen-Windows.zip` ile karşılaştırabilirsin.
- **VirusTotal.** Her sürüm VirusTotal'a otomatik yüklenir. Rapor linkleri [son sürümün](https://github.com/Anilmert0606/KickMemeScreen/releases/latest) sayfasında, *Verify it* bölümünde.
- **Sadece bu bilgisayarda.** Sunucu yalnızca `127.0.0.1` adresinde çalışır, ses dışarı çıkmaz. İnternete sadece bağladığın sohbetleri okumak, ses modelini bir kez indirmek, (kapatılabilen) sürüm kontrolü ve sadece sen kabul edersen kanal adını yayıncılar listesine eklemek için çıkar.

> Windows *"Bilgisayarınız korundu"* uyarısı verebilir. Bunun nedeni programın yeni olması ve ücretli bir kod imzasının olmaması. **Ek bilgi → Yine de çalıştır** ile açabilirsin. PyInstaller ile paketlenen programlarda birkaç antivirüs motoru yanlış alarm verebilir. İstersen programı Python ile kaynaktan da çalıştırabilirsin.

**Kod imzalama.** Ücretsiz kod imzası için [SignPath Foundation](https://signpath.org)'a başvurduk. Onaylanana kadar sürümler imzasız. Program, kullanıcı istemedikçe hiçbir bilgiyi dışarı göndermez (bağladığın sohbetleri okumak, ses modelini bir kez indirmek, kapatılabilen sürüm kontrolü ve kabul edersen kanal adının yayıncılar listesine eklenmesi dışında).

KickMemeScreen bağımsız bir projedir. **Kick, Twitch veya YouTube ile bir bağlantısı yoktur.**

### Lisans
Telif © 2026 [Anilmert0606](https://github.com/Anilmert0606). KickMemeScreen, [GNU GPL v3](LICENSE) ve [ek şartlarla](NOTICE.md) açık kaynaktır:
- ✅ Yayında kullanabilir, kodu inceleyebilir, değiştirebilir ve paylaşabilirsin.
- 📌 Kopyalar ve değiştirilmiş sürümler **orijinal yazara ve repoya verilen krediyi korumak**, GPLv3 ile açık kaynak kalmak ve değiştirildiğini belirtmek zorundadır.
- 🚫 Programı kendi eserin gibi gösteremez, **KickMemeScreen adı veya logosuyla** yeniden yayınlayamazsın.

Resmi indirmeler sadece bu reponun [Releases](https://github.com/Anilmert0606/KickMemeScreen/releases) sayfasındadır. Her birinde imzalı derleme kanıtı var, böylece resmi sürüm kopyasından ayırt edilebilir.
