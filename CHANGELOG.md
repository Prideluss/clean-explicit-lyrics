# Changelog

All notable changes to Clean Explicit Lyrics are recorded here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] — 2027-01-01

First public release (Windows-first).

### Added
- Word-by-word lyric muting: click individual words or whole lines; mutes start 0.25s early so lead-in syllables can't leak through, instrumental plays underneath.
- Vocal separation via Ultimate Vocal Remover (auto-detected) and Whisper transcription with word timestamps (`medium.en` default; `small.en`/`large-v3` selectable).
- Transcription recovery pass for merged/repeated hooks and a de-loop guard for synth intros.
- ⚡ Quick-mute profanity (built-in list + your list + phrases) with undo.
- Personal word lists: exact words, prefixes, and multi-word phrases; `+list` saves and mutes everywhere, `✓ listed` prevents duplicates, Apply-my-list button, drag/shift-click phrase selection.
- Theme flags for review (never auto-muted): shirk, sexual, alcohol, drugs, violence, insult — stem + phrase + context matching.
- Waveform painter with zoom (slider/buttons/wheel-at-cursor) and pan for ad-libs and missed words.
- Cover-art attach, embedded into exported MP3s; auto-saved projects with a collapsed, searchable library.
- Spacebar play/pause; follow-scroll that yields to manual scrolling with a jump-back button.
- File upload or YouTube link input (Deno challenge solver + browser-cookie fallback for YouTube bot/age checks).
- Windows installer flow (`Install.bat`/`start.bat`), first-run setup banner, and honest model-download progress messages.
- Packaged `.exe` installer drafts (PyInstaller + Inno Setup) — experimental, see Known limitations.

### Known limitations
- Packaged `.exe`: GPU transcription needs bundled CUDA libraries (not yet included) — use `Install.bat` until then.
- Windows only for now; Mac/Linux later.
- Transcription is imperfect on very dense/reverbed vocals — the waveform painter covers gaps.
