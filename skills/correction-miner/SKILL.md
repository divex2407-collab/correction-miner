---
name: correction-miner
description: Mine your own Claude Code transcripts for corrections you repeat (same complaint twice or more), find the ones no rule covers yet, and propose one CLAUDE.md rule line per gap for approval. Use when the user says "correction miner", "what do I keep correcting", or "turn my corrections into rules".
---

# Correction miner

The script does the cheap part locally (find messages that read like corrections). You do the part a regex can't: decide which are real, and which ones repeat.

1. Find the script: `${CLAUDE_PLUGIN_ROOT}/correction_miner.py` (or the cloned repo). Run `python3 <script> --days 7 --json` (use `--days 30` if the user wants a longer look). It is local and sends nothing. If `~/.claude/correction-miner/themes.json` is missing, the example themes are used; that's fine for a first run.
2. Read `gaps[].examples` and `recent_corrections`. Drop anything that isn't the user correcting Claude: venting, plans, "I don't want to drive there", quotes, form errors.
3. Group what's left by meaning, not by word. A group is a repeat complaint only if 2+ separate messages say the same thing ("too long" and "make it shorter" are one group).
4. For each group, read the user's `~/.claude/CLAUDE.md`, the project's `CLAUDE.md`, and the project's memory notes (`~/.claude/projects/<project>/memory/*.md`, if any). If a rule already covers it, say so: the problem is that the rule isn't followed, not that it's missing. Don't propose a duplicate. If a new line would contradict an existing rule or note, show both and let the user pick; don't decide for them. Ignore the `candidates` word list unless the user asks for it; it is a rough hint, not a finding.
5. For each uncovered group, propose ONE line for CLAUDE.md in plain imperative words, with the 2–3 messages it came from. Show them and wait.
6. Never edit any file until the user approves a specific line. After approval, add it, and offer to add a theme to `~/.claude/correction-miner/themes.json` with a `{"grep": "<phrase>", "in": "<path to CLAUDE.md>"}` rule pointer so the next run sees it as covered.
7. If nothing repeats, say that plainly. An empty result is a good result.
