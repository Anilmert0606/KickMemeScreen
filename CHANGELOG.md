# Changelog

## 1.9.0
- **Better at hearing your trigger words (Vosk).** A second recogniser now listens only for your meme phrases and voice commands, so short or rare words it used to miss (“krom”, “kelle”) fire their meme. To keep it from making them up, each catch is checked again against what was really said: “kelime oyunu” doesn't fire “kelle”, and “Roma'ya gittik” doesn't fire “krom”.
- **Teach by voice.** In the meme editor, click **Teach by voice** and say the phrase: the way the app hears it is added as another trigger phrase. Handy for slang, names, swear words and English words.
- **“Wrong?” button.** Next to what it heard on the Live page: pick the meme it should have shown and those words fire it from now on.
- **Setup check on first start.** Three steps with a tick each: the microphone hears you, the screen is in OBS, your first meme fires. Open it again any time from Settings → Program.
- **Unknown word warning.** The editor and the wake word field tell you when the speech model doesn't know a word (it can't write it out), so you know to teach it.

## 1.8.2
- **Simpler layout.** The side menu has 6 parts instead of 9: Stats is now a tab in Memes, Voice commands a tab in OBS, and Settings has tabs (Look, Speech recognition, App, Log). Rarely changed speech settings are under Advanced, entrance and exit effects are short lists with a small preview, and an alert that is off shows only its title. Voice commands show their steps only when turned on, and once OBS is connected the setup step shrinks to one line.
- **Position and size preview fixed for videos.** The preview now shows the video itself instead of the app logo (in the meme editor, Settings and alerts).
- **Dragging works again.** Dragging the meme in the preview no longer selects text in the window, so it moves smoothly.

## 1.8.1
- **Channel points: no more spam.** After a meme is bought, its Kick reward rests for a while (nobody can spend points on it meanwhile), each viewer can buy a meme only once in a set time, and there is a limit per minute. A redemption over a limit is rejected, so the viewer gets the points back. All three are set on the channel points card.
- **Memes only with channel points (optional).** When turned on, chat commands no longer show memes; your own voice triggers and shortcuts still work.

## 1.8.0
- **Memes for Kick channel points.** Viewers can spend channel points to show a meme. On the Chat page, connect with Kick once (only needed for this feature) and turn it on; then give memes a price in their editor (Kick channel points). The app makes one Kick reward per meme, keeps its title and price up to date, and removes it when the meme is turned off, deleted or the price is cleared. A redeemed meme shows with the viewer's name; if it can't be shown, the redemption is rejected so the viewer gets the points back. Disconnecting removes the app's rewards from Kick. The Kick login is kept only on your PC (`data/kick-auth.json`); the events server only trades the login code, because it holds the app's Kick secret.

## 1.7.3
- **Keyboard shortcuts work again.** Pressing a shortcut showed no meme and could leave the panel stuck with the error “App.t() got multiple values for argument 'key'” (the log line for the shortcut broke). After that, changes such as clearing a shortcut didn't show up either. Fixed.
- **Giving a shortcut to another meme moves it** instead of saying it is already used: when you save, the meme that had it loses it.

## 1.7.2
- **Alerts can have a separate sound.** Don't like the sound of your alert video? Under the video, choose another sound (Separate sound): it plays instead, and the video plays muted. It has its own volume and stops when the alert leaves the screen. A photo or GIF can have a sound too; with no time set, the picture then stays until the sound is over.
- **Updates no longer get stuck on “Reconnecting…”.** To update, the app closes itself and the new version starts. On some PCs closing took very long or never finished (Windows waited on the window's parts), so the window stayed on “Reconnecting…” and the update never started. The app now closes at once, and the updater ends it by itself if it is still open after 20 seconds.

## 1.7.1
- **Voice commands work when the command also has the wake word in it.** If a command was typed as “Jarvis oyun modu”, it never fired, because the app looked for “Jarvis” a second time after the wake word. The wake word at the start of a command is now ignored.
- **A command's words are saved while you type**, so it works right away (before, only after clicking out of the box).
- **You can see it work.** When a voice command is recognised, its row and the “The app hears” line light up green. When the wake word is heard but no command matches, the Log says so, with what the app heard.
- **Voice commands understand you more easily.** Speech models often write a name like “Jarvis” differently (“carvis”, “cervis”, “jar vis”); the wake word now counts when it is that close. After the wake word, command words may have an ending (“mola ver” fires on “mola verelim”, “oyun modu” on “oyun moduna alalım”) or, in longer words, a letter misheard.
- **The window opens on more PCs.** On some PCs the app opened in the web browser with "Could not load file or assembly System.Windows.Forms". Windows had marked the app's files as downloaded from the internet, and .NET refused to load them. The app now ships a small `KickMemeScreen.exe.config` that lets .NET load them anyway (the in-app update adds it too).
## 1.7.0
- **Voice commands for OBS.** A new Voice commands page: say your wake word and then a command, for example “Jarvis, game mode”, and OBS switches to your game scene. Commands can also mute, unmute or toggle a sound source, and start or stop recording. You choose the wake word yourself (the page shows how the app hears you, so you can pick a word it understands), and commands only work right after it, so OBS never changes by accident while you talk. The words of a command don't also fire a meme.
- **OBS WebSocket only for those who want it.** Voice commands need OBS's own WebSocket server (OBS 28 or later). The page explains with pictures how to turn it on and, if OBS asks for one, where to copy the password; nobody else has to touch it. Your scenes and sound sources are read from OBS, so you pick them from a list, and each command has a Try button.

## 1.6.0
- **Kick follow alerts work again** (and subs and gifted subs are reliable). Kick stopped sending follows on the public chat connection, so the follow alert never fired. They now come through Kick's official API: Kick sends them to the KickMemeScreen events server (`server/events-worker`), which passes them to your app right away. Nothing to set up and no Kick login: connect your channel and turn the alert on. The follower's name is shown as before.

## 1.5.5
- **Saving or deleting a meme no longer fails until you restart.** On Windows a video can't be deleted while it is still being played (in the panel's preview or in OBS). Changing a meme's file or deleting the meme then failed, and kept failing until the app was closed. The old file is now deleted a little later instead, and the save works right away.
- Errors while saving now show their real message instead of "Unexpected token".

## 1.5.4
- **The update box shows up on more connections.** GitHub answers only 60 update questions an hour per internet address, and on mobile data and many home connections lots of people share one address, so the check could quietly fail. When that happens, the app now reads the version from the release page instead.

## 1.5.3
- **Fewer memes from words you didn't say.** Voice matching is much stricter about short words: "adam" no longer fires on "adım", "atam", "dam", "madam", "adamakıllı" or "bir ada mı". Short words (4 letters or less) must be heard exactly; longer words may still have a letter or two misheard, and word endings still count ("oyun" also fires on "oyuna").
- **Vosk's quick guesses must hold.** While you speak, Vosk guesses and often corrects itself a moment later. A meme now fires only when the word is still there in the next guess (a quarter of a second later), and words Vosk is unsure of in the final text no longer fire memes.
- **Whisper:** parts that are most likely noise, not speech, are skipped, so Whisper no longer makes up trigger words from background sound.

## 1.5.2
- **Updates show up sooner.** The app now looks for a new version every 30 minutes (it was every 6 hours), so the green "New version" box in the left menu appears even if the app stayed open.
- **Check now.** Settings → App has a "Check now" button and shows which version you have.

## 1.5.1
- **Alerts have their own file.** Instead of picking one of your memes, upload a photo, GIF, video or sound for each alert (follow, sub, gifted subs, raid), with its own volume. Alerts set up in 1.5.0 keep the meme they had, copied as their own file.
- **Alert look.** Each alert can have its own entrance and exit animation, its own spot on the screen (drag it on the small preview), its own size and size mode. Left on "Same as Settings", it looks like your memes. The alert text grows and shrinks with the size.
- **Alert timing.** Set how many seconds an alert stays on screen. For a video or sound, pick which part plays (start and end, with "Use current time" on a small player), or let it play to the end.

## 1.5.0
- **Alerts.** A new Alerts page: when someone follows, subscribes, gifts subs or raids (hosts on Kick), show the meme you picked with your own text, for example “{user} just followed!”. Each alert can be turned on separately and tried with the Test button. Works with Kick, Twitch and YouTube (follows come from Kick: Twitch and YouTube don't share them without signing in).
- **Desktop shortcut.** The app puts a KickMemeScreen shortcut on the desktop the first time it starts. If you delete it, it stays deleted; you can add it again in Settings.
- **OBS setup with pictures.** The OBS page now shows each step with a picture of the OBS window. The "Add to OBS automatically" button (OBS WebSocket) is gone: setting up the WebSocket password took longer than adding the source by hand.
- **Connect your chat on the first start.** Right after choosing the language, the app asks for your Kick, Twitch or YouTube channel, so chat commands and alerts work from the start. People updating who never connected a chat are asked once too; "Skip for now" keeps it voice only.
- **List of streamers (optional).** Once your chat is connected, a card in the top right asks whether you want your channel shown on the KickMemeScreen website, so others find your stream. Nothing is shared unless you say yes; only the platform and channel name are sent, and turning it off in Settings removes it.
- Channel fields now ask for the channel name; a link isn't needed.
- Meme editor: once you choose a photo, video or sound, the link field is hidden, so typing the meme's name there no longer replaces your file.

## 1.4.4
- Fixed: after unpacking an update over the app while an older copy was still running in the background (for example one that had fallen back to the web browser), the two versions got mixed: new memes didn't show in the list and memes couldn't be deleted until the app was restarted. Now the new version closes the older copy by itself and takes over.

## 1.4.3
- Fixed: the app window didn't open ("Failed to resolve Python.Runtime.Loader.Initialize") when the zip was unpacked with Windows Explorer. Windows marks downloaded files as "from the internet" and refused to load the window's parts; the app now unblocks its own files.
- **Hear the memes yourself.** The app plays meme sounds on your PC too, so you hear them while streaming (on by default; Settings → turn it off if viewers hear an echo).
- **Fill the screen.** Two new size modes, for all memes (Settings) or only some (meme editor → Look for this meme): *Fill, blurred sides* shows the whole meme as big as possible, with a blurred copy at the sides when it isn't the shape of the screen; *Fill, crop* covers the whole screen, and you drag it to choose which part stays visible.
- OBS one-click setup: a clearer message when OBS says the password is wrong, and the password field no longer gets filled in by the browser's password manager.

## 1.4.2
- **No more setup for the app window.** The app's own window needs Microsoft's free WebView2 component, which is missing on some Windows 10 PCs. The app now installs it by itself on the first start, once and without admin rights, after checking that Microsoft signed the installer. A small message says what's going on, and the app window opens by itself when it's done.
- If the app window still can't open, the panel stays usable in the browser and shows why, with a button to report it.

## 1.4.1
- Fixed: when the app's own window could not open, the panel opened in the web browser and the app then closed by itself ("Reconnecting…"). Now the app keeps running, and the reason the window failed is written to the log.

## 1.4.0
- **Stream preview and rehearsal mode.** The Live page shows what viewers see. Turn on rehearsal mode to try memes in the preview only: nothing goes on stream and nothing is counted in your stats.
- **Add many memes at once.** Pick or drop several files. Each becomes a meme, with a trigger phrase made from its file name.
- **Sound-only memes.** Upload an mp3, wav or ogg file and the meme just plays the sound, with nothing on screen. You can play only a part of it.
- **Block viewers.** Blocked viewers can't trigger memes from any chat. Add names in Chat → Rules, or click ⊘ next to a viewer in Stats.
- **End-of-stream card.** One click in Stats shows a card on stream with the top viewers and memes of this stream.
- Clearer OBS setup page: "Way 1 · Recommended" (one click) and "Way 2 · Only if Way 1 doesn't work" (by hand, folded away), so nobody adds the screen twice. After the one-click setup it says which scene it went into, and it warns when the meme screen is open in more than one place.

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
