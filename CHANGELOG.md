# Changelog

## 1.3.1
- Clearer OBS setup page: "Way 1 · Recommended" (one click) and "Way 2 · Only if Way 1 doesn't work" (by hand, folded away), so nobody adds the screen twice.
- After the one-click setup, the page says it's done and which scene it went into.
- A warning when the meme screen is open in more than one place (memes would show twice).

## 1.3.0
- **One-click update.** When a new version is out, click the notice in the sidebar: the app downloads it, checks its SHA-256 checksum, installs it and opens again. Your memes and settings stay.
- **Add to OBS automatically.** One button adds the meme screen to your current OBS scene, sized to your canvas and on top (OBS 28+, through OBS's built-in WebSocket server).
- **Meme queue.** Memes that come at the same time now show one after another instead of on top of each other. You can switch back to "all at once" in Settings.
- **Meme packs.** Export all your memes (pictures, videos and sounds) as one `.kmspack` file and import packs from friends. Memes you already have are skipped.
- **Example meme.** New users can add a ready-made meme to try the app right away: say "he dayı" or type `!dayı`.
- **Spanish and Portuguese.** The app is now in English, Turkish, Spanish and Portuguese.
- **Report a problem.** A button that opens a GitHub bug report with your version and log filled in.
- New website: https://anilmert0606.github.io/KickMemeScreen/

## 1.2.0
- **Twitch and YouTube chat.** Viewers can trigger memes with `!commands` from Kick, Twitch and YouTube chat, also all at once. For YouTube, paste your channel once and the app joins the chat whenever you go live.
- **Keyboard shortcuts.** Give a meme a shortcut such as `Ctrl+Shift+1` or `F9`. It works even while a game has focus (Windows).
- **Sound effects.** Add a sound that plays together with a meme, with its own volume.
- **Drag to place.** Drag the meme on a preview of your stream to set where it appears. Memes always stay fully on screen.
- **More animations.** 9 entrance and 8 exit animations. Each meme can have its own animations and spot.
- **Stream stats.** The most triggered memes and most active viewers, for this stream or all time, with a summary you can copy.
- **Update notice.** The app tells you when a new version is out (you can turn this off).
- Clearer "Choose photo / Choose video" buttons, and you can paste an image with Ctrl+V.
- License: GPL-3.0 with additional terms (keep the credit, use another name for modified versions). See NOTICE.md.

## 1.1.0
- The app opens in its own window. No web browser needed.
- Clearer live view: “you said this → this meme appeared”.
- New logo and example memes.

## 1.0.0
- First release: voice triggers (Vosk, Whisper), Kick chat commands, OBS overlay.
