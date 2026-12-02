<p align="center">
  <img src="docs/images/banner.svg" alt="AutoClipper: livestreams in, viral vertical clips out" width="100%">
</p>

<h3 align="center">Livestreams in, money-ready Shorts out. On your own PC, for $0/month.</h3>

<p align="center">
  <a href="https://github.com/mohanadbarakattt/autoclipper/stargazers"><img src="https://img.shields.io/github/stars/mohanadbarakattt/autoclipper?style=flat&color=f5c518" alt="Stars"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/cost-%240%2Fmonth-brightgreen" alt="$0/month">
  <img src="https://img.shields.io/badge/runs%20on-Windows%20%7C%20macOS%20%7C%20Linux-informational" alt="Windows, macOS, Linux">
</p>

<p align="center">
  AutoClipper watches Twitch, Kick and YouTube streams, finds the moments chat went crazy for, and turns them
  into ready-to-post Shorts, Reels and TikToks: captions, hook and all. Post them into paid clipping campaigns
  and get paid per view. Comes with a ready-made <b>GTA 6</b> preset.
</p>

<p align="center"><b>⭐ If it saves you hours of editing, star the repo: it's how other clippers find it.</b></p>

<p align="center">
  <a href="#-install-in-one-line">Install</a> ·
  <a href="#-how-it-works">How it works</a> ·
  <a href="#-get-paid-per-view">Get paid</a> ·
  <a href="#%EF%B8%8F-settings">Settings</a> ·
  <a href="#-faq">FAQ</a> ·
  <a href="DONATE.md">Donate</a>
</p>

---

<table>
<tr>
<td width="290" valign="top"><img src="docs/images/demo.gif" alt="A rendered clip: webcam on top, gameplay below, hook banner and word-by-word captions" width="270"></td>
<td valign="top">

### What you get

- 🎯 **Finds the moments**: chat spikes, YouTube's "Most Replayed" peaks, viewer-clip clusters and audio peaks. No AI is spent on dead air.
- 🧠 **Two AI judges, both free**: Gemini watches the clip; Claude (your existing plan, optional) gives the final word.
- 🎬 **Edits like a human**: 9:16 crop that **follows the action**, webcam stacked on top, a **zoom on the punchline**, word-by-word karaoke captions and a 3.5 s hook banner.
- 📅 **Posting schedule**: up to 6 posts a day by default (set any number), **best clips first** so a great moment never waits behind weak ones, with every clip + caption file copied to your **Google Drive**.
- 📈 **Learns from your views**: paste the link after posting, and it tracks views and scores future clips like your best ones.
- 🔎 **Finds streams for you**: picks up the biggest live streams in your niche every hour.
- 🧹 **No duplicates**, no full-VOD downloads, cleans up after itself.

<sub>The demo above uses a synthetic test scene, not real stream footage.</sub>

</td>
</tr>
</table>

## 🚀 Install in one line

**Windows**: open **PowerShell** (Start → type `PowerShell`) and paste:

```powershell
irm https://raw.githubusercontent.com/mohanadbarakattt/autoclipper/main/install.ps1 | iex
```

**macOS / Linux**: open Terminal and paste:

```bash
curl -fsSL https://raw.githubusercontent.com/mohanadbarakattt/autoclipper/main/install.sh | bash
```

That installs Python and FFmpeg if you don't have them, downloads AutoClipper to `~/AutoClipper`, adds a
**Desktop shortcut** (Windows) and starts it. Run the same line again any time to update; your keys, streamers
and clips are kept.

### First start (one time, about 10 minutes)

| Step | What happens |
|---|---|
| 1 | It installs its own packages and the speech-to-text model. Let it run. |
| 2 | A browser tab opens on **Google AI Studio** → click **Create API key** → paste it into the window. Free, no card. |
| 3 | *(Optional)* If you have [Claude Code](https://claude.com/claude-code) and a Claude plan, it offers to log you in. Without it, Gemini does everything. |
| 4 | Answer **Y** to *start with Windows*. Your dashboard opens at **http://localhost:8090**. |

Then add a streamer in the dashboard (or pick the `gta6` preset, which finds GTA 6 streams by itself) and wait
for clips to appear.

<details>
<summary><b>Manual install</b> (git clone)</summary>

```bash
git clone https://github.com/mohanadbarakattt/autoclipper && cd autoclipper
# Windows: double-click start.bat        macOS / Linux: ./start.sh
```
Requires Python 3.10+ and FFmpeg on your PATH.
</details>

## 🖥️ The dashboard

<img src="docs/images/dashboard.png" alt="AutoClipper dashboard: streamers being recorded, posting schedule, clip pipeline" width="100%">

- **Streamers**: who is live, what's being recorded, chat speed. Add, pause or remove channels.
- **Posting schedule**: each finished clip gets a slot, best clips first (your local time is shown too). **Download**, **Copy caption**, then **Mark posted** and paste the post link so it can track views.
- **Clip pipeline**: every candidate and why it passed or got rejected.

### Who can open it

**Only the computer AutoClipper runs on.** The dashboard has no password, so it listens on `127.0.0.1`.

To open it from your phone or another PC on a network you trust, add this line to `.env` and restart:

```
DASHBOARD_HOST=0.0.0.0
```

Then go to `http://<your computer's IP>:8090` (Windows may ask you to allow it through the firewall).
Anyone who can reach that address can watch and delete clips and change your streamers and profiles.
Never forward the port on your router or put it on a public server without your own password in front.

With Docker, use `0.0.0.0` or an IP address (not a host name), then run `docker compose up -d`.

Websites open in your browser can't use the dashboard: it refuses changes sent by another site, and it only
answers to IP addresses, `localhost`, your computer's name and (once opened to your network) local names like
`mypc.local`. `curl`, scripts and AI agents work as before. If you open it under any other name (Tailscale,
router DNS name, your own reverse proxy), add it to `.env` and restart. A reverse proxy should pass the
original `Host` header on.

```
DASHBOARD_ALLOWED_HOSTS=clips.example.com
```

## 🔍 How it works

<img src="docs/images/pipeline.svg" alt="Pipeline: watch, detect, verify, score, render, deliver" width="100%">

It picks the layout for each clip automatically:

<img src="docs/images/layouts.png" alt="Three layouts: stacked facecam, speaker crop, blur fit" width="100%">

## 💸 What it costs

| Piece | Cost |
|---|---|
| Gemini | **$0**: free [AI Studio key](https://aistudio.google.com/apikey), no billing. Google may use free-tier inputs to improve its models. |
| Claude | **$0 extra, optional**: runs Claude Code on the plan you already have (no API key). It only checks the clips that already passed, so it uses little of your limit. |
| Whisper, FFmpeg, yt-dlp, streamlink | **$0**, open source, run on your PC |
| Hardware | Any PC that can stay on. CPU-only is fine. Keep ~20 GB free. |

## 💰 Get paid per view

Three ways clippers get paid (reposting streams without permission gets accounts struck and payouts frozen, so skip that):

1. **Paid clipping campaigns.** Streamers and brands pay clippers per view on marketplaces such as
   [Content Rewards](https://contentrewards.com). The typical rate is **about $1 per 1,000 views** (range $0.05–$3).
   Join a campaign, set up a profile with its rules, post your clips, submit the links.
   *Example math: 3 clips/day × 30k views ≈ 2.7M views/month ≈ $2,700 at $1 per 1,000. Treat that as an
   upside figure, not a promise.*
2. **Clipping as a service.** Small streamers (50–1,000 viewers) rarely have an editor. Send 3 free clips
   from their last stream, then offer a monthly package.
3. **Your own streams or podcast.** Clip yourself, no permission needed.

**Always:** credit the streamer (captions do this automatically), follow each campaign's rules, and start in
draft mode until you trust the output. You are responsible for what your accounts post.

## ⚙️ Settings

Each streamer uses a **profile** in `config/profiles/` (`gta6`, `gaming`, `podcast`, `arabic`, `default`).
Copy one to start a new niche; any key you leave out uses the default in `clipper/config.py`.

| Key | What it does |
|---|---|
| `game_or_topic_filter` | Only clip when the stream's category matches (`A\|B\|C`). Empty = everything. |
| `auto_discover` | Find the top live streams for this niche every hour (`twitch_game`, `kick_category`, `youtube_query`, `top_n`, `min_viewers`). |
| `layout_mode` | `auto`, `stacked_facecam`, `speaker_crop`, `blur_fit` |
| `clip_duration` | Min/max seconds (shorter = better completion rate) |
| `min_viral_score` | Score gate (1–10). Lower it if almost nothing passes. |
| `max_posts_per_day` | Posts per day (presets: 6). Extra slots beyond `posting_times` are spread across `posting_window` |
| `posting_times`, `posting_window`, `posting_timezone` | Peak slots (default 12:00 / 17:00 / 21:00 New York) and the window for extra slots (`11:00-23:30`) |
| `max_queue_hours` | Keeps the queue fresh (default 48): once it's full, a clearly better clip takes the weakest waiting clip's slot |
| `whisper_model` | Local fallback only: with a Gemini key, captions come from `gemini-3.5-transcribe` (set `TRANSCRIBER=whisper` in `.env` to stay local). `large-v3-turbo` (default, accurate) or `small` (faster on slow PCs) |
| `language` | `en`, `ar`, … or leave empty to auto-detect |
| `follow_action`, `payoff_zoom` | Moving crop and punchline zoom on/off |

Useful `.env` options: `EXPORT_DIR` (Google Drive folder), `MAX_LIVE_RECORDINGS`, `SCORER` (`auto` / `gemini` / `claude`),
`DASHBOARD_HOST` ([who can open the dashboard](#who-can-open-it)).

**Optional free platform keys** (better signals): [Twitch app](https://dev.twitch.tv/console/apps) for game
filtering, viewer-clip peaks and Twitch auto-discovery; [Kick app](https://kick.com/settings/developer) for
Kick auto-discovery.

**Hands-off auto-posting** to YouTube / Instagram / TikTok via self-hosted [TryPost](https://github.com/trypostit/trypost):
see [docs/AUTOPOST.md](docs/AUTOPOST.md) and [docs/SOCIAL_SETUP.md](docs/SOCIAL_SETUP.md).

## ❓ FAQ

<details><summary><b>Nothing is passing the score gate</b></summary>

That's normal for the first hours: most moments in a stream aren't viral. Check the rejection reasons in the
Clip pipeline. If good moments are rejected, lower `min_viral_score` by 0.5. Bigger streams with busy chats
produce far more usable moments.
</details>

<details><summary><b>Do I need a Claude subscription?</b></summary>

No. Gemini handles everything on its own. Claude only adds a stricter final check if you have it.
</details>

<details><summary><b>Will it slow my PC down?</b></summary>

Each live recording uses a little CPU and ~1 GB of rolling disk space; rendering a clip uses the CPU for a
minute or two. `MAX_LIVE_RECORDINGS` (default 4) caps how many streams record at once.
</details>

<details><summary><b>Where are my clips?</b></summary>

`data/ready_clips/` and, if `EXPORT_DIR` is set, in your Google Drive folder, sorted by posting day with a
caption `.txt` next to each video.
</details>

<details><summary><b>Gemini says "busy" / 503</b></summary>

The free tier gets overloaded at peak times. AutoClipper automatically falls back to the lighter Flash-Lite
model and retries, so you don't need to do anything.
</details>

## ❤️ Support the project

AutoClipper is free and open source. If it makes you money, a tip keeps it going:
click an address's 📋 copy button, or [scan a QR code](DONATE.md).

<table><tr>
<td><b>BTC</b> <sub>(Bitcoin)</sub></td>
<td>

```text
bc1p4h0mpf66yf3tf64auhz5hu0l22jagvfzsja6zz4qy63xcevgx6gs6qrf9h
```
</td></tr><tr>
<td><b>USDT</b> <sub>(Tron TRC-20 only)</sub></td>
<td>

```text
TQbzWvdvLoruNr4drYZXZNCQbrcK6CvV99
```
</td></tr><tr>
<td><b>SOL</b> <sub>(Solana)</sub></td>
<td>

```text
DZybEbVkahQq4L2zHx2Vs4jag9Has7TVs7i9BgY59CW5
```
</td></tr><tr>
<td><b>ETH</b> <sub>(Ethereum mainnet)</sub></td>
<td>

```text
0xA086baC43bD8fE83c8A97043eEca959DfD426AA6
```
</td></tr></table>

Other ways to help:

- ⭐ **Star the repo** so other clippers can find it.
- 🐛 **Report bugs** and share what worked in [Issues](https://github.com/mohanadbarakattt/autoclipper/issues).
- 🔁 **Share it** with anyone who clips streams.
- 🛠️ **Contribute** a preset or a fix: see [CONTRIBUTING.md](CONTRIBUTING.md).

## 🧩 Project layout

```
clipper/
  ingest/      live.py · ringbuffer.py · spikes.py · platforms.py · vod.py · discover.py
  processor/   ai.py (Gemini + Claude) · render.py · learn.py · publish.py · export.py · pipeline.py
  dashboard/   app.py (FastAPI) · static/index.html
config/        streamers.json · profiles/*.json
data/          state/clipper.db · ring_buffers · candidates · ready_clips
```

MIT licensed. TryPost is AGPL-3.0 and runs as its own container. Not affiliated with Rockstar Games, Twitch,
Kick, YouTube, Google or Anthropic.
