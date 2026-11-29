# correction-miner

Finds the corrections you repeat to Claude Code and checks that a rule exists for each one.

## Why

When you correct Claude the same way twice, it should become a rule. Most people fix the mistake in the moment and never write the rule down, so the same correction comes back next week. correction-miner reads your recent sessions, groups your corrections into themes, and lists the themes that have no rule behind them.

## Privacy

It runs on your machine. It reads only your own transcripts in `~/.claude/projects`, only the messages you typed. It sends nothing anywhere and uses zero tokens. Reports are written only where you point `--out`.

## Install

As a plugin:

```
claude plugin marketplace add divex2407-collab/correction-miner
claude plugin install correction-miner@correction-miner
```

Or clone the repo and run it directly (Python 3.9+, standard library only):

```
python3 correction_miner.py --days 7
```

Options: `--days N` (default 7), `--root DIR` (default `~/.claude/projects`), `--themes FILE`, `--out report.md` (default stdout), `--json`.

Themes file lookup: `--themes`, else `~/.claude/correction-miner/themes.json`, else `themes.json` next to the script, else `themes.example.json`. To start, copy the example to `~/.claude/correction-miner/themes.json` and edit it.

The plugin also ships a skill. Ask Claude to "run correction miner": it runs the script, drops messages that aren't really corrections, groups the rest by meaning, checks your CLAUDE.md for rules that already cover them, and proposes one line per repeat complaint with the messages it came from. The script costs zero tokens; the skill reads at most 60 short snippets. It writes nothing until you approve a line.

## Sample report

Made from a small synthetic transcript, not real data:

```
# Corrections (last 7 days)

- Messages you typed: **7**
- Corrections: **6**
- Gaps (2+ hits, no live rule): **1**

| Theme | Hits | Rule | Status |
|---|---:|---|---|
| Too verbose | 2 | no rule pointer | GAP |
| Claimed done without running tests | 1 | no rule pointer | no rule |
| Edited files I did not ask about | 1 | no rule pointer | no rule |
| Added unrequested abstractions or dependencies | 0 | no rule pointer | no rule |
| Ignored a rule in CLAUDE.md | 0 | no rule pointer | no rule |
| Wrong tone or em dashes in writing | 0 | no rule pointer | no rule |
| Guessed instead of checking | 0 | no rule pointer | no rule |
| Committed or pushed without being asked | 0 | no rule pointer | no rule |

## Suggested rules (one line each, for your CLAUDE.md)

- **Too verbose** (2): Never repeat this mistake: too verbose. If unsure, stop and ask. (you said: "stop, wall of text again")
  - "no, your reply is too long, keep it short"
  - "stop, wall of text again"

## Candidate new themes (corrections that share a word, no theme yet)

- **confetti** (2): "no, remove the confetti" | "stop the confetti please"
```

## How to write themes

A theme is an entry in `themes.json`:

```json
{"id": "verbose", "label": "Too verbose", "pattern": "too (long|verbose)|shorter", "rule": {"grep": "Keep replies short", "in": "~/.claude/CLAUDE.md"}}
```

- `id`: short unique name.
- `label`: shown in the report and used to draft the suggested rule.
- `pattern`: case-insensitive regex tested against your message.
- `needs_cue` (default true): count a hit only if the message also reads as a correction ("no", "stop", "again", "don't", "I already said", "why did you" and similar). Set false for patterns that are corrections on their own.
- `rule`: pointer to the rule that prevents it (below). Empty means no rule yet.

See `themes.example.json` for eight starters.

## Rule pointer types

- `{"file": "path"}`: the file exists (a lint config, a hook script).
- `{"grep": "text", "in": "path"}`: the text appears in the file (a line in CLAUDE.md, a lint rule id).
- `{"skill": "name"}`: `~/.claude/skills/<name>/SKILL.md` exists.

Paths expand `~`. A theme with 2 or more hits in the window and no live rule is a GAP.

## FAQ

**What counts as a message I typed?** Transcript entries whose origin is `human`. Tool results, assistant text, subagent traffic and session-continuation briefs are skipped.

**Why did a correction land in no theme?** Corrections that match no theme are clustered by shared words and listed as candidates. Add a theme for any that matter.

**Are the suggested rules good enough to paste?** They are templates built from the theme label. Sharpen them before adding them to CLAUDE.md.

**Can it miss corrections?** Yes. Detection is keyword based, so it favors speed and privacy over recall.

**Tests?** `python3 -m unittest discover -s tests -v`

## License

MIT
