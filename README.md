# Clean Explicit Lyrics

**Mute just the explicit words or whole lines in a song — the singer keeps singing everything else, and the instrumental plays underneath.** You choose every word. Made for halal listening — and for anyone else who'd rather skip the explicit bits.

![Editor: explicit words crossed out and muted, with INSULT theme flags on each line](docs/screenshots/04-editor-explicit.png)

*Explicit words muted (crossed out) word-by-word — the rest of the line keeps singing, and the instrumental plays underneath. Theme badges (INSULT here) flag lines for your review.*

100% local · No accounts · No uploads · No API keys — everything runs on your own PC.

## ✨ Features

| Area | What you get |
|---|---|
| **Word-level muting** | Click any single word to mute just it (e.g. one swear inside an otherwise fine line), or ⛔ a whole line. Click again to undo. Mutes start 0.25s early so the first syllable (“fuh-…”) can't leak through. |
| **⚡ Quick-mute profanity** | One click auto-mutes built-in profanity **plus your own list** — then unmute mistakes by hand. |
| **📋 Your word & phrase lists** | Save your own words, prefixes (“stupi” → stupid/stupidity), and multi-word phrases. `+list` on any lyric saves *and* mutes it everywhere in the song; **✓ listed** prevents duplicates. **Apply my list** mutes only your list. Drag across lyrics (or shift-click) to select text as a phrase rule. |
| **🏷️ Theme flags (review only)** | Lines are badged 🟣 shirk · 🌸 sexual · 🟠 alcohol · 🟠 drugs · 🔴 violence · 🌸 insult using stem + phrase + context matching — so implied slang (“want to hit it”) flags correctly. Flags never auto-mute; you decide. |
| **🎨 Waveform painter** | Drag on the vocal waveform to paint a mute anywhere — for ad-libs, laughs, and words transcription missed. Zoom in (slider, +/−, or mouse-wheel at the cursor) and pan (Shift-drag / middle-drag) for frame-accurate edits. |
| **⌨️ Review-friendly playback** | **Spacebar** play/pause · follow-scroll that yields when you scroll away (with a “jump to playing line” button) · click timestamps to seek · now-playing word highlighting. |
| **🖼️ Cover art** | Attach a picture to a song; it's embedded into the exported MP3 (shows in Spotify desktop / local players) and thumbnailed in your library. |
| **💾 Saved projects** | Everything auto-saves as you edit. Reopen songs anytime from the collapsed, searchable library at the bottom of the page. |
| **🎙️ Transcription that copes with music** | `medium.en` default (small.en for fast drafts), no-conditioning pitfalls avoided, a recovery pass that re-hears merged/repeated hooks, and a de-loop guard for synth intros. First-run model download shows honest progress messages. |
| **📥 File or YouTube link** | Drop in MP3/WAV/FLAC/M4A/OGG, or paste a YouTube link (sign-in fallback handles YouTube's bot checks — see Troubleshooting below). |
| **⬇ Export** | Cleaned MP3 (320 kbps, cover art embedded when attached) or WAV. Long muted lines get a quiet reversed fill so there's no dead hole; single words are clean cuts over the beat. |
| **🔒 Private by design** | Runs only on your PC (`127.0.0.1`) — no account, no cloud. Your audio, projects, word lists, and covers never leave your computer. |

## 🔊 Hear the difference (synthetic demo)

*Original synthetic demo voice + generated beat — “stupid ass bitch” and “fucking” muted in the cleaned version. This is a made-for-this-repo demo clip, not commercial music:*

[![Watch the demo video](docs/demo/demo-poster.png)](https://github.com/Prideluss/clean-explicit-lyrics/releases/download/v0.1.0/demo-video.mp4)

▶️ [Watch the full demo video (31s)](https://github.com/Prideluss/clean-explicit-lyrics/releases/download/v0.1.0/demo-video.mp4)

▶️ [Play the **original** demo](https://github.com/Prideluss/clean-explicit-lyrics/releases/download/v0.1.0/demo-original.mp3) · ⬇️ [direct MP3](docs/demo/demo-original.mp3)

▶️ [Play the **cleaned** demo — explicit words muted, beat plays underneath](https://github.com/Prideluss/clean-explicit-lyrics/releases/download/v0.1.0/demo-cleaned.mp3) · ⬇️ [direct MP3](docs/demo/demo-cleaned.mp3)

## How it works

1. Drop in an audio file (or paste a YouTube link).
2. Vocals and instrumental are separated locally (Ultimate Vocal Remover, auto-detected).
3. Lyrics are transcribed word-by-word with timestamps (Whisper on your GPU/CPU).
4. Click words/lines to mute, quick-mute profanity, apply your lists, or paint on the waveform.
5. Preview the cleaned version in-page, then export MP3/WAV. Projects auto-save.

![First-run page](docs/screenshots/01-first-run.png)

*First-run page: load a song, pick the transcription model, process it — the setup banner flags any missing helper (UVR/ffmpeg/Deno) with plain-English fixes.*

## Requirements

- Windows 10/11 (64-bit); a recent NVIDIA GPU is recommended (CPU works, slower)
- Python 3.11+ — `Install.bat` finds it for you (install from python.org with “Add to PATH” ticked if missing)
- [Ultimate Vocal Remover 6](https://github.com/Anjok07/ultimatevocalremovergui) — auto-detected in the standard per-user install location, or set `UVR_CLI` to its `UVR_CLI.exe`. After installing, open UVR → Download Center → download an MDX-Net model.
- `ffmpeg` on PATH (or `ffmpeg.exe` in this folder) — needed for MP3 export
- `deno` on PATH — used by yt-dlp to solve YouTube playback challenges for some links (optional unless YouTube links fail)
- Internet on first transcription to download the Whisper model (~1.5 GB for `medium.en`). The app shows a progress message so you know it hasn’t frozen.

## Quick start (Windows)

1. Run **`Install.bat`** once. It creates `.venv`, installs `requirements.txt`, and checks ffmpeg/Deno/UVR, telling you plainly what’s missing and where to get it.
2. Run **`start.bat`** (it re-runs the installer if needed), then open http://127.0.0.1:5000
3. The page’s setup banner repeats any missing helper with fix instructions.

## Privacy & safety

- 100% local: audio, projects, word lists, and cover art stay in this folder on your PC. Nothing is uploaded anywhere.
- Your songs, projects, word lists, and covers are stored only in this folder on your PC — the app never uploads them anywhere. (If you fork or modify the code, keep your personal folders out of version control — see `.gitignore`.)
- The server binds only to `127.0.0.1` (your PC), not the network.

## Keyboard shortcuts

- **Space** — play/pause while reviewing (yields to typing boxes, dropdowns, and focused buttons)
- **Mouse-wheel on waveform** — zoom at cursor · **Shift-drag / middle-drag** — pan when zoomed
- **Click a timestamp** — seek there · **Shift-click a word** — extend phrase selection

## Troubleshooting

- **“Confirm you’re not a bot” / age-restricted YouTube links:** YouTube sometimes refuses downloads without a signed-in session. Fully close Chrome/Edge/Brave (and Firefox), sign in to YouTube in Firefox, close Firefox, then try the link again — or download the MP3 and upload the audio file. Fully closing the browser matters: cookie files can’t be read while it’s running.
- **First transcription seems stuck:** the first run downloads the Whisper model (~1.5 GB for `medium.en`). It now shows progress messages — give it a few minutes on a first run.
- **“Ultimate Vocal Remover not found”:** install UVR 6 (link under Requirements), open it once, and download an MDX-Net model in Download Center. Or set the `UVR_CLI` environment variable to your `UVR_CLI.exe`.
- **MP3 export fails / silent file:** make sure `ffmpeg` is on your PATH (or place `ffmpeg.exe` in this folder) — see Requirements. Re-run `Install.bat` to re-check.
- **Transcription misses words on dense/reverbed vocals:** try the other Whisper model in the dropdown, and use the waveform painter for any remaining spots — it was built exactly for audio transcription can’t hear cleanly.

## Responsible use

This software contains no music and distributes none. It only processes files you supply on your own machine. You are responsible for ensuring you have the rights to any audio you process and for complying with the terms of services (e.g. YouTube) of any sources you use. Spotify links cannot be downloaded directly; use a local file or the YouTube version of a track.

## Credits

Built on open-source tools: Ultimate Vocal Remover, faster-whisper (Whisper), yt-dlp, Flask, NumPy/SciPy, soundfile, ffmpeg. See `LICENSE` for this project's terms; dependencies remain under their own licences.

## Status

v0.1.0 — Windows-first. `Install.bat` flow + first-run setup banner and model-download messages. **Known:** the packaged `.exe` installer is experimental (its GPU transcription needs bundled CUDA libraries — see the build notes in `clean_lyrics.spec`); use `Install.bat` + `start.bat`. Mac/Linux later. Feedback via GitHub Issues is welcome. See [CHANGELOG](CHANGELOG.md) for released changes and [ROADMAP](ROADMAP.md) for what’s planned.

## Screenshots

*Editor detail (above): player, waveform painter with zoom, and word-by-word lyrics.*

*Editor: player, cover-art attach, waveform painter with zoom, quick-mute helpers, and export.*

![Player bar and waveform painter with mute bands](docs/screenshots/05-player-waveform.png)

*Player bar and waveform painter: quick-mute, apply-my-list, preview/export, zoom/pan — mute bands visible on the waveform.*

![Saved songs library, collapsed with filter and cover thumbnails](docs/screenshots/06-library.png)

*Saved projects: collapsed, searchable library with mute counts and cover thumbnails.*
