"""`ledger spend`: a run's spend entries, added up, against its charter budget."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from helpers import T0  # also puts src on the path
from test_cli import run_cli

from agent_ledger.entry import AgentActor, EntryType, HumanActor, next_entry
from agent_ledger.run import append, init_run, repo_sink
from agent_ledger.spend import total_spend, unrecorded_spend

RUN = "2026-11-14-budget"
AGENT = AgentActor("beau-agent@claude-code#70d5", "lyddonb@github", "claude-code", "opus", "70d5ca84")
CHARTER = "---\nbudget: {usd: 10, tokens: 1000, wall_clock: 1h, max_parallel_agents: 1}\n---\n"


class SpendCliTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.sink = repo_sink(self.root)
        init_run(self.sink, RUN, actor=HumanActor("lyddonb", "lyddonb@github"), why="test")
        (self.sink.run_dir(RUN) / "charter.md").write_text(CHARTER)

    def spend(self, **data):
        append(self.sink, RUN, actor=AGENT, type=EntryType.SPEND, summary="unit spend", why="w", data=data)

    def check(self):
        return run_cli("spend", RUN, "--root", self.root)

    def test_entries_add_up_and_under_budget_exits_0_with_what_is_left(self):
        self.spend(usd_micros=2_500_000, tokens=100, estimate=True)
        self.spend(usd_micros=1_250_000, tokens=50)
        code, out, err = self.check()
        self.assertEqual(code, 0, out + err)
        self.assertIn("2 spend entries, 1 estimated", out)
        self.assertIn("usd    $3.75 used of $10.00, $6.25 left", out)
        self.assertIn("tokens 150 used of 1,000, 850 left", out)

    def test_exactly_at_the_usd_limit_exits_1(self):
        self.spend(usd_micros=4_000_000)
        self.spend(usd_micros=6_000_000)
        code, out, _ = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("usd    $10.00 used of $10.00: $0.00 over", out)
        self.assertIn("LIMIT REACHED: usd", out)

    def test_over_the_token_limit_alone_exits_1(self):
        self.spend(usd_micros=1, tokens=600)
        self.spend(usd_micros=1, tokens=600)
        code, out, _ = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("tokens 1,200 used of 1,000: 200 over", out)
        self.assertIn("LIMIT REACHED: tokens", out)
        self.assertNotIn("usd and", out)

    def test_no_charter_reports_totals_and_exits_0(self):
        (self.sink.run_dir(RUN) / "charter.md").unlink()
        self.spend(usd_micros=99_000_000)
        code, out, _ = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("$99.00 used; no limit in the charter", out)
        self.assertIn("no charter.md", out)

    def test_a_broken_chain_exits_1_without_a_total(self):
        self.spend(usd_micros=1)
        ledger = self.sink.run_dir(RUN) / "ledger.jsonl"
        ledger.write_bytes(ledger.read_bytes().replace(b"unit spend", b"unit spenT"))
        code, out, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("fails verify", err)
        self.assertNotIn("used", out)

    def test_an_unreadable_charter_exits_2(self):
        (self.sink.run_dir(RUN) / "charter.md").write_text("no front matter\n")
        code, _, err = self.check()
        self.assertEqual(code, 2)
        self.assertIn("front matter", err)


class AppendSpendReportTest(unittest.TestCase):
    """A run's close once recorded the whole run's spend as its last entry. Entries add up, so the
    sum overstated the run and passed the budget, and the writer saw only "appended seq N"."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.sink = repo_sink(self.root)
        init_run(self.sink, RUN, actor=HumanActor("lyddonb", "lyddonb@github"), why="test")
        (self.sink.run_dir(RUN) / "charter.md").write_text(CHARTER)

    def append_spend(self, **data):
        return run_cli("append", "--root", self.root, "--run", RUN, "--actor", json.dumps(AGENT.to_wire()),
                       "--type", "spend", "--summary", "unit spend", "--why", "w", "--data", json.dumps(data))

    def test_a_running_total_shows_the_overstated_sum_against_the_budget_when_written(self):
        self.append_spend(usd_micros=3_000_000, tokens=100, estimate=True)
        self.append_spend(usd_micros=4_000_000, tokens=100, estimate=True,
                          run_total_usd_micros=7_000_000, run_total_tokens=200)
        code, out, err = self.append_spend(
            usd_micros=9_000_000, tokens=250, estimate=True,
            by_phase={"one": {"usd_micros": 3_000_000}, "two": {"usd_micros": 4_000_000},
                      "close": {"usd_micros": 2_000_000}})
        self.assertEqual(code, 0, "the entry is valid and written; the report informs, it doesn't refuse: " + err)
        self.assertIn("appended", out)
        self.assertIn("usd    $16.00 used of $10.00: $6.00 over", out,
                      "the writer sees the sum `ledger spend` will report, not the figure they typed")
        self.assertIn("LIMIT REACHED: usd", out)
        self.assertIn("seq 4 adds $9.00 to the $7.00 in 2 earlier spend entries", out,
                      "it says what is already recorded, so a total that repeats it shows")

    def test_an_increment_under_budget_reports_what_is_left(self):
        self.append_spend(usd_micros=1_000_000, tokens=10)
        code, out, err = self.append_spend(usd_micros=5_000_000, tokens=20)
        self.assertEqual(code, 0, err)
        self.assertIn("seq 3 adds $5.00 to the $1.00 in 1 earlier spend entry", out)
        self.assertIn("usd    $6.00 used of $10.00, $4.00 left", out)
        self.assertNotIn("LIMIT REACHED", out)

    def test_the_first_spend_entry_has_no_earlier_one_to_name(self):
        code, out, err = self.append_spend(usd_micros=1_000_000)
        self.assertEqual(code, 0, err)
        self.assertIn("usd    $1.00 used of $10.00, $9.00 left", out)
        self.assertNotIn("earlier spend", out)

    def test_an_unreadable_charter_still_writes_the_entry_and_says_why_no_check(self):
        (self.sink.run_dir(RUN) / "charter.md").write_text("no front matter\n")
        code, out, err = self.append_spend(usd_micros=1_000_000)
        self.assertEqual(code, 0, err)
        self.assertIn("appended", out)
        self.assertIn("front matter", err)
        self.assertEqual(len([e for e in self.sink.read(RUN).entries if e.type is EntryType.SPEND]), 1)

    def test_other_entry_types_print_only_the_appended_line(self):
        code, out, _ = run_cli("append", "--root", self.root, "--run", RUN, "--actor",
                               json.dumps(AGENT.to_wire()), "--type", "lesson", "--summary", "s", "--why", "w")
        self.assertEqual(code, 0)
        self.assertEqual(out.count("\n"), 1, out)


class SpendModelTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.sink = repo_sink(self.root)
        init_run(self.sink, RUN, actor=HumanActor("lyddonb", "lyddonb@github"), why="test")

    def add(self, t, **data):
        append(self.sink, RUN, actor=AGENT, type=t, summary=t.value, why="w", data=data)
        return self.sink.read(RUN).entries

    def test_entries_written_before_the_rule_are_skipped_by_seq(self):
        # append refuses this shape now; next_entry builds it as the M0 run did (its seq 19).
        entries = self.add(EntryType.SPEND, usd_micros=5)
        old = next_entry(entries[-1].head, now=T0, actor=AGENT, type=EntryType.SPEND, summary="fix",
                         why="w", data={"corrects": [2]})
        total = total_spend([*entries, old])
        self.assertEqual((total.usd_micros, total.entries, total.skipped), (5, 1, (old.seq,)))

    def test_unrecorded_spend_names_the_last_verification_without_spend_after_it(self):
        self.assertIsNone(unrecorded_spend(self.sink.read(RUN).entries), "no verification yet")
        entries = self.add(EntryType.VERIFICATION)
        self.assertEqual(unrecorded_spend(entries).seq, 2)
        self.assertIsNone(unrecorded_spend(self.add(EntryType.SPEND, usd_micros=1)))
        self.assertEqual(unrecorded_spend(self.add(EntryType.VERIFICATION)).seq, 4)


if __name__ == "__main__":
    unittest.main()
