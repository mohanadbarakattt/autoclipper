# Content playbook

What the engine does for retention, and what still needs a person.

## Built into every render

| Practice | What happens | Profile switch (`effects`) |
|---|---|---|
| Hook in the first second | Yellow banner pops in for 3.5 s | `hook_pop`, `hook_style.box_color` |
| Moving captions | The spoken word pops and changes colour (right to left for Arabic) | `word_pop` |
| Pattern interrupts | Punch-in zoom on the loudest moments and the payoff | `punch_ins` (0 turns off) |
| Reason to stay | Progress bar along the top | `progress_bar`, `bar_color` |
| Call to action | Banner in the last 2.2 s (off until set) | `cta`, `cta_seconds` |

Example: `"effects": {"cta": "Follow for more", "punch_ins": 3}`

## Built into the AI prompts (`HOOK_RULES` in `clipper/processor/ai.py`)

- Hooks of six words or fewer that open a curiosity gap and claim nothing the clip does not show.
- Titles lead with the searchable words. Captions end with a question to invite comments.

## Story editing (`tools/vod_scan.py`)

1. Subtitles only flag candidates. A 360p stretch from 90 s before each one is transcribed with
   `gemini-3.5-transcribe` (word timings and speakers).
2. A strong Gemini model watches that stretch and cuts one story: setup, trouble, payoff. It adds a short
   teaser, a hook and a context line, or rejects the moment.
3. A second pass sees only the finished clip and scores story, context and caption match. Below
   `qa_min_score` (7) on any of them the clip fails and `deliver` leaves it out (`--force` overrides).

Captions follow pauses and speakers: whoever talks most keeps the main colour, others are shown in cyan.
Profile keys: `audience`, `qa_min_score`, `effects.rewind_label`. A pick may set `game`, `tags`, `layout`.
The finished cut is transcribed again for its captions. Fix a wrong word in
`data/vod/<slug>/work/<id>/captions.json` and run `make` again.

## Still manual

- Watch every clip with sound before it is delivered. The automatic review is a filter, not a viewer.
- Post when the audience is online (`posting_times`), and reply to early comments.
- Test the spare hooks on re-uploads; keep the style that holds viewers longest.
- Only add music or sound effects you have the rights to use.
