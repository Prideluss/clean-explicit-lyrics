"""Clean Explicit Lyrics — local lyric cleaner (public release build).

Workflow:
 1. Upload a local audio file (or paste a YouTube link).
 2. Split vocals / instrumental with Ultimate Vocal Remover (auto-detected;
    see README for installation).
 3. Transcribe the vocal stem word-by-word with timestamps (faster-whisper).
 4. You tick individual WORDS (or whole lines) to remove.
 5. Export: muted spans in the vocal stem only; instrumental plays underneath.

Nothing leaves your machine. Runs at http://127.0.0.1:5000
"""
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
from math import gcd

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

# When frozen by PyInstaller, __file__ lives inside _internal — user data
# (projects/stems/outputs) must sit beside the .exe instead.
if getattr(sys, "frozen", False):
    BASE = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE, "uploads")
STEMS_DIR = os.path.join(BASE, "stems")
OUT_DIR = os.path.join(BASE, "outputs")
PROJECTS_DIR = os.path.join(BASE, "projects")
COVERS_DIR = os.path.join(BASE, "covers")
for d in (UPLOAD_DIR, STEMS_DIR, OUT_DIR, PROJECTS_DIR, COVERS_DIR):
    os.makedirs(d, exist_ok=True)


def find_uvr():
    """Locate UVR_CLI.exe + its torch/lib without hardcoded user paths.

    Honours UVR_CLI / UVR_TORCH_LIB environment overrides, then the
    standard per-user install locations on Windows.
    """
    cli = os.environ.get("UVR_CLI") or ""
    lib = os.environ.get("UVR_TORCH_LIB") or ""
    candidates = []
    local = os.environ.get("LOCALAPPDATA", "")
    program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    for root in (local, program_files):
        if root:
            candidates.append(os.path.join(root, "Programs", "Ultimate Vocal Remover 6"))
            candidates.append(os.path.join(root, "Ultimate Vocal Remover 6"))
    candidates.append(BASE)
    if not cli:
        for cand in candidates:
            p = os.path.join(cand, "UVR_CLI.exe")
            if os.path.isfile(p):
                cli = p
                if not lib:
                    lib = os.path.join(cand, "torch", "lib")
                break
    return cli, lib


UVR_CLI, UVR_TORCH_LIB = find_uvr()

JOBS = {}  # job_id -> {status, error, lines, ...}
JOBS_LOCK = threading.Lock()

WHISPER_MODELS = {}
WHISPER_MODELS_LOCK = threading.Lock()
# medium.en is the sweet spot for English singing: noticeably more accurate
# than small.en on reverbed/shouted vocals without large-v3's tendency to
# hallucinate fluent-but-wrong lyrics (it is a multilingual speech model).
DEFAULT_WHISPER_MODEL = "medium.en"
SUPPORTED_WHISPER_MODELS = {"small.en", "medium.en", "large-v3"}


def normalize_whisper_model(name):
    name = (name or DEFAULT_WHISPER_MODEL).strip()
    return name if name in SUPPORTED_WHISPER_MODELS else DEFAULT_WHISPER_MODEL


def setup_cuda_dlls():
    # ctranslate2 (behind faster-whisper) needs CUDA DLLs on PATH *in this
    # process*, not just in child processes. UVR ships a matching torch/lib.
    if UVR_TORCH_LIB not in os.environ.get("PATH", ""):
        os.environ["PATH"] = UVR_TORCH_LIB + os.pathsep + os.environ.get("PATH", "")
    try:
        os.add_dll_directory(UVR_TORCH_LIB)
    except Exception:
        pass


def get_whisper(model_name=DEFAULT_WHISPER_MODEL, progress_cb=None):
    model_name = normalize_whisper_model(model_name)
    with WHISPER_MODELS_LOCK:
        model = WHISPER_MODELS.get(model_name)
        if model is not None:
            return model
    # Load outside the lock so status polling can report progress/download.
    # faster-whisper downloads via huggingface_hub on first use; we cannot
    # get a byte-accurate % from it, so report honest staged messages.
    if progress_cb:
        progress_cb("downloading")
    setup_cuda_dlls()
    from faster_whisper import WhisperModel
    if progress_cb:
        progress_cb("loading")
    model = WhisperModel(model_name, device="cuda", compute_type="float16")
    with WHISPER_MODELS_LOCK:
        WHISPER_MODELS[model_name] = model
    if progress_cb:
        progress_cb("ready")
    return model


def env_with_cuda():
    env = os.environ.copy()
    if UVR_TORCH_LIB:
        env["PATH"] = UVR_TORCH_LIB + os.pathsep + env.get("PATH", "")
    return env


def run(cmd, **kw):
    print("RUN:", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run(cmd, capture_output=True, text=True, env=env_with_cuda(), **kw)


# --------------------------------------------------------------- quick-mute
# Profanity list for the one-click "quick mute". Matching is on the cleaned
# token (lowercase, letters only): exact hits for short words, prefix hits
# for roots (so "fuck", "fucking", "motherfucker" all match "fuck").
# This is deliberately a starting point — you can unmute anything it caught
# and mute anything it missed, word by word.
PROFANE_EXACT = {
    "ass", "arse", "asshole", "arsehole", "bastard", "bitch", "bitches",
    "bollocks", "bullshit", "bugger", "cock", "cum", "cunt", "damn",
    "damned", "dick", "dildo", "douche", "fag", "faggot", "hell", "jackass",
    "nigger", "piss", "porn", "prick", "pussy", "rape", "retard", "retarded",
    "sex", "sexy", "shit", "shithead", "slut", "tit", "tits", "twat",
    "vagina", "penis", "blowjob", "handjob", "masturbate", "orgasm",
    "semen", "sperm", "wanker",
}
PROFANE_PREFIXES = (
    "fuck", "motherfuck", "shit", "bitch", "nigg", "puss", "whor", "slut",
    "bastard", "faggot", "retard", "goddamn", "asshol", "arsehol", "porn",
    "masturbat", "blowjob", "dickhead",
)


def is_profane(word: str, extra_exact=None, extra_prefixes=None) -> bool:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return False
    if w in PROFANE_EXACT or (extra_exact and w in extra_exact):
        return True
    if any(w.startswith(p) for p in PROFANE_PREFIXES):
        return True
    return bool(extra_prefixes) and any(w.startswith(p) for p in extra_prefixes)


# --------------------------------------------------------- personal word list
# The user's own saved list (mylists.json next to this file). Ships empty in
# the public release; users add their own words/phrases in the UI.
MYLISTS_PATH = os.path.join(BASE, "mylists.json")
INSULT_SEED = []


def clean_list_token(raw):
    return re.sub(r"[^a-z0-9]", "", str(raw).lower())


def clean_phrase(raw):
    toks = [clean_list_token(t) for t in re.findall(r"[A-Za-z0-9']+", str(raw or ""))]
    return " ".join(t for t in toks if t)


def load_mylists():
    try:
        with open(MYLISTS_PATH, encoding="utf-8") as fh:
            data = json.load(fh)
        phrases = []
        for phrase in data.get("phrases") or []:
            cleaned = clean_phrase(phrase)
            if " " in cleaned:
                phrases.append(cleaned)
        return (list(data.get("exact") or []), list(data.get("prefixes") or []),
                sorted(set(phrases)))
    except Exception:
        return [], [], []


def save_mylists(exact, prefixes, phrases=None):
    phrases = phrases or []
    cleaned_phrases = sorted({clean_phrase(p) for p in phrases if " " in clean_phrase(p)})
    with open(MYLISTS_PATH, "w", encoding="utf-8") as fh:
        json.dump({"exact": sorted(set(exact)), "prefixes": sorted(set(prefixes)),
                   "phrases": cleaned_phrases},
                  fh, indent=1)


def ensure_personal_list():
    if not os.path.exists(MYLISTS_PATH):
        save_mylists(INSULT_SEED, [], [])


def personal_exact_prefixes():
    exact, prefixes, _phrases = load_mylists()
    exact_set = {clean_list_token(w) for w in exact}
    exact_set.discard("")
    prefix_set = {clean_list_token(p) for p in prefixes}
    prefix_set.discard("")
    return exact_set, prefix_set


def load_phrases():
    return load_mylists()[2]


def phrase_word_keys(lines, phrases=None):
    """Return word keys ('li:wi') covered by any saved multi-word phrase."""
    if phrases is None:
        phrases = load_phrases()
    phrase_sets = []
    for phrase in phrases:
        toks = tuple(clean_phrase(phrase).split())
        if len(toks) >= 2:
            phrase_sets.append(toks)
    if not phrase_sets:
        return [], []
    keys, examples = [], []
    for li, line in enumerate(lines or []):
        words = line.get("words") or []
        cleaned = [clean_list_token(w.get("text") or "") for w in words]
        for toks in phrase_sets:
            n = len(toks)
            for wi in range(0, len(cleaned) - n + 1):
                if tuple(cleaned[wi:wi + n]) == toks:
                    for idx in range(wi, wi + n):
                        keys.append(f"{li}:{idx}")
                    examples.append(" ".join(toks))
    return sorted(set(keys), key=lambda k: tuple(int(x) for x in k.split(":"))), examples


# --------------------------------------------------------------- theme flags
# REVIEW-only flags (never auto-muted). Three layers, deliberately broader
# than exact-token matching:
#   1. STEMS: prefix matches, so kiss/kissing/kissed, pill/pills,
#      shoot/shooting/shooter, hit/hitting all register.
#   2. PHRASES: fixed multi-word expressions ("sex appeal", "want to hit it").
#   3. CONTEXT: word pairs within a small window (desire verb + body/sex
#      noun), which catches implied slang the dictionaries miss.
# Categories: shirk / sexual / alcohol / drugs / violence / insult.
# ("insult" reuses the profanity + personal-list matchers as a hint.)
THEME_STEMS = {
    "shirk": [
        "god", "jesus", "christ", "devil", "satan", "lord", "heaven",
        "angel", "demon", "church", "bible", "worship", "pray", "sin",
        "damn", "hell", "666",
    ],
    "sexual": [
        "sex", "sexy", "sexual", "naked", "nude", "kiss", "lust",
        "desir", "seduct", "thirsty", "booty", "twerk", "curv", "appeal",
        "erotic", "arous", "pleasure", "orgasm", "masturbat", "porn",
        "strip", "lingerie", "bikini", "underwear", "makeout", "foreplay",
        "hookup", "seduce", "tempt", "bedroom", "hotgirl", "thot",
        "onlyfans", "fansly",
    ],
    "alcohol": [
        "drunk", "drink", "drank", "drinking", "beer", "wine", "whisky",
        "whiskey", "vodka", "tequila", "henny", "hennessy", "cognac",
        "brandy", "champagne", "liquor", "booze", "ale", "lager",
        "stout", "shots", "bottles", "cup", "sip", "chug",
    ],
    "drugs": [
        "weed", "smoke", "smoking", "stoned", "high", "drug", "pill",
        "coke", "cocaine", "heroin", "joint", "blunt", "meth", "molly",
        "ecstasy", "xanax", "perc", "oxy", "lean", "codeine", "syrup",
        "shroom", "lsd", "acid", "ketamine", "fentanyl", "opium",
        "cannabis", "marijuana", "thc", "addict", "overdose", "snort",
        "inject", "traffick", "plug", "dime", "loud", "gas", "pack",
    ],
    "violence": [
        "kill", "murder", "blood", "gun", "shoot", "dead", "death",
        "fight", "war", "hurt", "pain", "attack", "destroy", "stab",
        "punch", "slap", "beat", "hit", "die", "dying", "bleed",
        "violence", "violent", "weapon", "knife", "rifle", "pistol",
        "trigger", "bullets", "shells", "choppa", "draco", "mac-",
        "threat", "terror", "warfare", "bomb", "explod", "strangle",
        "choke", "throat", "corpse", "grave", "funeral", "revenge",
    ],
}
# exact tokens (avoid stem false-firings: "hot" alone, "sex" inside other
# words is handled by stems; these are whole-word hits)
THEME_EXACT = {
    "shirk": {"hell", "sin", "soul", "spirit", "prayer", "praying"},
    "sexual": {"hot", "body", "bed", "touch", "touched", "dance", "dancing",
               "shake", "shaking", "love", "lover", "baby", "babe",
               "girl", "woman", "women", "shawty", "shorty", "bae", "boo",
               "hit", "hitit", "hitthat"},
    "alcohol": {"drunk", "tipsy", "wasted"},
    "drugs": {"high"},
    "violence": {"hit", "hits", "hitting", "war", "fight", "fighting"},
}
THEME_PHRASES = {
    "shirk": [
        "oh god", "thank god", "god damn", "goddamn", "lord jesus",
        "jesus christ", "holy spirit", "holy ghost", "pray to",
        "praying to", "worship you", "devil come", "666",
    ],
    "sexual": [
        "sex appeal", "too much sex", "want to hit", "wanna hit",
        "want to hit it", "wanna hit it", "hit it", "hit that",
        "make her", "make him", "make a", "turn me on", "turns me on",
        "turn her on", "turn him on", "get it on", "all night",
        "in my bed", "in the bed", "on my body", "on your body",
        "feel her touch", "feel your touch", "feel his touch",
        "kiss me", "kiss you", "kissed her", "kissing you",
        "love her body", "love your body", "love my body",
        "she got", "he got", "i want her", "i want you",
        "i want him", "want her", "want you", "want him",
        "come chill", "come over", "late night", "sex and pills",
        "sex appeal", "appeal and", "too sexy", "so sexy",
    ],
    "alcohol": [
        "drunk off", "drinking all", "drink all", "pass the bottle",
        "another shot", "take a shot", "shots of", "bottoms up",
        "pour up", "pour me", "one more drink",
    ],
    "drugs": [
        "smoke weed", "smoking weed", "smoke a blunt", "roll a blunt",
        "roll one", "pop a pill", "pop pills", "took a pill",
        "pills and", "sex and pills", "get high", "getting high",
        "so high", "off the molly", "on molly", "xanax bar",
        "lean in my", "sippin lean", "purple drank",
    ],
    "violence": [
        "kill you", "kill him", "kill her", "kill a", "kill the",
        "shoot you", "shoot him", "shoot her", "shoot up", "gun down",
        "blood on", "blood in", "dead body", "beat you", "beat him",
        "beat her", "beat it", "hit you", "hit him", "hit her",
        "want to hit", "wanna hit", "make a square", "square nigga",
        "pull up with", "pull up on", "slide on", "spin the block",
        "opps", "opp nigga", "die tonight", "kill tonight",
    ],
}
# context rules: (verb-ish stems, noun-ish stems) within 4 tokens
THEME_CONTEXT = {
    "sexual": [
        (["want", "wanna", "need", "got", "make", "makes", "made"],
         ["hit", "sex", "touch", "kiss", "appeal", "body", "bed", "her", "you", "him"]),
        (["feel", "feels", "felt"],
         ["touch", "her", "your", "his", "body"]),
        (["love", "loves", "loving"],
         ["her", "you", "him", "body", "touch", "kiss"]),
    ],
    "violence": [
        (["want", "wanna", "gon", "gonna", "make", "makes"],
         ["kill", "hit", "shoot", "hurt", "die", "dead"]),
        (["hit", "hits", "hitting"],
         ["it", "that", "you", "him", "her", "square"]),
    ],
    "drugs": [
        (["smoke", "smoking", "took", "take", "pop", "popped"],
         ["weed", "blunt", "joint", "pill", "pills", "loud", "gas"]),
    ],
    "alcohol": [
        (["drink", "drinking", "drank", "sip", "sippin"],
         ["all", "up", "more", "bottle", "cup", "shots"]),
    ],
}
THEME_ORDER = ["shirk", "sexual", "alcohol", "drugs", "violence", "insult"]


def _theme_tokens(line):
    text = " ".join(w.get("text", "") for w in line.get("words") or []).lower()
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    return text.split()


def flag_line_themes(lines):
    p_exact, p_prefixes = personal_exact_prefixes()
    for line in lines:
        toks = _theme_tokens(line)
        tokset = set(toks)
        padded = " " + " ".join(toks) + " "
        flags = []
        for theme in THEME_ORDER[:-1]:  # insult handled separately below
            hit = bool(tokset.intersection(THEME_EXACT.get(theme, set())))
            if not hit:
                hit = any(tok.startswith(stem) for tok in toks
                          for stem in THEME_STEMS.get(theme, []))
            if not hit:
                hit = any((" " + ph + " ") in padded or ph in padded
                          for ph in THEME_PHRASES.get(theme, []))
            if not hit:
                # context: verb-ish and noun-ish stems within 4 tokens
                for verbs, nouns in THEME_CONTEXT.get(theme, []):
                    for i, tok in enumerate(toks):
                        if any(tok.startswith(v) for v in verbs):
                            window = toks[max(0, i - 4): i + 5]
                            if any(any(w.startswith(n) for n in nouns) for w in window):
                                hit = True
                                break
                    if hit:
                        break
            if hit:
                flags.append(theme)
        # insult hint: built-in profanity or the user's own list/phrases
        words = line.get("words") or []
        if any(is_profane(w.get("text") or "", p_exact, p_prefixes) for w in words):
            flags.append("insult")
        line["themes"] = [t for t in THEME_ORDER if t in flags]


# ---------------------------------------------------------------- projects
def project_path(job_id):
    return os.path.join(PROJECTS_DIR, f"{job_id}.json")


def save_project(job_id, payload):
    with open(project_path(job_id), "w", encoding="utf-8") as fh:
        json.dump(payload, fh)


def load_project(job_id):
    with open(project_path(job_id), encoding="utf-8") as fh:
        return json.load(fh)


# ------------------------------------------------------------ YouTube fetch
def download_youtube(url: str, job_id: str):
    """Download a YouTube link as MP3 via the venv's yt-dlp.

    Order matters: direct first, then Firefox cookies (readable even while
    the browser runs), then Chrome/Edge/Brave. Every attempt passes
    --remote-components ejs:github so yt-dlp can use Deno to solve
    YouTube's JavaScript challenges — without it, YouTube returns only
    storyboard thumbnails ("format not available") or a bot check.
    Returns (path, error_message, log).
    """
    out_template = os.path.join(UPLOAD_DIR, job_id + ".%(ext)s")
    base = [sys.executable, "-m", "yt_dlp", "--no-update",
            "--remote-components", "ejs:github",
            "-x", "--audio-format", "mp3", "--audio-quality", "0"]
    attempts = [
        [],                                   # direct (works for most videos)
        ["--cookies-from-browser", "firefox"],
        ["--cookies-from-browser", "chrome"],
        ["--cookies-from-browser", "edge"],
        ["--cookies-from-browser", "brave"],
    ]
    age_blocked = False
    bot_blocked = False
    logs = []
    for extra in attempts:
        cmd = base + extra + ["-o", out_template, url]
        try:
            res = run(cmd, timeout=240)
            out = (res.stdout or "") + "\n" + (res.stderr or "")
        except subprocess.TimeoutExpired:
            out = "timed out"
        logs.append(out)
        if "age-restricted" in out or "Sign in to confirm your age" in out:
            age_blocked = True
        if "not a bot" in out or "confirm you" in out:
            bot_blocked = True
        hits = [h for h in glob.glob(os.path.join(UPLOAD_DIR, job_id + ".mp3"))
                if os.path.getsize(h) > 10_000]
        if hits:
            return hits[0], None, out
    combined = "\n".join(str(x) for x in logs)
    if age_blocked:
        msg = ("YouTube is blocking this video: it is age-restricted and YouTube "
               "won't hand over the audio without being signed in. Two fixes: "
               "(1) sign in to YouTube in Firefox or Chrome, fully close that "
               "browser, then try the link again; or (2) download the MP3 "
               "yourself (any YouTube-to-MP3 site works) and upload the audio "
               "file here instead.")
    elif bot_blocked:
        msg = ("YouTube put up its \"confirm you're not a bot\" check and none of "
               "the browser cookie sources could get past it (Firefox worked best "
               "but still got thumbnails only; Chrome/Edge/Brave cookies could "
               "not be read while those browsers are running). Fix: fully close "
               "Chrome/Edge/Brave, or sign in to YouTube in Firefox, fully close "
               "Firefox, then try again — or download the MP3 and upload the file.")
    else:
        # show the FIRST meaningful error (e.g. Firefox's format failure),
        # not the last browser-copy complaint which hides the real cause
        meaningful = []
        for line in combined.splitlines():
            s = line.strip()
            if s.startswith("ERROR:") and "Could not copy" not in s and "Failed to decrypt" not in s:
                meaningful.append(s)
        detail = meaningful[0] if meaningful else "unknown error"
        notes = []
        if "Could not copy Chrome cookie database" in combined:
            notes.append("Chrome/Edge/Brave cookies could not be read because those browsers are running — close them fully and retry.")
        if "Failed to decrypt with DPAPI" in combined:
            notes.append("Chrome cookies could not be decrypted on this Windows session.")
        msg = f"YouTube download failed. {detail}" + ((" " + " ".join(notes)) if notes else "")
    return None, msg, combined


def yt_title(url: str) -> str:
    try:
        res = run([sys.executable, "-m", "yt_dlp", "--no-update",
                   "--remote-components", "ejs:github",
                   "--cookies-from-browser", "firefox",
                   "--skip-download", "--print", "%(title)s", url], timeout=60)
        lines = (res.stdout or "").strip().splitlines()
        return lines[0][:140] if lines else "YouTube audio"
    except Exception:
        return "YouTube audio"


def separate_with_uvr(input_path: str, job_id: str) -> tuple[str, str]:
    """Return (vocals_path, instrumental_path)."""
    if not UVR_CLI or not os.path.isfile(UVR_CLI):
        raise RuntimeError(
            "Ultimate Vocal Remover was not found. Install UVR 6 (see README), "
            "or set the UVR_CLI environment variable to its UVR_CLI.exe path."
        )
    job_stems = os.path.join(STEMS_DIR, job_id)
    os.makedirs(job_stems, exist_ok=True)
    res = run([UVR_CLI, "separate", "--method", "mdx",
               "--model", "UVR-MDX-NET Inst HQ 5",
               "--output", job_stems, "--format", "WAV", input_path])
    print(res.stdout[-3000:])
    print(res.stderr[-3000:])
    if res.returncode != 0:
        raise RuntimeError(f"UVR separation failed (exit {res.returncode}). See server log.")
    vocals = glob.glob(os.path.join(job_stems, "*Vocals*.wav"))
    inst = glob.glob(os.path.join(job_stems, "*Instrumental*.wav"))
    if not vocals or not inst:
        raise RuntimeError(f"UVR finished but stems not found: {os.listdir(job_stems)}")
    return vocals[0], inst[0]


def collapse_loop_words(words):
    """Collapse Whisper loop hallucinations on music intros/outros.

    On long synth beds Whisper can emit the same filler ("oh oh oh ...")
    hundreds of times and the word aligner stamps fake timings across the
    silence. Legitimate sung repeats ("yeah yeah yeah") are short runs in
    otherwise normal lines, so only collapse long runs and pathological
    segments:
      * runs of >=5 identical tokens -> keep the first 3, span = run extent
      * a segment that is >=90% one token with 30+ words -> keep first 3
    Returns (words, collapsed_count).
    """
    if not words:
        return words, 0
    collapsed = 0
    groups = []
    run = [words[0]]
    for word in words[1:]:
        if word["text"].lower() == run[-1]["text"].lower():
            run.append(word)
        else:
            groups.append(run)
            run = [word]
    groups.append(run)
    out = []
    for grp in groups:
        if len(grp) >= 5:
            collapsed += len(grp) - 3
            first = dict(grp[0])
            first["end"] = grp[-1]["end"]
            out.extend([first, dict(grp[1]), dict(grp[2])])
        else:
            out.extend(grp)
    # pathological segment: almost entirely one repeated token
    if len(words) >= 30:
        counts = {}
        for w in words:
            k = w["text"].lower()
            counts[k] = counts.get(k, 0) + 1
        top_text, top_n = max(counts.items(), key=lambda kv: kv[1])
        if top_n / len(words) >= 0.9:
            first = [dict(w) for w in words if w["text"].lower() == top_text][:3]
            # keep original early timings (do NOT stretch across the segment)
            return first, max(0, len(words) - len(first))
    return out, collapsed


def segment_words(seg):
    words = []
    for w in (seg.words or []):
        words.append({
            "start": round(float(w.start), 3),
            "end": round(float(w.end), 3),
            "text": w.word.strip(),
        })
    return words


def segment_is_suspicious(seg, words):
    """Merged/repeated hooks come back as one long segment whose word
    timestamps contain a huge internal gap (e.g. 'sex' ending at 53.3s,
    'appeal' starting at 59.0s) — repeats inside were never given words.
    Such segments are worth one recovery re-transcribe in slices."""
    dur = float(seg.end) - float(seg.start)
    if dur >= 8.0:
        return True
    for a, b in zip(words, words[1:]):
        if b["start"] - a["end"] >= 2.5:
            return True
    return False


def recover_segment(model, mono16, seg, offset=0.0):
    """Re-transcribe one suspicious segment in overlapping windows.

    Windows start a few seconds BEFORE the segment (phrase-boundary
    lead-in): starting mid-word makes Whisper decode almost nothing,
    while a window anchored at a musical phrase start recovers the
    repeated hook lines cleanly. Word timestamps are kept only when
    they fall inside the window's core region. Returns recovered lines,
    or [] if the windows yield no more words than the original segment.
    """
    start = float(seg.start) + offset
    end = float(seg.end) + offset
    original_words = segment_words(seg)
    recovered = []
    win = 12.0
    core_start = start
    while core_start < end:
        w0 = max(0.0, core_start - 4.0)
        w1 = min(core_start + win + 4.0, end + 2.0)
        chunk = mono16[int(w0 * 16000):int(w1 * 16000)]
        if len(chunk) >= 16000:
            try:
                sub_segs, _ = model.transcribe(
                    chunk,
                    word_timestamps=True,
                    vad_filter=True,
                    compression_ratio_threshold=2.4,
                )
                for sub in sub_segs:
                    words = []
                    for w in segment_words(sub):
                        ws, we = w["start"] + w0, w["end"] + w0
                        if ws >= core_start - 0.05 and ws < core_start + win:
                            w = dict(w)
                            w["start"], w["end"] = round(ws, 3), round(max(we, ws + 0.05), 3)
                            words.append(w)
                    if words:
                        recovered.append({
                            "start": round(words[0]["start"], 3),
                            "end": round(words[-1]["end"], 3),
                            "words": words,
                        })
            except Exception as exc:  # keep going with other windows
                print(f"Recovery window failed at {core_start:.1f}s: {exc}", flush=True)
        core_start += win
    # de-duplicate any word signatures produced by overlapping windows
    seen = set()
    deduped = []
    for line in recovered:
        keep = []
        for w in line["words"]:
            sig = (round(w["start"], 1), w["text"].lower())
            if sig not in seen:
                seen.add(sig)
                keep.append(w)
        if keep:
            deduped.append({"start": keep[0]["start"], "end": keep[-1]["end"], "words": keep})
    recovered_words = sum(len(l["words"]) for l in deduped)
    if recovered_words > len(original_words):
        # split merged recovery lines at internal gaps so each sung repeat
        # becomes its own clickable line (e.g. 5x "too much sex appeal")
        split_lines = []
        for line in deduped:
            cur = []
            prev_end = None
            for w in line["words"]:
                if cur and prev_end is not None and w["start"] - prev_end >= 0.35:
                    split_lines.append({"start": cur[0]["start"], "end": cur[-1]["end"], "words": cur})
                    cur = []
                cur.append(w)
                prev_end = w["end"]
            if cur:
                split_lines.append({"start": cur[0]["start"], "end": cur[-1]["end"], "words": cur})
        return split_lines
    return []


def transcribe_vocals(vocals_path: str, model_name=DEFAULT_WHISPER_MODEL, progress_cb=None):
    """Word-timestamped transcription. Returns list of lines, each with words.

    Uses Whisper defaults plus a compression-ratio guard (stops looping
    text). Beam search / no-conditioning were tried and REJECTED by A/B
    test: on long synth intros they collapse the whole song into one
    repeated-filler segment and lose every later lyric. Word timestamps
    need DTW alignment via word_timestamps=True.
    """
    audio, sr = sf.read(vocals_path, dtype="float32")
    mono = audio.mean(axis=1) if audio.ndim > 1 else audio
    if sr != 16000:
        g = gcd(int(sr), 16000)
        mono = resample_poly(mono, 16000 // g, int(sr) // g).astype(np.float32)
    model = get_whisper(model_name, progress_cb=progress_cb)
    if progress_cb:
        progress_cb("transcribing")
    # NOTE: beam search + no-conditioning looked good on paper but on long
    # synth intros (e.g. S3RL) it collapses the whole track into one
    # 200x"oh" segment and loses every later lyric. Defaults hear the full
    # song; the compression-ratio guard only stops looping text, and the
    # de-loop pass above mops up any remaining repeated filler.
    segments, _info = model.transcribe(
        mono,
        word_timestamps=True,
        vad_filter=True,
        compression_ratio_threshold=2.4,
    )
    lines = []
    total_collapsed = 0
    for seg in segments:
        words = segment_words(seg)
        if not words:
            continue
        if segment_is_suspicious(seg, words):
            recovered = recover_segment(model, mono, seg)
            if recovered:
                print(f"Recovered segment {float(seg.start):.1f}s: "
                      f"{len(words)} -> {sum(len(l['words']) for l in recovered)} words", flush=True)
                for rl in recovered:
                    rwords, collapsed = collapse_loop_words(rl["words"])
                    total_collapsed += collapsed
                    if rwords:
                        lines.append({"start": rl["start"], "end": rl["end"], "words": rwords})
                continue
        words, collapsed = collapse_loop_words(words)
        total_collapsed += collapsed
        lines.append({"start": round(float(seg.start), 3),
                      "end": round(float(seg.end), 3),
                      "words": words})
    if total_collapsed:
        print(f"Collapsed {total_collapsed} looped word(s) from transcription", flush=True)
    return lines


def apply_mutes(vocals_path, instrumental_path, spans, out_path_no_ext,
                fade=0.012, pad_start=0.25, pad_end=0.08, cover_path=None):
    """Mute `spans` [(start,end), ...] in vocals only; mix with instrumental.

    Whisper word starts trail the actual sung onset (the voice is already
    sounding ~0.2s before the reported start), which let "fuh-" through.
    So every span is padded: starts `pad_start` earlier, ends `pad_end`
    later, with fast 12ms fades for leakage-free yet click-free edits.
    Long mutes (>1.6s padded) get a very quiet reversed fill so they don't
    feel like a dead hole; short word mutes are pure silence (the
    instrumental carries through).

    Returns dict with wav + mp3 paths and the final padded spans.
    """
    voc, sr_v = sf.read(vocals_path, dtype="float32")
    ins, sr_i = sf.read(instrumental_path, dtype="float32")
    if sr_v != sr_i:
        raise RuntimeError("Stem sample rates differ")
    if voc.ndim == 1:
        voc = np.column_stack([voc, voc])
    if ins.ndim == 1:
        ins = np.column_stack([ins, ins])
    n = min(len(voc), len(ins))
    voc, ins = voc[:n].copy(), ins[:n]
    sr = sr_v

    # pad every span early/late to kill lead-in syllables, then merge
    padded = [(max(0.0, s - pad_start), e + pad_end) for s, e in spans]
    padded.sort()
    merged = []
    for s, e in padded:
        if merged and s <= merged[-1][1] + 0.05:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    for s, e in merged:
        a = max(0, int(s * sr))
        b = min(n, int(e * sr))
        if b <= a:
            continue
        dur = e - s
        seg = voc[a:b].copy()
        if dur > 1.6:
            # quiet reversed fill (keeps ambience/reverb tail feel)
            voc[a:b] = seg[::-1] * 0.12
        else:
            voc[a:b] = 0.0
        # fast fades: silences just before the word without clicks
        nf = min(int(fade * sr), (b - a) // 2)
        if nf > 0:
            ramp_f = np.linspace(1.0, 0.0, nf, dtype=np.float32)[:, None]
            ramp_b = np.linspace(0.0, 1.0, nf, dtype=np.float32)[:, None]
            if dur > 1.6:
                voc[a:a+nf] = seg[:nf] * ramp_f * 0.12
                voc[b-nf:b] = seg[-nf:] * ramp_b * 0.12
            else:
                voc[a:a+nf] *= ramp_f
                voc[b-nf:b] *= ramp_b

    mix = np.clip(voc + ins, -1.0, 1.0)
    wav_path = out_path_no_ext + ".wav"
    sf.write(wav_path, mix, sr)
    mp3_path = out_path_no_ext + ".mp3"
    if cover_path and os.path.exists(cover_path):
        # embed cover art as an attached picture (ID3 APIC) so players show it
        r = run(["ffmpeg", "-y", "-v", "error", "-i", wav_path, "-i", cover_path,
                 "-map", "0:a", "-map", "1:v", "-c:a", "libmp3lame", "-b:a", "320k",
                 "-c:v", "mjpeg", "-disposition:v", "attached_pic",
                 "-metadata:s:v", "title=Album cover", mp3_path])
    else:
        r = run(["ffmpeg", "-y", "-v", "error", "-i", wav_path,
                 "-codec:a", "libmp3lame", "-b:a", "320k", mp3_path])
    if r.returncode != 0:
        print("MP3 encode failed:", r.stderr[-500:])
        mp3_path = None
    return {"wav": wav_path, "mp3": mp3_path, "spans": merged}


def process_job(job_id, input_path, display_name, whisper_model=DEFAULT_WHISPER_MODEL):
    whisper_model = normalize_whisper_model(whisper_model)
    try:
        with JOBS_LOCK:
            JOBS[job_id].update(status="separating", error=None,
                                whisper_model=whisper_model)
        vocals, inst = separate_with_uvr(input_path, job_id)
        with JOBS_LOCK:
            JOBS[job_id].update(status="transcribing", model_stage="loading")
        def _stage(stage):
            with JOBS_LOCK:
                if job_id in JOBS:
                    JOBS[job_id]["model_stage"] = stage
        lines = transcribe_vocals(vocals, whisper_model, progress_cb=_stage)
        flag_line_themes(lines)
        # copy stems next to job for preview links base names
        with JOBS_LOCK:
            JOBS[job_id].update(status="ready", lines=lines,
                                vocals=os.path.basename(vocals),
                                instrumental=os.path.basename(inst),
                                name=display_name, whisper_model=whisper_model)
        save_project(job_id, {
            "id": job_id, "name": display_name,
            "vocals": os.path.basename(vocals),
            "instrumental": os.path.basename(inst),
            "lines": lines, "muted": [], "custom_spans": [],
            "whisper_model": whisper_model,
            "updated": datetime.datetime.now().isoformat(timespec="seconds"),
        })
        print(f"Job {job_id} ready: {len(lines)} lines", flush=True)
    except Exception as exc:  # noqa: BLE001
        import traceback; traceback.print_exc()
        with JOBS_LOCK:
            JOBS[job_id].update(status="error", error=str(exc))


# ---------------------------------------------------------------- Flask app
from flask import Flask, jsonify, request, send_file, abort  # noqa: E402

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 300 * 1024 * 1024


@app.get("/")
def index():
    return send_file(os.path.join(BASE, "index.html"))


@app.post("/api/upload")
def upload():
    f = request.files.get("file")
    url = (request.form.get("url") or "").strip()
    whisper_model = normalize_whisper_model(request.form.get("whisper_model") or DEFAULT_WHISPER_MODEL)
    job_id = uuid.uuid4().hex[:12]
    with JOBS_LOCK:
        JOBS[job_id] = {"status": "downloading", "error": None, "lines": [],
                        "whisper_model": whisper_model}
    if f and f.filename:
        ext = os.path.splitext(f.filename)[1].lower() or ".mp3"
        path = os.path.join(UPLOAD_DIR, job_id + ext)
        f.save(path)
        name = f.filename
    elif url:
        # synchronous: usually a few seconds; the page polls job status after
        fd_path, err, log = download_youtube(url, job_id)
        print("YT-DLP LOG TAIL:\n", "\n".join(str(log).splitlines()[-25:]), flush=True)
        if not fd_path:
            with JOBS_LOCK:
                JOBS[job_id].update(status="error", error=err)
            return jsonify({"job_id": job_id}), 200
        path = fd_path
        name = yt_title(url)
    else:
        abort(400, "No file or URL given")
    threading.Thread(target=process_job, args=(job_id, path, name, whisper_model), daemon=True).start()
    return jsonify({"job_id": job_id, "whisper_model": whisper_model})


def get_job(job_id):
    """In-memory job, revived from its saved project file if needed."""
    with JOBS_LOCK:
        job = dict(JOBS.get(job_id) or {})
    if job.get("vocals"):
        # prefer the file's mute state: saves write there first, so a stale
        # in-memory copy (e.g. right after a restart) must not shadow it
        if os.path.exists(project_path(job_id)):
            try:
                proj = load_project(job_id)
                job["muted"] = proj.get("muted") or []
                job["custom_spans"] = proj.get("custom_spans") or []
                job["cover"] = proj.get("cover") or None
                job["whisper_model"] = normalize_whisper_model(proj.get("whisper_model") or DEFAULT_WHISPER_MODEL)
                job.setdefault("lines", proj.get("lines") or [])
                with JOBS_LOCK:
                    JOBS[job_id] = job
            except Exception:
                pass
        return job
    if os.path.exists(project_path(job_id)):
        try:
            proj = load_project(job_id)
            job = {"status": "ready", "error": None, "lines": proj.get("lines") or [],
                   "name": proj.get("name"), "vocals": proj.get("vocals"),
                   "instrumental": proj.get("instrumental"),
                   "muted": proj.get("muted") or [],
                   "custom_spans": proj.get("custom_spans") or [],
                   "cover": proj.get("cover") or None,
                   "whisper_model": normalize_whisper_model(proj.get("whisper_model") or DEFAULT_WHISPER_MODEL)}
            with JOBS_LOCK:
                JOBS[job_id] = job
            return job
        except Exception:
            pass
    return job


@app.get("/api/setup")
def setup_status():
    """First-run health check for the installer/onboarding UI."""
    import shutil as _shutil
    uvr_found = bool(UVR_CLI and os.path.isfile(UVR_CLI))
    return jsonify({
        "uvr_found": uvr_found,
        "uvr_path": UVR_CLI if uvr_found else "",
        "ffmpeg_found": bool(_shutil.which("ffmpeg") or os.path.isfile(os.path.join(BASE, "ffmpeg.exe"))),
        "deno_found": bool(_shutil.which("deno")),
        "python": sys.version.split()[0],
        "default_model": DEFAULT_WHISPER_MODEL,
        "models_loaded": sorted(WHISPER_MODELS.keys()),
    })


@app.get("/api/status/<job_id>")
def status(job_id):
    job = get_job(job_id)
    if not job:
        abort(404)
    return jsonify({k: job.get(k) for k in ("status", "error", "lines", "name", "vocals", "instrumental", "muted", "custom_spans", "whisper_model", "cover", "model_stage")})


# ------------------------------------------------------------- personal list
@app.get("/api/mylists")
def get_mylists():
    ensure_personal_list()
    exact, prefixes, phrases = load_mylists()
    return jsonify({"exact": exact, "prefixes": prefixes, "phrases": phrases})


@app.post("/api/mylists")
def post_mylists():
    data = request.get_json(force=True) or {}

    def clean(items):
        out = []
        for it in items or []:
            w = clean_list_token(it)
            if w:
                out.append(w)
        return sorted(set(out))

    def clean_phrases(items):
        out = []
        for it in items or []:
            phrase = clean_phrase(it)
            if " " in phrase:
                out.append(phrase)
        return sorted(set(out))

    exact, prefixes = clean(data.get("exact")), clean(data.get("prefixes"))
    phrases = clean_phrases(data.get("phrases"))
    save_mylists(exact, prefixes, phrases)
    return jsonify({"exact": exact, "prefixes": prefixes, "phrases": phrases})


# ------------------------------------------------------------------ library
@app.get("/api/projects")
def list_projects():
    out = []
    for path in glob.glob(os.path.join(PROJECTS_DIR, "*.json")):
        try:
            with open(path, encoding="utf-8") as fh:
                p = json.load(fh)
            out.append({
                "id": p.get("id") or os.path.splitext(os.path.basename(path))[0],
                "name": p.get("name") or "Untitled",
                "muted": len(p.get("muted") or []) + len(p.get("custom_spans") or []),
                "cover": p.get("cover") or None,
                "updated": p.get("updated") or "",
            })
        except Exception:
            continue
    out.sort(key=lambda x: x.get("updated") or "", reverse=True)
    return jsonify({"projects": out})


@app.post("/api/projects/<job_id>/save")
def save_project_route(job_id):
    job = get_job(job_id)
    if not job.get("vocals"):
        abort(404, "Job not ready")
    data = request.get_json(force=True) or {}
    muted = [k for k in (data.get("muted") or []) if isinstance(k, str)]
    custom_spans = []
    for sp in data.get("custom_spans") or []:
        try:
            start = max(0.0, float(sp["start"]))
            end = max(start, float(sp["end"]))
            if end > start:
                custom_spans.append({"start": round(start, 3), "end": round(end, 3)})
        except Exception:
            continue
    custom_spans = sorted(custom_spans, key=lambda s: s["start"])
    save_project(job_id, {
        "id": job_id, "name": job.get("name") or "Untitled",
        "vocals": job.get("vocals"), "instrumental": job.get("instrumental"),
        "lines": job.get("lines") or [], "muted": muted,
        "custom_spans": custom_spans,
        "cover": (data.get("cover") if "cover" in data else job.get("cover")) or None,
        "updated": datetime.datetime.now().isoformat(timespec="seconds"),
    })
    return jsonify({"ok": True, "count": len(muted), "custom_count": len(custom_spans)})


@app.delete("/api/projects/<job_id>")
def delete_project(job_id):
    path = project_path(job_id)
    if os.path.exists(path):
        os.remove(path)
    cover_file = os.path.join(COVERS_DIR, job_id + ".img")
    if os.path.exists(cover_file):
        os.remove(cover_file)
    with JOBS_LOCK:
        JOBS.pop(job_id, None)
    return jsonify({"ok": True})


# ---------------------------------------------------------------- cover art
@app.post("/api/projects/<job_id>/cover")
def upload_cover(job_id):
    job = get_job(job_id)
    if not job.get("vocals"):
        abort(404, "Job not ready")
    f = request.files.get("cover")
    if not f or not f.filename:
        abort(400, "No cover image given")
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        ext = ".jpg"
    dest = os.path.join(COVERS_DIR, job_id + ext)
    f.save(dest)
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id]["cover"] = os.path.basename(dest)
    # persist onto the project record
    if os.path.exists(project_path(job_id)):
        try:
            proj = load_project(job_id)
            proj["cover"] = os.path.basename(dest)
            proj["updated"] = datetime.datetime.now().isoformat(timespec="seconds")
            save_project(job_id, proj)
        except Exception:
            pass
    return jsonify({"ok": True, "cover": os.path.basename(dest)})


@app.get("/api/projects/<job_id>/cover")
def get_cover(job_id):
    mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
            ".webp": "image/webp"}
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        p = os.path.join(COVERS_DIR, job_id + ext)
        if os.path.exists(p):
            return send_file(p, mimetype=mime.get(ext, "image/jpeg"))
    abort(404)


@app.delete("/api/projects/<job_id>/cover")
def delete_cover(job_id):
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        p = os.path.join(COVERS_DIR, job_id + ext)
        if os.path.exists(p):
            os.remove(p)
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id]["cover"] = None
    if os.path.exists(project_path(job_id)):
        try:
            proj = load_project(job_id)
            proj["cover"] = None
            save_project(job_id, proj)
        except Exception:
            pass
    return jsonify({"ok": True})


@app.get("/api/preview/<job_id>/<kind>")
def preview(job_id, kind):
    job = get_job(job_id)
    if kind == "mix":
        # vocal + instrumental mixed on the fly (cached per job)
        mix_path = os.path.join(STEMS_DIR, job_id, "mix_preview.wav")
        if os.path.exists(mix_path):
            return send_file(mix_path, mimetype="audio/wav")
        voc_path = os.path.join(STEMS_DIR, job_id, job.get("vocals") or "")
        ins_path = os.path.join(STEMS_DIR, job_id, job.get("instrumental") or "")
        if not (job.get("vocals") and job.get("instrumental")):
            abort(404)
        v, sr1 = sf.read(voc_path, dtype="float32")
        i, sr2 = sf.read(ins_path, dtype="float32")
        if v.ndim == 1: v = np.column_stack([v, v])
        if i.ndim == 1: i = np.column_stack([i, i])
        n = min(len(v), len(i))
        sf.write(mix_path, np.clip(v[:n] + i[:n], -1.0, 1.0), sr1)
        return send_file(mix_path, mimetype="audio/wav")
    fname = job.get("vocals") if kind == "vocals" else job.get("instrumental")
    if not fname:
        abort(404)
    p = os.path.join(STEMS_DIR, job_id, fname)
    if not os.path.exists(p):
        abort(404)
    return send_file(p, mimetype="audio/wav")


@app.get("/api/waveform/<job_id>")
def waveform(job_id):
    """Min/max peaks for the painter, computed from the vocal stem."""
    job = get_job(job_id)
    if not job.get("vocals"):
        abort(404, "Job not ready")
    path = os.path.join(STEMS_DIR, job_id, job["vocals"])
    if not os.path.exists(path):
        abort(404, "Vocal stem not found")
    try:
        buckets = max(200, min(4000, int(request.args.get("buckets") or 1200)))
    except Exception:
        buckets = 1200
    audio, sr = sf.read(path, dtype="float32")
    mono = audio.mean(axis=1) if audio.ndim > 1 else audio
    if len(mono) == 0:
        return jsonify({"peaks": [], "duration": 0, "sample_rate": int(sr)})
    edges = np.linspace(0, len(mono), buckets + 1).astype(int)
    peaks = []
    for i in range(buckets):
        seg = mono[edges[i]:edges[i + 1]]
        if len(seg):
            peaks.append([round(float(np.min(seg)), 4), round(float(np.max(seg)), 4)])
        else:
            peaks.append([0.0, 0.0])
    return jsonify({"peaks": peaks, "duration": round(len(mono) / float(sr), 3),
                    "sample_rate": int(sr)})


@app.post("/api/quickmute/<job_id>")
def quickmute(job_id):
    """One-click profanity mute: returns word keys ('li:wi') to mark muted."""
    job = get_job(job_id)
    lines = job.get("lines") or []
    if not lines:
        return jsonify({"keys": [], "count": 0, "examples": [],
                        "error": "Job not transccribed yet"}), 200
    keys, examples = [], []
    p_exact, p_prefixes = personal_exact_prefixes()
    for li, line in enumerate(lines):
        for wi, w in enumerate(line.get("words") or []):
            if is_profane(w.get("text") or "", p_exact, p_prefixes):
                keys.append(f"{li}:{wi}")
                examples.append(w.get("text") or "")
    phrase_keys, phrase_examples = phrase_word_keys(lines)
    for key in phrase_keys:
        if key not in keys:
            keys.append(key)
    examples.extend(phrase_examples)
    keys = sorted(set(keys), key=lambda k: tuple(int(x) for x in k.split(":")))
    return jsonify({"keys": keys, "count": len(keys), "examples": examples[:24],
                    "phrase_count": len(phrase_keys)})


@app.post("/api/export/<job_id>")
def export(job_id):
    job = get_job(job_id)
    if not job.get("vocals"):
        abort(404, "Job not ready")
    data = request.get_json(force=True) or {}
    spans_raw = data.get("spans") or []
    spans = []
    for sp in spans_raw:
        try:
            spans.append((float(sp["start"]), float(sp["end"])))
        except Exception:
            continue
    for sp in data.get("custom_spans") or []:
        try:
            spans.append((float(sp["start"]), float(sp["end"])))
        except Exception:
            continue
    vocals = os.path.join(STEMS_DIR, job_id, job["vocals"])
    inst = os.path.join(STEMS_DIR, job_id, job["instrumental"])
    cover_path = None
    if job.get("cover"):
        candidate = os.path.join(COVERS_DIR, job["cover"])
        if os.path.exists(candidate):
            cover_path = candidate
    if cover_path is None:
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            candidate = os.path.join(COVERS_DIR, job_id + ext)
            if os.path.exists(candidate):
                cover_path = candidate
                break
    base_name = re.sub(r"[^A-Za-z0-9 _-]+", "", os.path.splitext(job.get("name") or "song")[0]).strip() or "song"
    out_base = os.path.join(OUT_DIR, f"{base_name} - cleaned ({len(spans)} muted)")
    result = apply_mutes(vocals, inst, spans, out_base, cover_path=cover_path)
    return jsonify({
        "wav": os.path.basename(result["wav"]),
        "mp3": os.path.basename(result["mp3"]) if result["mp3"] else None,
        "spans": result["spans"],
        "count": len(spans),
        "has_cover": bool(cover_path),
    })


@app.get("/api/download/<filename>")
def download(filename):
    p = os.path.join(OUT_DIR, os.path.basename(filename))
    if not os.path.exists(p):
        abort(404)
    return send_file(p, as_attachment=True)


if __name__ == "__main__":
    ensure_personal_list()
    _port = int(os.environ.get("CLEAN_LYRICS_PORT") or "5000")
    print(f"Clean Explicit Lyrics running at http://127.0.0.1:{_port}", flush=True)
    app.run(host="127.0.0.1", port=_port, threaded=True)
