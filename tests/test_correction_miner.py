"""Tests on synthetic transcripts in a temp dir. Run: python3 -m unittest discover -s tests -v"""
import importlib.util, io, json, os, tempfile, unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("cm", os.environ.get("CM_PATH", os.path.join(HERE, "..", "correction_miner.py")))
cm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cm)
NOW = "2026-06-10T12:00:00+00:00"


def user(text, ts, kind="human"):
    return {"type": "user", "timestamp": ts, "origin": {"kind": kind}, "message": {"role": "user", "content": text}}


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "root", "p"))

    def write(self, rows, raw=()):
        with open(os.path.join(self.d, "root", "p", "s.jsonl"), "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
            for r in raw:
                f.write(r + "\n")

    def run_cli(self, themes, days="7"):
        tf = os.path.join(self.d, "themes.json")
        with open(tf, "w") as f:
            json.dump({"themes": themes}, f)
        buf = io.StringIO()
        with redirect_stdout(buf):
            cm.main(["--root", os.path.join(self.d, "root"), "--themes", tf, "--days", days, "--now", NOW, "--json"])
        return json.loads(buf.getvalue())

    def theme(self, rule):
        return {"id": "spark", "label": "Added sparkle", "pattern": "sparkle", "rule": rule}

    def two_hits(self):
        self.write([user("no, remove the sparkle", "2026-06-09T10:00:00Z"), user("stop adding sparkle", "2026-06-09T11:00:00Z")])

    def test_a_human_correction_counted(self):
        self.write([user("no, that is wrong", "2026-06-09T10:00:00Z")])
        self.assertEqual(self.run_cli([])["corrections"], 1)

    def test_b_assistant_and_automated_ignored(self):
        a = {"type": "assistant", "timestamp": "2026-06-09T10:00:00Z",
             "message": {"content": [{"type": "text", "text": "no, stop, wrong"}]}}
        tool = {"type": "user", "timestamp": "2026-06-09T10:00:00Z", "origin": {"kind": "human"},
                "message": {"content": [{"type": "tool_result", "content": "no, wrong"}]}}
        self.write([a, tool, user("no, stop it", "2026-06-09T10:00:00Z", kind="peer"),
                    user("Base directory for this skill: x no stop", "2026-06-09T10:00:00Z")])
        self.assertEqual(self.run_cli([])["messages"], 0)

    def test_c_old_messages_excluded(self):
        self.write([user("no, wrong", "2026-05-01T10:00:00Z"), user("no, wrong again", "2026-06-09T10:00:00Z")])
        self.assertEqual(self.run_cli([])["messages"], 1)
        self.assertEqual(self.run_cli([], days="60")["messages"], 2)

    def test_d_gap_when_rule_missing_not_when_present(self):
        self.two_hits()
        s = self.run_cli([self.theme({"file": os.path.join(self.d, "nope")})])
        self.assertEqual([g["id"] for g in s["gaps"]], ["spark"])
        self.assertIn("added sparkle", s["gaps"][0]["draft"])
        rule = os.path.join(self.d, "rule.md")
        with open(rule, "w") as f:
            f.write("x")
        self.assertEqual(self.run_cli([self.theme({"file": rule})])["gaps"], [])

    def test_e_grep_pointer(self):
        self.two_hits()
        md = os.path.join(self.d, "CLAUDE.md")
        with open(md, "w") as f:
            f.write("# rules\n- no sparkle\n")
        self.assertEqual(self.run_cli([self.theme({"grep": "no sparkle", "in": md})])["gaps"], [])
        self.assertEqual(len(self.run_cli([self.theme({"grep": "absent text", "in": md})])["gaps"]), 1)

    def test_f_unthemed_repeats_cluster(self):
        self.write([user("no, remove the confetti", "2026-06-09T10:00:00Z"), user("stop the confetti please", "2026-06-09T11:00:00Z")])
        self.assertEqual(self.run_cli([])["candidates"], ["confetti"])

    def test_g_malformed_lines_skipped(self):
        self.write([user("no, wrong", "2026-06-09T10:00:00Z")], raw=["{not json", "", "[1,2]", '{"type":"user","timestamp":"bad"}'])
        self.assertEqual(self.run_cli([])["corrections"], 1)

    def test_h_pastes_headless_and_lists_ignored(self):
        lyrics = "no stop " + " ".join(f"{i}. Line of a song" for i in range(1, 7))
        headless = dict(user("no, wrong", "2026-06-09T10:00:00Z"), entrypoint="sdk-cli")
        self.write([headless, user(lyrics, "2026-06-09T10:00:00Z"), user("x" * 1600 + " no wrong", "2026-06-09T10:00:00Z"),
                    user("<pasted_content>no, stop, wrong</pasted_content>", "2026-06-09T10:00:00Z"),
                    user("Task: no wrong", "2026-06-09T10:00:00Z")])
        self.assertEqual(self.run_cli([])["messages"], 0)

    def test_i_plain_i_said_is_not_a_correction(self):
        self.write([user("I said I want 15,000 for the trip", "2026-06-09T10:00:00Z")])
        self.assertEqual(self.run_cli([])["corrections"], 0)

    def test_j_gap_quotes_real_examples(self):
        self.two_hits()
        g = self.run_cli([self.theme({})])["gaps"][0]
        self.assertIn("stop adding sparkle", g["draft"])
        self.assertEqual(len(g["examples"]), 2)


if __name__ == "__main__":
    unittest.main()
