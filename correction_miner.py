#!/usr/bin/env python3
"""correction-miner: find the corrections you keep repeating to Claude Code, and check a rule exists for each.

Local and zero-token. Reads your own transcripts (~/.claude/projects/*/*.jsonl), keeps only messages you typed,
detects corrections, groups them by theme (themes.json), clusters the rest by shared words into candidate themes,
and checks that each theme points at a rule that still exists. A theme with 2+ hits and no live rule is a GAP.

    python3 correction_miner.py [--days 7] [--root DIR] [--themes FILE] [--out report.md] [--json]
"""
import argparse, datetime as dt, glob, json, os, re, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
HOME_THEMES = os.path.expanduser("~/.claude/correction-miner/themes.json")

# Messages marked "human" that a tool or session wrote, not you.
AUTOMATED = ("Background (from the session", "This session is being continued", "Base directory for this skill",
             "Caveat:", "Another Claude session sent", "Task:")
HEADLESS = ("sdk-cli", "sdk-py", "sdk-ts")   # entrypoint of `claude -p` and Agent SDK runs: scripts, not you
MAX_TYPED = 1500                              # longer than this is a paste or a brief, not something you typed
LISTY = re.compile(r"(?:^|\s)\d{1,2}[.)] +[A-Za-z]")  # 5+ numbered items = pasted lyrics, lists or scripts
CUE = re.compile(r"(^|[.!?/]\s*)no\b|\b(don'?t|dont|do not) (like|do|put|make|use|show|call|say|add|touch)|"
                 r"\bstop\b|\bnever\b|\bremove\b|\bwrong\b|\bi (literally|already) (said|told)\b|told you|\bagain\b|annoying|\bhate\b|"
                 r"not (good|that|it|right|working)|(doesn'?t|isn'?t|aren'?t) (look|work|good|right|seem)|"
                 r"\bno (it|its|it's|that)\b|why (are|did|is|do) (we|you|it|they)|"
                 r"too (much|many|verbose|wordy)", re.I)
STOP = set("""about after again also always another anything around because before being better could didnt doesnt
dont every everything going into just know like literally looks make maybe more much need nothing other please
really should something still that their them then there these they thing things think this those through want what
when where which while with without would your youre yeah okay sure right good great actually looking little thats
theres whats kind stuff gonna wanna pasted saying""".split())


def human_messages(root, since, until):
    """[(iso_ts, file, text)] you typed inside [since, until], deduped, oldest first. Bad lines are skipped."""
    out, seen = [], set()
    for f in glob.glob(os.path.join(root, "*", "*.jsonl")):
        try:
            if os.path.getmtime(f) < since.timestamp():
                continue
            fh = open(f, errors="ignore")
        except OSError:
            continue
        with fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(d, dict) or d.get("type") != "user" or d.get("isSidechain"):
                    continue
                if d.get("entrypoint") in HEADLESS:
                    continue
                origin = d.get("origin")
                if isinstance(origin, dict) and origin.get("kind") != "human":
                    continue
                ts = d.get("timestamp") or ""
                try:
                    t = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
                except ValueError:
                    continue
                if t < since or t > until:
                    continue
                m = (d.get("message") or {}).get("content")
                parts = [m] if isinstance(m, str) else [b.get("text", "") for b in (m or [])
                                                        if isinstance(b, dict) and b.get("type") == "text"]
                text = re.sub(r"<(system-reminder|pasted_content)\b.*?</\1>", "", "\n".join(parts), flags=re.S).strip()
                if not text or text.startswith(("<", "[Request interrupted", "[Image")) or text.startswith(AUTOMATED):
                    continue
                if len(text) > MAX_TYPED or len(LISTY.findall(text)) >= 5:
                    continue
                if text not in seen:
                    seen.add(text)
                    out.append((ts, os.path.basename(f), text))
    return sorted(out)


def rule_alive(rule):
    """(ok, note): does the rule a theme points at still exist? {file} | {grep, in} | {skill}."""
    rule = rule or {}
    ex = lambda p: os.path.expanduser(p)
    if "file" in rule:
        ok = os.path.exists(ex(rule["file"]))
        return ok, f"file `{rule['file']}`" + ("" if ok else " MISSING")
    if "grep" in rule and "in" in rule:
        try:
            ok = rule["grep"] in open(ex(rule["in"]), errors="ignore").read()
        except OSError:
            ok = False
        return ok, f"`{rule['grep']}` in `{rule['in']}`" + ("" if ok else " MISSING")
    if "skill" in rule:
        ok = os.path.exists(os.path.expanduser(f"~/.claude/skills/{rule['skill']}/SKILL.md"))
        return ok, f"skill `{rule['skill']}`" + ("" if ok else " MISSING")
    return False, "no rule pointer"


def words(text):
    return {w for w in re.findall(r"[a-z][a-z]{4,}", text.lower()) if w not in STOP}


def mine(msgs, themes):
    """-> (by_theme {id: [msg]}, corrections [msg], clusters [(word, [msg])])"""
    by_theme, corrections, unthemed = defaultdict(list), [], []
    pats = [(t, re.compile(t["pattern"], re.I)) for t in themes]
    for msg in msgs:
        cue = bool(CUE.search(msg[2]))
        hit = [t["id"] for t, p in pats if p.search(msg[2]) and (cue or not t.get("needs_cue", True))]
        for tid in hit:
            by_theme[tid].append(msg)
        if hit or cue:
            corrections.append(msg)
        if cue and not hit:
            unthemed.append(msg)
    idx = defaultdict(list)   # a word shared by 2+ unthemed corrections, most shared first, each message used once
    for m in unthemed:
        for w in words(m[2]):
            idx[w].append(m)
    clusters, used = [], set()
    for w, ms in sorted(idx.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        ms = [m for m in ms if m[0] not in used]
        if 2 <= len(ms) <= 6:
            clusters.append((w, ms))
            used.update(m[0] for m in ms)
    return by_theme, corrections, clusters


def short(t, n=110):
    t = " ".join(t.split())
    return t if len(t) <= n else t[: n - 3] + "..."


def draft(label, example=""):
    """A starting line for CLAUDE.md, quoting what you actually typed so you can judge if the theme is real."""
    d = f"Never repeat this mistake: {label.lower().rstrip('.')}. If unsure, stop and ask."
    return d + (f' (you said: "{short(example, 90)}")' if example else "")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Find corrections you repeat to Claude Code and check a rule exists.")
    ap.add_argument("--days", type=float, default=7)
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--themes", default=next((p for p in (HOME_THEMES, os.path.join(HERE, "themes.json"), os.path.join(HERE, "themes.example.json")) if os.path.exists(p))))
    ap.add_argument("--out", help="write the markdown report here (default stdout)")
    ap.add_argument("--json", action="store_true", help="print a json summary instead of the report")
    ap.add_argument("--now", help="ISO time to treat as now (tests)")
    a = ap.parse_args(argv)
    try:
        with open(a.themes) as f:
            themes = json.load(f)["themes"]
    except (OSError, ValueError, KeyError) as e:
        sys.exit(f"cannot read themes file {a.themes}: {e}")
    now = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(dt.timezone.utc)
    msgs = human_messages(a.root, now - dt.timedelta(days=a.days), now)
    by_theme, corr, clusters = mine(msgs, themes)

    rows, gaps = [], []
    for t in themes:
        ok, note = rule_alive(t.get("rule"))
        n = len(by_theme.get(t["id"], []))
        status = "ok" if ok else ("GAP" if n >= 2 else "no rule")
        if status == "GAP":
            gaps.append({"id": t["id"], "label": t["label"], "hits": n, "draft": draft(t["label"], by_theme[t["id"]][-1][2]),
                         "examples": [short(m[2], 140) for m in by_theme[t["id"]][-3:]]})
        rows.append({"id": t["id"], "label": t["label"], "hits": n, "rule": note, "status": status})
    summary = {"window_days": a.days, "messages": len(msgs), "corrections": len(corr),
               "themes": {r["id"]: r["hits"] for r in rows if r["hits"]}, "gaps": gaps,
               "candidates": [w for w, _ in clusters[:10]],
               "recent_corrections": [short(m[2], 160) for m in corr[-60:]]}
    if a.json:
        text = json.dumps(summary)
    else:
        L = [f"# Corrections (last {a.days:g} days)", "",
             f"- Messages you typed: **{len(msgs)}**", f"- Corrections: **{len(corr)}**",
             f"- Gaps (2+ hits, no live rule): **{len(gaps)}**", "",
             "| Theme | Hits | Rule | Status |", "|---|---:|---|---|"]
        L += [f"| {r['label']} | {r['hits']} | {r['rule']} | {r['status']} |" for r in sorted(rows, key=lambda r: -r["hits"])]
        if gaps:
            L += ["", "## Suggested rules (one line each, for your CLAUDE.md)", ""] + sum(([f"- **{g['label']}** ({g['hits']}): {g['draft']}"] + [f'  - "{e}"' for e in g["examples"]] for g in gaps), [])
        L += ["", "## Candidate new themes (corrections that share a word, no theme yet)", ""]
        L += [f"- **{w}** ({len(ms)}): " + " | ".join(f'"{short(m[2], 70)}"' for m in ms[:3]) for w, ms in clusters[:12]] or ["- none"]
        text = "\n".join(L)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
