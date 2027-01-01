# Release checklist — Clean Lyrics v0.1.0 (Phase 3, repo-ready)

Status: **NOT published.** No GitHub repository has been created or pushed.
This checklist is the last gate before any public release. Work through it
with the maintainer present and check each box explicitly.

## Contents (must be the ONLY files)

- [ ] `app.py`, `index.html` — code (genericised, no personal paths/keys)
- [ ] `Install.bat`, `start.bat`, `build-installer.bat` — Windows flow
- [ ] `clean_lyrics.spec`, `installer.iss` — packaged-installer drafts
      (EXPERIMENTAL: .exe serves UI/setup but GPU transcription crashes
      without bundled CUDA DLLs — see spec header. Install.bat is supported.)
- [ ] `requirements.txt`, `mylists.example.json`
- [ ] `README.md`, `LICENSE`, `.gitignore`
- [ ] `docs/screenshots/01-first-run.png` — dummy-song screenshot only

Forbidden (must be absent and gitignored): `projects/`, `stems/`,
`uploads/`, `outputs/`, `covers/`, `test/`, `mylists.json`, `*.log`,
`.venv/`, `.env`, `__pycache__/`.

## Pre-publish checks

- [ ] Secret scan clean (keys/tokens/personal paths) — re-run on final folder
- [ ] Stranger-test passed from a fresh folder following only the README
- [ ] No screenshots showing the maintainer's real library/word list
- [ ] README requirements/links verified (UVR, ffmpeg, Deno, Python)
- [ ] LICENSE confirmed (MIT draft — maintainer to approve)
- [ ] Branding confirmed (currently discreet "Clean Lyrics" + halal subtitle;
      renaming later is text-only and always possible)

## Publishing steps (only on explicit maintainer approval)

1. Create a **private** GitHub repository (2FA enabled on the account).
2. `git init` INSIDE the release folder only; add, commit, push to private.
3. Re-audit the pushed tree + git history (nothing personal, no large files).
4. Tag `v0.1.0` with these notes: Windows installer flow, medium.en default,
   recovery/de-loop transcription fixes, cover-art embedding, theme flags.
5. Only then flip the repository public. Announce nothing until step 3 passes.

## Known limitations to disclose

- Windows-first; Mac/Linux not yet packaged.
- Requires Ultimate Vocal Remover 6 + ffmpeg (Deno optional for some YouTube links).
- First transcription downloads the Whisper model (~1.5 GB for medium.en).
- Unsigned installer: Windows SmartScreen shows "More info → Run anyway".
- Transcription is imperfect on very dense/reverbed vocals; waveform painter covers gaps.
