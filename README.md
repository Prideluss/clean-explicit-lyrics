# Clean Lyrics

A local tool that mutes just the explicit words or whole lines you choose in a song — the singer keeps singing everything else, and the instrumental plays underneath. No accounts, no uploads: everything runs on your own PC.

## What it does

1. Drop in an audio file (or paste a YouTube link).
2. Vocals and instrumental are separated locally (Ultimate Vocal Remover).
3. Lyrics are transcribed word-by-word with timestamps (Whisper).
4. Click individual words (or whole lines) to mute just those spots.
5. Optional one-click helpers: profanity quick-mute, your own saved word/phrase list, theme flags for review (sexual / drugs / alcohol / violence / shirk / insult), and a waveform painter for anything transcription missed.
6. Export a cleaned MP3 (with optional cover art embedded) or WAV. Projects auto-save so you can reopen a song anytime.

## Requirements (Windows first)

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

Made for halal listening — and for anyone else who’d rather skip the explicit bits.

## Privacy & safety

- 100% local: audio, projects, word lists, and cover art stay in this folder on your PC. Nothing is uploaded anywhere.
- There are **no API keys** in this project (no OpenAI/OpenRouter/Anthropic keys are needed or stored).
- `.gitignore` excludes all personal data (projects, stems, uploads, outputs, covers, logs, `mylists.json`, `.env`). Never commit those folders.
- The server binds only to `127.0.0.1` (your PC), not the network.

## Responsible use

This software contains no music and distributes none. It only processes files you supply on your own machine. You are responsible for ensuring you have the rights to any audio you process and for complying with the terms of services (e.g. YouTube) of any sources you use. Spotify links cannot be downloaded directly; use a local file or the YouTube version of a track.

## Credits

Built on open-source tools: Ultimate Vocal Remover, faster-whisper (Whisper), yt-dlp, Flask, NumPy/SciPy, soundfile, ffmpeg. See `LICENSE` for this project's terms; dependencies remain under their own licences.

## Status

Phase 2 build: Windows installer (`Install.bat`), first-run setup banner and model-download messages. Still to come: packaged `.exe` installer, Mac/Linux support. Feedback via GitHub Issues is welcome.

## Screenshots

![First-run page](docs/screenshots/01-first-run.png)

*First-run page: drop in a song (or paste a YouTube link), pick the transcription model, and process it. The editor then shows word-by-word lyrics you can click to mute, a waveform painter, quick-mute helpers, and export.*

![Editor with waveform painter](docs/screenshots/02-editor.png)

*Editor: word-by-word lyrics (click to mute), waveform painter with zoom, quick-mute helpers, cover-art attach, and export.*
