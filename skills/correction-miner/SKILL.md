---
name: correction-miner
description: Mine your own Claude Code transcripts for corrections you repeat (same complaint twice or more), find themes with no rule behind them, and propose one CLAUDE.md rule line per gap for approval. Use when the user says "correction miner", "what do I keep correcting", or "turn my corrections into rules".
---

# Correction miner

1. Find the script: `${CLAUDE_PLUGIN_ROOT}/correction_miner.py` (or the cloned repo). If `~/.claude/correction-miner/themes.json` does not exist, tell the user to copy `themes.example.json` there and edit it, and use the example file with `--themes` for now.
2. Run `python3 <script> --days 7 --json` (ask the user for a different window if they want one). It is local and sends nothing.
3. For each entry in `gaps`: read the theme label and hit count, then propose ONE line for the user's CLAUDE.md, in plain imperative words, built from the suggested `draft` but sharpened to the actual complaint.
4. Show the proposed lines and wait. Never edit CLAUDE.md or any file until the user approves a specific line. After approval, add the line, and offer to add a `{"grep": "<phrase>", "in": "<path to CLAUDE.md>"}` pointer to that theme in themes.json so the miner sees the rule as live.
5. For `candidates` (unthemed words that repeat), offer to add them as new themes only if the user wants.
