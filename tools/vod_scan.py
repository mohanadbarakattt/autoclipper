"""Client VOD clipper with no Claude usage, all on the free Gemini tier:
Kick auto-subtitles flag candidate moments -> a 360p stretch around each is transcribed (word timings, speakers)
-> an editor pass WATCHES it and cuts a story (teaser, setup, payoff, context line) or rejects it -> only the
chosen seconds are downloaded in full quality -> render -> a second pass reviews the finished clip.

    python tools/vod_scan.py pick    <slug> [--vods 4] [--per-vod 6] [--again]  # writes data/vod/<slug>/picks.json
    python tools/vod_scan.py make    <slug> <profile> <id> [<id> ...]
    python tools/vod_scan.py deliver <slug> <profile> <folder> <id> [<id> ...]  # only clips that passed review
Wrong word in the captions? Fix it in data/vod/<slug>/work/<id>/captions.json and run make again.
Only public VODs are used (subscriber-only streams have no source URL and are skipped).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clipper.config import DATA_DIR, load_profile  # noqa: E402
from clipper.media import FFMPEG, run  # noqa: E402
from clipper.processor import ai, render  # noqa: E402

# editing and reviewing need a strong model: no "lite" fallback (better to fail and retry than to cut badly)
EDITORS = os.getenv("EDITOR_MODELS", "gemini-3.8-flash,gemini-3.7-flash,gemini-3.6-flash,gemini-3.5-flash,"
                    "gemini-flash-latest").split(",")
H = {"User-Agent": "Mozilla/5.0"}
TIME = re.compile(r"(\d+):(\d\d):(\d\d)\.(\d+) --> ")


SESSION = requests.Session()  # keep-alive + retries: the stream CDN resets bursts of fresh connections
SESSION.headers.update(H)
SESSION.mount("https://", HTTPAdapter(max_retries=Retry(total=6, backoff_factor=1.5, status_forcelist=[429, 502, 503])))


def get(url: str) -> str:
    r = SESSION.get(url, timeout=60)
    r.raise_for_status()
    r.encoding = "utf-8"
    return r.text


def public_vods(slug: str) -> list[dict]:
    v = requests.get(f"https://kick.com/api/v2/channels/{slug}/videos", headers=H, timeout=30).json()
    return [x for x in v if x.get("source")]


def transcript(vod: dict, cache: Path) -> list[tuple[int, str]]:
    """Rolling auto-captions -> [(second, new words)] merged into ~10 s lines."""
    f = cache / f"{vod['video']['uuid']}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    base = vod["source"].rsplit("/", 1)[0] + "/subtitles/ar/"
    chunks = [l for l in get(base + "playlist.m3u8").splitlines() if l and not l.startswith("#")]
    prev: list[str] = []
    out: list[list] = []
    for c in chunks:
        for block in get(base + c).split("\n\n"):
            lines = [l.strip() for l in block.strip().splitlines()]
            for i, l in enumerate(lines):
                m = TIME.match(l)
                if not m:
                    continue
                t = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
                words = " ".join(lines[i + 1:]).split()
                k = 0  # longest suffix of the previous cue that this cue starts with = already seen
                for n in range(min(len(prev), len(words)), 0, -1):
                    if prev[-n:] == words[:n]:
                        k = n
                        break
                new = words[k:]
                if words:
                    prev = words
                if new:
                    if out and t - out[-1][0] < 10:
                        out[-1][1] += " " + " ".join(new)
                    else:
                        out.append([t, " ".join(new)])
                break
    cache.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def ask_gemini(lines: list, profile: dict, n: int) -> list[dict]:
    from google.genai import types
    text = "\n".join(f"[{t}] {w}" for t, w in lines)
    prompt = f"""You are a senior short-form clip editor. Streamer: {profile['niche_description']}
Below is the auto-generated Arabic transcript of one whole livestream. [N] = second of the stream.
The transcript has recognition errors. Pick the {n} best self-contained moments for TikTok/Reels/Shorts:
each should hold a small story: he wants something or something starts, it goes wrong or escalates, he reacts.
Also good: an argument with an outcome, a plan that backfires, a chase, a big surprise. Skip aimless chatting.
A stranger must understand it without having watched the stream. No sexual content, insults to
religion/countries/people, politics, or reading donations only. Length 25-50 seconds.
Return JSON: a list of {{"start": int, "end": int, "score": 0-10, "hook": "short Gulf Arabic on-screen hook, max 6 words",
"title": "Arabic title", "caption": "Arabic caption, 1 line", "why": "English, max 12 words"}}.
Describe only what the transcript really supports.
Start each moment on its most gripping line, not on the build-up.
{ai.HOOK_RULES}

{text}"""
    resp = ai._gen(prompt, types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3))
    d = json.loads(resp.text)
    return d if isinstance(d, list) else d.get("moments", [])


def cmd_pick(a) -> None:
    root = DATA_DIR / "vod" / a.slug
    profile = load_profile(a.profile or f"client_{a.slug}")
    store = root / "picks.json"
    picks = json.loads(store.read_text(encoding="utf-8")) if store.exists() else []
    done = {p["vod"] for p in picks}
    todo = [v for v in public_vods(a.slug) if a.again or v["video"]["uuid"] not in done][: a.vods]
    for v in todo:
        uid = v["video"]["uuid"]
        try:
            lines = transcript(v, root / "subs")
            found = ask_gemini(lines, profile, a.per_vod)
        except Exception as e:
            print(v["start_time"][:10], "failed:", str(e)[:200])
            continue
        for m in found:
            if not (0 <= m["start"] < m["end"] <= v["duration"] / 1000 and 10 <= m["end"] - m["start"] <= 90):
                continue
            if any(q["vod"] == uid and m["start"] < q["end"] + 30 and q["start"] - 30 < m["end"] for q in picks):
                continue  # already have this stretch
            m.update(id=len(picks) + 1, vod=uid, date=v["start_time"][:10], source=v["source"])
            picks.append(m)
            print(f"{m['id']:3} {m['date']} {m['start']:6}-{m['end']:<6} {m['score']:>4} {m['why']} | {m['hook']}")
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps(picks, ensure_ascii=False, indent=1), encoding="utf-8")
    if not todo:
        print("no new public VODs")


GAME_TAGS = {"Grand Theft Auto VI (GTA)": ("GTA 6", "#GTA6 #زاك"), "Rust": ("Rust", "#Rust #زاك"),
             "Wardogs": ("Wardogs", "#زاك"), "SCUM": ("SCUM", "#SCUM #زاك")}


def cmd_clips(a) -> None:
    """Add the channel's public viewer clips as ready-made candidates (best-viewed first, GTA first)."""
    root = DATA_DIR / "vod" / a.slug
    store = root / "picks.json"
    picks = json.loads(store.read_text(encoding="utf-8")) if store.exists() else []
    have = {q["vod"] for q in picks}
    found: dict = {}
    for q in ("sort=view&time=all", "sort=date&time=all", "sort=view&time=month"):
        for c in requests.get(f"https://kick.com/api/v2/channels/{a.slug}/clips?{q}", headers=H, timeout=30).json()["clips"]:
            found[c["id"]] = c
    rank = lambda c: (0 if "Grand Theft" in (c.get("category") or {}).get("name", "") else 1, -c["view_count"])
    for c in sorted(found.values(), key=rank):
        cat = (c.get("category") or {}).get("name", "")
        if c["id"] in have or c["duration"] < 12 or c["view_count"] < a.min_views and "Grand Theft" not in cat:
            continue
        game, tags = GAME_TAGS.get(cat, (cat or "a game", "#زاك"))
        picks.append({"id": len(picks) + 1, "vod": c["id"], "date": c["created_at"][:10], "start": 0,
                      "end": c["duration"], "score": 0, "hook": c["title"], "title": c["title"], "caption": "",
                      "why": f"viewer clip titled '{c['title']}'", "source": c["video_url"], "game": game,
                      "tags": tags, "clip": True})
        print(picks[-1]["id"], c["created_at"][:10], c["duration"], "s", c["view_count"], "views", game, "|", c["title"][:40])
    store.write_text(json.dumps(picks, ensure_ascii=False, indent=1), encoding="utf-8")


def download(master: str, start: float, length: float, dst: Path, quality: str | None = None) -> float:
    """Fetch only the HLS segments covering the window (ffmpeg's own seek stalls on this CDN).
    The file starts on a segment boundary at or before `start`; returns that second of the stream."""
    text = get(master)
    variants = [l for l in text.splitlines() if l and not l.startswith("#")]  # first = best quality
    if variants and ".m3u8" not in variants[0]:
        url = master  # already a media playlist (viewer clips)
    else:
        variant = next((l for l in variants if quality and l.startswith(quality)), variants[0])
        url = requests.compat.urljoin(master, variant)
    t, dur, rng, pos, first = 0.0, 0.0, None, {}, None
    part = dst.with_suffix(".ts")
    with part.open("wb") as fh:
        for l in get(url).splitlines():
            if l.startswith("#EXTINF:"):
                dur = float(l[8:].split(",")[0])
            elif l.startswith("#EXT-X-BYTERANGE:"):
                rng = l.split(":")[1]
            elif l and not l.startswith("#"):
                seg, headers = requests.compat.urljoin(url, l), {}
                if rng:
                    n, _, o = rng.partition("@")
                    off = int(o) if o else pos.get(seg, 0)
                    pos[seg] = off + int(n)
                    headers = {"Range": f"bytes={off}-{off + int(n) - 1}"}
                if t + dur > start and t < start + length:
                    first = t if first is None else first
                    r = SESSION.get(seg, headers=headers, timeout=60)
                    r.raise_for_status()
                    fh.write(r.content)
                t, rng = t + dur, None
                if t >= start + length:
                    break
    if first is None:
        raise RuntimeError(f"nothing to download at {start:.0f}s")
    run([FFMPEG, "-y", "-v", "error", "-i", part, "-c", "copy", "-movflags", "+faststart", dst], timeout=600)
    part.unlink()
    return first


def proxy(src: Path, dst: Path, width: int = 640) -> bytes:
    """Small copy of a video that fits inside one Gemini request."""
    run([FFMPEG, "-y", "-v", "error", "-i", src, "-vf", f"scale={width}:-2,fps=8", "-c:v", "libx264", "-preset",
         "veryfast", "-crf", "32", "-c:a", "aac", "-b:a", "64k", dst], timeout=900)
    return dst.read_bytes()


def watch(video: bytes, prompt: str) -> dict:
    """Gemini watches the video; if every Gemini model is out of quota, Claude (subscription) reads frame sheets."""
    from google.genai import types
    try:
        part = types.Part.from_bytes(data=video, mime_type="video/mp4")
        resp = ai._gen([part, prompt], types.GenerateContentConfig(response_mime_type="application/json",
                                                                   temperature=0.2), EDITORS)
        d = json.loads(resp.text)
        return {**(d[0] if isinstance(d, list) else d), "model": ai.last_model}
    except Exception as e:
        if not ai.claude_bin() or os.getenv("WATCH_FALLBACK", "claude") != "claude":
            raise
        print(f"   Gemini unavailable ({str(e)[:60]}), Claude reads frames instead")
        return watch_claude(video, prompt)


def watch_claude(video: bytes, prompt: str) -> dict:
    """Same questions, answered from numbered frame sheets (no audio: the transcript in the prompt covers speech)."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "v.mp4").write_bytes(video)
        dur = render.probe(td / "v.mp4")["duration"]
        step = max(1.5, dur / 48)
        run([FFMPEG, "-y", "-v", "error", "-i", td / "v.mp4", "-vf",
             f"fps=1/{step:.3f},scale=400:-2,tile=4x4", str(td / "sheet%d.jpg")], timeout=300)
        sheets = sorted(td.glob("sheet*.jpg"))
        note = (f"The video cannot be played, so you get {len(sheets)} image file(s) in the current folder: "
                + ", ".join(x.name for x in sheets) + f". Read each one. Each sheet is a 4x4 grid of frames, read left to "
                f"right, top to bottom, one frame every {step:.2f} s; sheet1 starts at 0 s, each later sheet continues "
                f"after the previous (16 frames per sheet). The video is {dur:.0f} s long. Treat frame times as seconds "
                "in the video. You cannot hear audio: rely on the transcript where given, never guess unheard speech." + chr(10) * 2)
        d = ai.claude_json(note + prompt, timeout=600, workdir=str(td), tools="Read")
    return {**d, "model": "claude-frames"}


def story_edit(video: bytes, words: list[dict], profile: dict, pick: dict, first: float) -> dict:
    lines = chr(10).join(f"[{c[0]['start']:.1f}-{c[-1]['end']:.1f}] {c[0].get('speaker') or ''}: "
                         + " ".join(w["word"] for w in c) for c in render.caption_chunks(words, 40))
    d = profile["clip_duration"]
    game = f"This stream is: {pick['game']}." if pick.get("game") else "Name the game only if you can see which it is."
    prompt = f"""You are the lead editor of a top short-form clip channel. Watch this stretch of a livestream.
Streamer: {profile['niche_description']}
{game}
A first scan flagged a possible moment around {pick['start'] - first:.0f}-{pick['end'] - first:.0f}s
("{pick.get('why', '')}"). The scan only read bad subtitles and may be wrong: use any stretch of this video.

Find ONE complete mini-story that a stranger who never watched this streamer can follow and cares about:
setup (what he wants / what is happening) -> it goes wrong, escalates or surprises -> payoff (outcome or reaction).
- keep: 1-4 chronological [start, end] ranges in seconds of THIS video, total {d['min']}-{d['max'] + 10} seconds.
  Open where the setup starts, end right after the reaction. Cut waiting, travel, repeats and unrelated chat.
  Never cut inside a sentence. Keep silent action that the story needs.
- teaser: a 1.5-3 second range from the most intriguing instant, played first so people stay to learn how it
  happened. It must not give away the ending. null if the opening is already strong.
- context_line: max 7 words, in the streamer's language and dialect, that tells a new viewer the situation.
- Be a harsh judge. Casual talk, menus, driving around, or anything that needs earlier context: has_story false.
- unsafe: sexual content, slurs, insults to religion/nationality/people, drug use played for fun, gambling.
Return one JSON object: {{"has_story": bool, "story": "English: setup -> conflict -> payoff", "score": 0-10,
"keep": [[start, end]], "teaser": [start, end] or null, "payoff": second, "hook": "...", "alt_hooks": ["..", ".."],
"context_line": "...", "title": "...", "caption": "...", "webcam": true if his webcam is visible during keep,
"unsafe": bool, "why": "English, max 15 words"}}
Describe only what is really seen or heard.
{ai.HOOK_RULES}

Transcript (seconds, speaker):
{lines}"""
    return watch(video, prompt)


def review_clip(video: bytes, audience: str) -> dict:
    """A fresh pass that only sees the finished short, the way a scrolling stranger would."""
    return watch(video, f"""You have never heard of this streamer. Watch this finished short once, like someone
scrolling TikTok, and judge harshly. The intended viewers: {audience}. They need no translation.""" + """
Return one JSON object:
{"what_happened": "English, 2 sentences, only from the clip", "story": 0-10 (setup, event and payoff are all there),
"context": 0-10 (a stranger understands why it matters), "hook": 0-10 (the first 3 seconds stop a scroll),
"captions": 0-10 (burned-in captions match what is said), "problems": ["English, concrete, max 3"]}""")


def snap(ranges: list, words: list[dict], total: float) -> list[list[float]]:
    """Clean the editor's ranges: inside the video, never through a word, small gaps merged."""
    out: list[list[float]] = []
    for r in sorted(ranges, key=lambda r: float(r[0])):
        a, b = max(0.0, float(r[0])), min(total, float(r[1]))
        for w in words:
            if w["start"] < a < w["end"]:
                a = w["start"]
            if w["start"] < b < w["end"]:
                b = w["end"]
        a, b = max(0.0, a - 0.15), min(total, b + 0.35)
        if b - a < 0.8:
            continue
        if out and a - out[-1][1] < 0.6:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([round(a, 3), round(b, 3)])
    return out


def remap(words: list[dict], segs: list[list[float]]) -> list[dict]:
    """Word timings on the edited timeline (a teaser repeats its words)."""
    out, t = [], 0.0
    for a, b in segs:
        out += [{**w, "start": round(t + max(w["start"], a) - a, 3), "end": round(t + min(w["end"], b) - a, 3)}
                for w in words if a <= (w["start"] + w["end"]) / 2 < b and w["word"].strip(" .،؟!")]
        t += b - a
    return out


def assemble(src: Path, dst: Path, segs: list[list[float]]) -> None:
    """Join the ranges in the given order (the teaser comes from later in the video).
    One encode per range: a single many-input graph buffers 1080p frames until it crawls."""
    parts = []
    for i, (a, b) in enumerate(segs):
        part = dst.with_name(f"part{i}.mkv")
        run([FFMPEG, "-y", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", src, "-vf", "fps=30",
             "-af", f"afade=t=in:d=0.03,afade=t=out:st={b - a - 0.04:.3f}:d=0.04", "-c:v", "libx264",
             "-preset", "veryfast", "-crf", "17", "-c:a", "pcm_s16le", part], timeout=900)
        parts.append(part)
    listing = dst.with_name("parts.txt")
    listing.write_text("".join(f"file '{x.name}'" + chr(10) for x in parts), encoding="utf-8")
    run([FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", listing, "-c:v", "copy", "-c:a", "aac",
         "-b:a", "192k", dst], timeout=600)
    for x in [*parts, listing]:
        x.unlink()


def narrate(clip: Path, work: Path, length: float, profile: dict) -> tuple[Path, list[dict]]:
    """Clips with little speech: a short synthetic narrator (edge-tts, free, no key) ducks the game audio.
    Returns the clip with the narration mixed in and the narrator's words for the captions."""
    import asyncio
    import edge_tts

    saved = work / "narr.json"
    if saved.exists():
        lines = json.loads(saved.read_text(encoding="utf-8"))
    else:
        d = watch(proxy(clip, work / "narr_proxy.mp4"), f"""This short gaming clip has almost no speech. Write 1-3 very
short narrator lines in Gulf Arabic (max 7 words each) that tell a stranger what is happening and build suspense.
Only what is really visible: never invent names, claims or events. "at" = second the line starts; leave at least
1.5 s between lines, the last must start before {length - 3:.0f}s. The clip is {length:.0f} s long.
Return one JSON object: {{"lines": [{{"at": 0.5, "text": "..."}}]}}""")
        lines = [{"at": float(x["at"]), "text": str(x["text"]).strip()} for x in d.get("lines") or [] if x.get("text")]
        saved.write_text(json.dumps(lines, ensure_ascii=False, indent=1), encoding="utf-8")
    if not lines:
        return clip, []
    voice = (profile.get("effects") or {}).get("narrate_voice", "ar-SA-HamedNeural")
    inputs, filters, words = [], [], []
    for n, ln in enumerate(lines):
        mp3 = work / f"narr{n}.mp3"
        if not mp3.exists():
            asyncio.run(edge_tts.Communicate(ln["text"], voice, rate="+6%").save(str(mp3)))
        info = subprocess.run([FFMPEG, "-i", str(mp3)], capture_output=True, text=True, errors="ignore").stderr
        h, m, sec = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info).groups()
        dur = int(h) * 3600 + int(m) * 60 + float(sec)
        inputs += ["-i", str(mp3)]
        ms = int(ln["at"] * 1000)
        filters.append(f"[{n + 1}:a]adelay={ms}|{ms},volume=1.7[n{n}]")
        toks = ln["text"].split()
        for k, t in enumerate(toks):
            words.append({"word": t, "start": round(ln["at"] + dur * k / len(toks), 3),
                          "end": round(ln["at"] + dur * (k + 1) / len(toks), 3), "speaker": "narr"})
    mix = "".join(f"[n{n}]" for n in range(len(lines)))
    graph = ";".join([*filters, f"[0:a]volume=0.5[g]", f"[g]{mix}amix=inputs={len(lines) + 1}:duration=first:normalize=0[a]"])
    out = work / "clip_narr.mp4"
    run([FFMPEG, "-y", "-v", "error", "-i", str(clip), *inputs, "-filter_complex", graph, "-map", "0:v", "-map", "[a]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(out)], timeout=600)
    return out, words


def cached(path: Path, make):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    value = make()
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    return value


def cmd_make(a) -> None:
    root = DATA_DIR / "vod" / a.slug
    profile = load_profile(a.profile)
    picks = {p["id"]: p for p in json.loads((root / "picks.json").read_text(encoding="utf-8"))}
    for i in a.ids:
        try:
            make_one(a, root, profile, picks[i])
        except Exception as e:
            print(f"clip {i} failed: {type(e).__name__}: {str(e)[:400]}")


def make_one(a, root: Path, profile: dict, p: dict) -> None:
    i = p["id"]
    work = root / "work" / str(i)
    work.mkdir(parents=True, exist_ok=True)
    (work / "result.json").unlink(missing_ok=True)  # a stale pass must not be delivered

    # 1. cheap 360p stretch with room for the setup before the flagged moment
    scout = work / "scout.mp4"
    if not scout.exists():
        (work / "scout.json").unlink(missing_ok=True)
    begin = max(0, p["start"] - 90)
    first = cached(work / "scout.json", lambda: download(p["source"], begin, p["end"] + 60 - begin, scout, "360p"))

    # 2. accurate words, then the story edit
    words = cached(work / "stt.json", lambda: render.transcribe(
        scout, profile.get("whisper_model", "small"), profile.get("language"))[0])
    if not any(w.get("speaker") for w in words) and not a.force:
        (work / "stt.json").unlink()
        print(f"clip {i}: skipped, the accurate transcription was unavailable (try later)")
        return
    edit = cached(work / "edit.json", lambda: story_edit(proxy(scout, work / "scout_proxy.mp4"), words, profile, p, first))
    score = float(edit.get("score") or 0)
    ok = edit.get("has_story") and score >= float(profile.get("min_viral_score", 6)) and not edit.get("unsafe")
    print(f"clip {i}: editor score {score:g}, story={edit.get('has_story')}, unsafe={edit.get('unsafe')} | "
          f"{edit.get('story')}")
    sparse = len([w for w in words if w["word"].strip(" .،؟!")]) < 12
    if not ok and not edit.get("unsafe") and sparse and score >= 3 and (profile.get("effects") or {}).get("narrate"):
        ok = True  # quiet but watchable: a narrator can carry it, the review gate still decides
        edit["has_story"] = True
        print(f"clip {i}: little speech, trying with a narrator")
    if not ok and not a.force:
        print(f"clip {i}: skipped - {edit.get('why')}")
        return

    total = render.probe(scout)["duration"]
    keep = snap(edit.get("keep") or [], words, total)
    if sum(b - x for x, b in keep) < 12:
        print(f"clip {i}: skipped, the editor kept under 12 s")
        return
    teaser = snap([edit["teaser"]], words, total)[:1] if edit.get("teaser") else []
    if teaser and teaser[0][1] - teaser[0][0] > 4.5:
        teaser = [[teaser[0][0], teaser[0][0] + 3.0]]
    segs = teaser + keep

    # 3. full quality for just the chosen span, on the same stream clock
    lo, hi = first + min(x for x, _ in segs) - 1, first + max(b for _, b in segs) + 1
    hq, meta = work / "hq.mp4", work / "hq.json"
    have = json.loads(meta.read_text()) if meta.exists() and hq.exists() else None
    if not have or have["first"] > max(0, lo) or have["until"] < hi:
        have = {"first": download(p["source"], max(0, lo), hi - max(0, lo), hq), "until": hi}
        meta.write_text(json.dumps(have))
    shift = first - have["first"]
    clip = work / "clip.mp4"
    assemble(hq, clip, [[max(0, x + shift), b + shift] for x, b in segs])
    length = sum(b - x for x, b in segs)
    # caption the finished cut itself: a short file is transcribed more completely and timed exactly
    saved = work / "captions.json"
    have = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else {}
    if have.get("segs") != segs:
        said = render.transcribe(clip, profile.get("whisper_model", "small"), profile.get("language"))[0]
        if not any(w.get("speaker") for w in said):
            said = remap(words, segs)  # accurate transcription unavailable: reuse the scouting words
        have = {"segs": segs, "words": said}
        saved.write_text(json.dumps(have, ensure_ascii=False, indent=1), encoding="utf-8")
    out_words = [w for w in have["words"] if w["word"].strip(" .،؟!")]
    if (profile.get("effects") or {}).get("narrate") and len(out_words) < 12:
        clip, said_n = narrate(clip, work, length, profile)
        out_words = sorted(out_words + said_n, key=lambda w: w["start"])

    # 4. on screen: hook over the teaser, "a bit earlier", then the context line for the rest
    tease = teaser[0][1] - teaser[0][0] if teaser else 0.0
    hook_end = tease or 3.0
    labels, at = [], hook_end
    rewind = (profile.get("effects") or {}).get("rewind_label", "")
    if tease and rewind:
        labels.append({"start": at, "end": at + 1.4, "text": rewind})
        at += 1.4
    if edit.get("context_line"):
        labels.append({"start": at, "end": length, "text": edit["context_line"]})
    layout = p.get("layout") or ("stacked_facecam" if edit.get("webcam", True) else "blur_fit")
    look = {**profile, "layout_mode": layout,
            "hook_style": {**profile["hook_style"], "seconds": hook_end},
            "effects": {**(profile.get("effects") or {}), "labels": labels}}
    payoff, t = None, tease  # where the payoff lands on the edited timeline
    for x, b in keep:
        if x <= float(edit.get("payoff") or -1) < b:
            payoff = t + float(edit["payoff"]) - x
        t += b - x
    verdict = {"facecam_box": p.get("facecam") or profile.get("facecam_box"), "layout_hint": layout,
               "subject_center_x": 470, "payoff_sec": payoff, "action_track": []}
    out = DATA_DIR / "ready_clips" / f"{a.slug}_{i}.mp4"
    render.render_vertical(clip, out, work, out_words, edit.get("hook") or p["hook"], verdict, look)
    if out.stat().st_size > 28_000_000:  # stay under the 30 MB send limit
        tmp = work / "small.mp4"
        run([FFMPEG, "-y", "-v", "error", "-i", out, "-c:v", "libx264", "-crf", "23", "-maxrate", "4M",
             "-bufsize", "8M", "-c:a", "copy", "-movflags", "+faststart", tmp], timeout=900)
        tmp.replace(out)

    # 5. QA: freezes, then a cold viewer's verdict on the finished file
    q = subprocess.run([FFMPEG, "-v", "info", "-i", str(out), "-vf", "freezedetect=n=0.001:d=0.6",
                        "-an", "-f", "null", "-"], capture_output=True, text=True, errors="ignore")
    freezes = q.stderr.count("freeze_start")
    qa = review_clip(proxy(out, work / "final_proxy.mp4", 540),
                     profile.get("audience") or f"native speakers of '{profile.get('language')}' who follow gaming")
    need = float(profile.get("qa_min_score", 7))
    passed = bool(ok) and all(float(qa.get(k) or 0) >= need for k in ("story", "context", "captions"))
    (work / "result.json").write_text(json.dumps({**edit, "seconds": round(length, 1), "freezes": freezes,
                                                  "qa": qa, "passed": passed}, ensure_ascii=False, indent=1),
                                      encoding="utf-8")
    print(f"clip {i}: {length:.1f}s, {len(out_words)} words, freezes={freezes}, -> {out.name}")
    print(f"   review: {'PASS' if passed else 'FAIL'} story={qa.get('story')} context={qa.get('context')} "
          f"hook={qa.get('hook')} captions={qa.get('captions')} | {qa.get('problems')}")


def cmd_deliver(a) -> None:
    """Copy finished clips + captions.txt into <folder>/<today>/ (a Google Drive desktop folder)."""
    root = DATA_DIR / "vod" / a.slug
    dst = Path(a.folder) / date.today().isoformat()
    dst.mkdir(parents=True, exist_ok=True)
    default_tags = " ".join(load_profile(a.profile).get("required_hashtags") or [])
    picks = {p["id"]: p for p in json.loads((root / "picks.json").read_text(encoding="utf-8"))}
    notes = []
    for i in a.ids:
        f = root / "work" / str(i) / "result.json"
        r = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        if not r or not (r.get("passed") or a.force):
            print(f"clip {i}: not delivered (no passing review; --force to send anyway)")
            continue
        n = len(list(dst.glob('*.mp4'))) + 1  # same-day deliveries keep numbering on
        title = re.sub(r"[^\w ]", "", r["hook"]).strip()
        name = f"{n} - {title}.mp4"
        shutil.copy2(DATA_DIR / "ready_clips" / f"{a.slug}_{i}.mp4", dst / name)
        tags = r.get("tags") or picks[i].get("tags") or default_tags
        alts = " | ".join(r.get("alt_hooks") or [])
        extra = f"Other hooks to test: {alts}\n" if alts else ""
        notes.append(f"{name}\n{r['title']}\n{r['caption']}\n{tags}\n{extra}")
    if not notes:
        return
    (dst / "captions.txt").write_text("\n".join(notes), encoding="utf-8-sig")
    print(dst, len(notes), "clips")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("pick")
    s.add_argument("slug")
    s.add_argument("--profile")
    s.add_argument("--vods", type=int, default=4)
    s.add_argument("--per-vod", type=int, default=6)
    s.add_argument("--again", action="store_true", help="rescan streams already picked, for more moments")
    s.set_defaults(fn=cmd_pick)
    s = sub.add_parser("clips")
    s.add_argument("slug")
    s.add_argument("--min-views", type=int, default=30)
    s.set_defaults(fn=cmd_clips)
    s = sub.add_parser("make")
    s.add_argument("slug")
    s.add_argument("profile")
    s.add_argument("ids", type=int, nargs="+")
    s.add_argument("--force", action="store_true", help="render weak or flagged moments too")
    s.set_defaults(fn=cmd_make)
    s = sub.add_parser("deliver")
    s.add_argument("slug")
    s.add_argument("profile")
    s.add_argument("folder")
    s.add_argument("ids", type=int, nargs="+")
    s.add_argument("--force", action="store_true", help="deliver clips that failed review")
    s.set_defaults(fn=cmd_deliver)
    args = ap.parse_args()
    args.fn(args)
