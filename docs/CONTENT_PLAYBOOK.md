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
- `tools/vod_scan.py` also opens each clip on its strongest line, writes two spare hooks to
  `captions.txt`, and skips moments below `min_viral_score` or flagged unsafe (`--force` overrides).

## Still manual

- Watch every clip with sound before it is delivered.
- Post when the audience is online (`posting_times`), and reply to early comments.
- Test the spare hooks on re-uploads; keep the style that holds viewers longest.
- Only add music or sound effects you have the rights to use.
