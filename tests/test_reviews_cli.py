"""`ledger reviews` (S3 "Review entries"): the table of a run's marked reviews, the comparison with its
charter's review plan, the exit codes, and the warning `ledger seal` gives when the plan is not met."""
import hashlib
import json
import random
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from helpers import T0  # also puts src on the path
from test_charter import charter_text
from test_cli import run_cli
from test_receipt import HOSTILE, split_cells
from test_review import AGENT, RUN, decision, lens
from test_seal import GitRepo, RUN_A

from agent_ledger.entry import EntryType, HumanActor, next_entry
from agent_ledger.run import append, init_run, repo_sink

ANTHROPIC = {"model": "claude-opus-4-7", "family": "anthropic", "tool": "claude-code"}
OPENAI = {"model": "gpt-5", "family": "openai", "tool": "codex"}


def charter(run=RUN, tier=2, lenses="correctness, security", decision_review="false", reviews=4, drop=()):
    return charter_text({
        "run_id": run, "tier": str(tier),
        "review": f"{{lenses: [{lenses}], decision_review: {decision_review}}}",
        "estimate": f"{{usd: 25, tokens: 3500000, wall_clock: 3h, calls: {{rollouts: 0, reviews: {reviews}}}}}",
    }, drop=drop)


def write_charter(sink, run, text, approve=True):
    path = sink.run_dir(run) / "charter.md"
    path.write_text(text)
    if approve:
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        append(sink, run, actor=HumanActor("lyddonb", "lyddonb@github"), type=EntryType.APPROVAL,
               summary="approved", why="w", data={"charter_sha256": sha, "self_typed": True})


class ReviewsTestCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.sink = repo_sink(self.root)
        init_run(self.sink, RUN, actor=HumanActor("lyddonb", "lyddonb@github"), why="test")

    def charter(self, text, approve=True):
        write_charter(self.sink, RUN, text, approve)

    def add(self, review, type=EntryType.REVIEW):
        return append(self.sink, RUN, actor=AGENT, type=type, summary="review ran", why="w",
                      data={"review": review})

    def write_raw(self, data, type=EntryType.REVIEW):
        head = self.sink.read(RUN).entries[-1].head
        self.sink.write(next_entry(head, now=T0, actor=AGENT, type=type, summary="old", why="w", data=data))

    def reviews(self):
        return run_cli("reviews", RUN, "--root", self.root)

    def plan_lines(self):
        code, out, err = self.reviews()
        return code, [l for l in out.splitlines() if l.startswith("- ")], out, err

    def meet_a_tier_2_plan(self):
        self.add(lens(lenses=["correctness"], **ANTHROPIC))
        self.add(lens(lenses=["security"], **OPENAI))


class TableTest(ReviewsTestCase):
    def test_one_row_per_valid_marked_review_in_seq_order(self):
        self.add(lens(phase="unit 1", findings=3, open=1, **ANTHROPIC))
        self.add(decision(**OPENAI))
        code, out, err = self.reviews()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.splitlines(), [
            "| Seq | Kind | Lenses | Model | Family | Tool | Phase | Findings | Open |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
            "| 2 | lens | `correctness, security` | `claude-opus-4-7` | `anthropic` | `claude-code` "
            "| `unit 1` | 3 | 1 |",
            "| 3 | decision |  | `gpt-5` | `openai` | `codex` |  |  |  |",
            "",
            "no review plan to compare with: the run has no charter with a review map"])

    def test_no_marked_review_prints_the_sentence_not_a_table(self):
        code, out, _ = self.reviews()
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith(f"{RUN}: no marked reviews\n"), out)
        self.assertNotIn("Seq", out)

    def test_unmarked_and_rule_breaking_entries_are_named_on_stderr_and_not_counted(self):
        self.add(lens(**ANTHROPIC))
        self.write_raw({"review": {"kind": "plan"}})
        self.write_raw({"verdict": "ok"})
        self.write_raw({"review": None})
        code, out, err = self.reviews()
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[:4], [
            "| Seq | Kind | Lenses | Model | Family | Tool | Phase | Findings | Open |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
            "| 2 | lens | `correctness, security` | `claude-opus-4-7` | `anthropic` | `claude-code` |  |  |  |",
            ""])
        self.assertEqual(err, "note: not counted, data.review breaks the rules: seq 3, 5\n"
                              "note: not counted, no data.review: seq 4\n")

    def test_a_verification_entry_with_a_review_key_is_ignored(self):
        self.add(lens(**ANTHROPIC), type=EntryType.VERIFICATION)
        self.write_raw({"review": {"kind": "plan"}}, type=EntryType.DECISION)
        code, out, err = self.reviews()
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.startswith(f"{RUN}: no marked reviews\n"), out)


class PlanTest(ReviewsTestCase):
    def test_a_tier_2_run_that_meets_its_plan_exits_0_with_every_line_ok(self):
        self.charter(charter())
        self.meet_a_tier_2_plan()
        code, lines, _, err = self.plan_lines()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(len(lines), 3)
        self.assertTrue(all(l.startswith("- ok:") for l in lines[:2]), lines)
        self.assertTrue(lines[2].startswith("- count:"), lines)

    def test_a_planned_lens_never_reviewed_is_named(self):
        self.charter(charter(lenses="correctness, security, operability, cost"))
        self.meet_a_tier_2_plan()
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 1)
        self.assertEqual(lines[0], "- missing: lenses never reviewed: `operability`, `cost`")
        self.assertTrue(lines[1].startswith("- ok:"), lines)

    def test_one_family_is_missing_at_tier_2_and_3_and_named(self):
        for tier in (2, 3):
            with self.subTest(tier=tier):
                self.charter(charter(tier=tier, lenses="correctness"))
                self.add(lens(lenses=["correctness"], **ANTHROPIC))
                code, lines, _, _ = self.plan_lines()
                self.assertEqual(code, 1)
                self.assertIn(f"- missing: 1 model family among lens reviews: `anthropic`; tier {tier} needs 2",
                              lines)

    def test_a_decision_review_does_not_count_as_a_family(self):
        self.charter(charter(lenses="correctness"))
        self.add(lens(lenses=["correctness"], **ANTHROPIC))
        self.add(decision(**OPENAI))
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 1)
        self.assertTrue(lines[1].startswith("- missing: 1 model family"), lines)

    def test_tier_1_does_not_need_two_families(self):
        self.charter(charter(tier=1, lenses="correctness"))
        self.add(lens(lenses=["correctness"], **ANTHROPIC))
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 0)
        self.assertEqual(len(lines), 2)
        self.assertNotIn("famil", "\n".join(lines))

    def test_decision_review_true_with_none_recorded_is_missing(self):
        self.charter(charter(decision_review="true"))
        self.meet_a_tier_2_plan()
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 1)
        self.assertIn("- missing: no decision review recorded", lines)

    def test_a_decision_review_for_a_run_with_no_phase_is_enough(self):
        self.charter(charter(decision_review="true"))
        self.meet_a_tier_2_plan()
        self.add(decision(**OPENAI))
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 0, lines)
        self.assertTrue(all(l.startswith(("- ok:", "- count:")) for l in lines), lines)

    def test_a_phase_with_lens_reviews_needs_a_decision_review_with_exactly_that_phase(self):
        self.charter(charter(decision_review="true"))
        self.add(lens(lenses=["correctness"], phase="unit 1", **ANTHROPIC))
        self.add(lens(lenses=["security"], phase="unit 2", **OPENAI))
        self.add(decision(phase="unit 1", **OPENAI))
        self.add(decision(phase="Unit 2", **OPENAI))
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 1)
        self.assertIn("- missing: no decision review for phase: `unit 2`", lines)
        self.add(decision(phase="unit 2", **OPENAI))
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 0, lines)

    def test_a_decision_review_with_no_phase_does_not_cover_a_named_phase(self):
        self.charter(charter(decision_review="true"))
        self.add(lens(lenses=["correctness"], phase="unit 1", **ANTHROPIC))
        self.add(lens(lenses=["security"], **OPENAI))
        self.add(decision(**OPENAI))
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 1)
        self.assertIn("- missing: no decision review for phase: `unit 1`", lines)

    def test_lens_reviews_with_no_phase_plus_one_phased_decision_review_pass(self):
        self.charter(charter(decision_review="true"))
        self.meet_a_tier_2_plan()
        self.add(decision(phase="unit 1", **OPENAI))
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 0, lines)

    def test_decision_review_false_asks_for_none(self):
        self.charter(charter(decision_review="false"))
        self.meet_a_tier_2_plan()
        _, lines, _, _ = self.plan_lines()
        self.assertFalse([l for l in lines if "decision" in l], lines)

    def test_the_count_line_prints_and_a_mismatch_does_not_change_the_exit_code(self):
        self.charter(charter(reviews=9))
        self.meet_a_tier_2_plan()
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 0)
        self.assertEqual(lines[-1], "- count: 2 marked reviews recorded, 9 planned in estimate.calls.reviews")

    def test_the_count_line_without_a_planned_figure(self):
        self.charter(charter(tier=1, lenses="correctness"))
        text = (self.sink.run_dir(RUN) / "charter.md").read_text()
        (self.sink.run_dir(RUN) / "charter.md").write_text(
            re.sub(r"^estimate:.*\n", "", text, flags=re.M))
        self.add(lens(lenses=["correctness"], **ANTHROPIC))
        code, lines, _, _ = self.plan_lines()
        self.assertEqual((code, lines[-1]), (0, "- count: 1 marked review recorded"))

    def test_rule_breaking_and_unmarked_entries_do_not_satisfy_the_plan(self):
        self.charter(charter(lenses="correctness"))
        self.add(lens(lenses=["correctness"], **ANTHROPIC))
        self.write_raw({"review": {"kind": "lens", "lenses": ["correctness"], "model": "x", "family": "OpenAI",
                                   "tool": "t"}})
        self.write_raw({})
        code, lines, _, err = self.plan_lines()
        self.assertEqual(code, 1)
        self.assertTrue(lines[1].startswith("- missing: 1 model family"), lines)
        self.assertIn("seq 4", err)
        self.assertIn("seq 5", err)

    def test_a_charter_with_no_review_map_has_no_plan(self):
        self.charter(charter(drop=("review",)))
        code, out, _ = self.reviews()
        self.assertEqual(code, 0)
        self.assertIn("no review plan to compare with", out)
        self.assertNotIn("- ", out)

    def test_no_charter_exits_0_with_the_no_plan_line(self):
        code, out, _ = self.reviews()
        self.assertEqual(code, 0)
        self.assertIn("no review plan to compare with", out)

    def test_charter_text_cannot_add_markup(self):
        self.charter(charter(lenses='"a`b|c", correctness'))
        self.add(lens(lenses=["correctness"], **ANTHROPIC))
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 1)
        self.assertEqual(lines[0], "- missing: lenses never reviewed: ``a`b|c``")


class FailureTest(ReviewsTestCase):
    def test_an_unparseable_charter_exits_2_with_its_error(self):
        self.charter("no front matter\n")
        self.add(lens(**ANTHROPIC))
        code, out, err = self.reviews()
        self.assertEqual(code, 2)
        self.assertIn("ledger reviews:", err)
        self.assertIn("---", err)

    def test_a_run_that_fails_verify_exits_1_without_a_table(self):
        self.add(lens(**ANTHROPIC))
        ledger = self.sink.run_dir(RUN) / "ledger.jsonl"
        ledger.write_bytes(ledger.read_bytes().replace(b"review ran", b"review ron"))
        code, out, err = self.reviews()
        self.assertEqual(code, 1)
        self.assertIn("fails verify", err)
        self.assertNotIn("Seq", out)

    def test_an_unknown_run_exits_2(self):
        code, out, err = run_cli("reviews", "2026-01-01-nope", "--root", self.root)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("ledger reviews:", err)


class SealWarningTest(unittest.TestCase):
    def setUp(self):
        self.repo = GitRepo(self)
        self.actor = json.dumps(AGENT.to_wire())
        self.repo.start(RUN_A)

    def seal(self, charter_file=None, *reviews):
        if charter_file is not None:
            write_charter(self.repo.sink, RUN_A, charter_file)
        for review in reviews:
            append(self.repo.sink, RUN_A, actor=AGENT, type=EntryType.REVIEW, summary="r", why="w",
                   data={"review": review})
        self.repo.commit()
        return run_cli("seal", RUN_A, "--actor", self.actor, "--root", self.repo.root)

    def test_a_missing_planned_lens_warns_and_the_run_still_seals(self):
        code, out, err = self.seal(charter(RUN_A, lenses="correctness, security"),
                                   lens(lenses=["correctness"], **ANTHROPIC), lens(lenses=["correctness"], **OPENAI))
        self.assertEqual(code, 0, err)
        self.assertIn("sealed", out)
        warnings = [l for l in err.splitlines() if "review plan" in l]
        self.assertEqual(len(warnings), 1, err)
        self.assertTrue(warnings[0].startswith("warning:"), warnings)
        self.assertIn("lenses never reviewed: `security`", warnings[0])

    def test_the_warning_names_what_reviews_prints(self):
        _, _, err = self.seal(charter(RUN_A, lenses="correctness, security"), lens(lenses=["correctness"], **ANTHROPIC))
        _, out, _ = run_cli("reviews", RUN_A, "--root", self.repo.root)
        missing = [l[len("- missing: "):] for l in out.splitlines() if l.startswith("- missing:")]
        self.assertEqual(len(missing), 2)
        warnings = err.splitlines()
        self.assertEqual(len(warnings), 2, err)
        for text in missing:
            self.assertIn(f"warning: {RUN_A}: review plan: {text}", warnings)

    def test_no_warning_when_the_plan_is_met(self):
        code, out, err = self.seal(charter(RUN_A, lenses="correctness"),
                                   lens(lenses=["correctness"], **ANTHROPIC), lens(lenses=["correctness"], **OPENAI))
        self.assertEqual(code, 0, err)
        self.assertNotIn("review plan", err)

    def test_no_warning_without_a_charter_or_a_review_map(self):
        code, _, err = self.seal()
        self.assertEqual(code, 0, err)
        self.assertNotIn("review plan", err)

    def test_no_warning_for_a_charter_with_no_review_map(self):
        code, _, err = self.seal(charter(RUN_A, drop=("review",)))
        self.assertEqual(code, 0, err)
        self.assertNotIn("review plan", err)

    def test_an_unreadable_charter_does_not_stop_the_seal(self):
        code, out, err = self.seal("no front matter\n")
        self.assertEqual(code, 0, err)
        self.assertIn("sealed", out)
        self.assertEqual(err.count("\n"), 1, err)
        self.assertRegex(err, r"^warning: the charter can't be read \(.*---.*\), so the review plan was not checked\n$")

    def test_a_charter_that_is_a_directory_or_has_no_permission_still_seals_with_a_warning(self):
        path = self.repo.sink.run_dir(RUN_A) / "charter.md"
        path.mkdir()
        (path / "x").write_text("x")
        code, out, err = self.seal()
        self.assertEqual(code, 0, err)
        self.assertRegex(err, r"^warning: the charter can't be read \(.*\), so the review plan was not checked\n$")

    def test_an_unreadable_file_still_seals_with_a_warning(self):
        path = self.repo.sink.run_dir(RUN_A) / "charter.md"
        path.write_text(charter(RUN_A))
        self.repo.commit()
        path.chmod(0)
        self.addCleanup(path.chmod, 0o644)
        code, out, err = run_cli("seal", RUN_A, "--actor", self.actor, "--root", self.repo.root)
        self.assertEqual(code, 0, err)
        self.assertIn("the charter can't be read (", err)
        self.assertIn("so the review plan was not checked", err)

    def test_each_missing_check_is_its_own_warning_line(self):
        code, out, err = self.seal(charter(RUN_A, lenses="correctness, security"),
                                   lens(lenses=["correctness"], **ANTHROPIC))
        self.assertEqual(code, 0, err)
        self.assertEqual(err.splitlines(), [
            f"warning: {RUN_A}: review plan: lenses never reviewed: `security`",
            f"warning: {RUN_A}: review plan: 1 model family among lens reviews: `anthropic`; tier 2 needs 2"])

    def test_a_retry_that_only_indexes_the_seal_warns_again(self):
        self.seal(charter(RUN_A, lenses="correctness, security"), lens(lenses=["correctness"], **ANTHROPIC))
        index = self.repo.root / ".audit" / "INDEX.jsonl"
        index.write_bytes(b"")
        code, out, err = run_cli("seal", RUN_A, "--actor", self.actor, "--root", self.repo.root)
        self.assertEqual(code, 0, err)
        self.assertIn("added its line", out)
        self.assertIn(f"warning: {RUN_A}: review plan: lenses never reviewed: `security`", err.splitlines())

    def test_a_run_that_is_already_sealed_and_indexed_warns_again(self):
        self.seal(charter(RUN_A, lenses="correctness, security"), lens(lenses=["correctness"], **ANTHROPIC))
        code, out, err = run_cli("seal", RUN_A, "--actor", self.actor, "--root", self.repo.root)
        self.assertEqual(code, 0, err)
        self.assertIn("nothing to do", out)
        self.assertIn(f"warning: {RUN_A}: review plan: lenses never reviewed: `security`", err.splitlines())

    def test_a_charter_edited_after_approval_warns_at_the_seal(self):
        write_charter(self.repo.sink, RUN_A, charter(RUN_A, lenses="correctness"))
        (self.repo.sink.run_dir(RUN_A) / "charter.md").write_text(charter(RUN_A, lenses="correctness, cost"))
        code, out, err = self.seal(None, lens(lenses=["correctness", "cost"], **ANTHROPIC),
                                   lens(lenses=["correctness"], **OPENAI))
        self.assertEqual(code, 0, err)
        self.assertEqual(err.splitlines(), [
            f"warning: {RUN_A}: review plan: the charter is not approved as it stands (edited since it was approved)"])


class UnreadablePlanTest(ReviewsTestCase):
    def plan(self, tier="2", review="{lenses: [correctness], decision_review: false}"):
        self.charter(charter_text({"run_id": RUN, "tier": tier, "review": review}))
        self.meet_a_tier_2_plan()
        return self.plan_lines()

    def test_a_value_the_reader_does_not_understand_is_a_failed_check_not_a_dropped_rule(self):
        cases = [
            ("tier", dict(tier='"2"'), "tier"),
            ("tier 4", dict(tier="4"), "tier"),
            ("decision_review", dict(review='{lenses: [correctness], decision_review: "true"}'), "review.decision_review"),
            ("scalar lenses", dict(review="{lenses: correctness, decision_review: false}"), "review.lenses"),
            ("mixed lenses", dict(review="{lenses: [1, correctness], decision_review: false}"), "review.lenses"),
        ]
        for label, kwargs, key in cases:
            with self.subTest(label):
                code, lines, _, err = self.plan(**kwargs)
                self.assertEqual(code, 1, lines)
                self.assertEqual(lines[0], f"- missing: the charter's review plan can't be read: {key}")

    def test_a_planned_figure_that_is_not_an_integer_stays_absent(self):
        self.charter(charter(reviews='"many"'))
        self.meet_a_tier_2_plan()
        code, lines, _, _ = self.plan_lines()
        self.assertEqual((code, lines[-1]), (0, "- count: 2 marked reviews recorded"))

    def test_a_lens_named_twice_is_named_once(self):
        self.charter(charter(lenses="correctness, security, cost, cost, security"))
        self.meet_a_tier_2_plan()
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 1)
        self.assertEqual(lines[0], "- missing: lenses never reviewed: `cost`")


class ApprovalTest(ReviewsTestCase):
    def test_a_charter_weakened_after_approval_is_a_failed_check(self):
        self.charter(charter(lenses="correctness, security, operability"))
        self.add(lens(lenses=["correctness", "security", "operability"], **ANTHROPIC))
        self.add(lens(lenses=["correctness"], **OPENAI))
        self.assertEqual(self.reviews()[0], 0)
        self.charter(charter(lenses="correctness"), approve=False)
        self.charter(charter(lenses="correctness", decision_review="false"), approve=False)
        code, lines, _, _ = self.plan_lines()
        self.assertEqual(code, 1)
        self.assertEqual(lines[0], "- missing: the charter is not approved as it stands (edited since it was approved)")

    def test_a_charter_never_approved_is_a_failed_check_at_tier_2_and_3(self):
        for tier in (2, 3):
            with self.subTest(tier=tier):
                self.charter(charter(tier=tier, lenses="correctness"), approve=False)
                self.add(lens(lenses=["correctness"], **ANTHROPIC))
                self.add(lens(lenses=["correctness"], **OPENAI))
                code, lines, _, _ = self.plan_lines()
                self.assertEqual(code, 1)
                self.assertEqual(lines[0], "- missing: the charter is not approved as it stands (never approved)")

    def test_tier_1_and_a_charter_with_no_review_map_need_no_approval(self):
        self.charter(charter(tier=1, lenses="correctness"), approve=False)
        self.add(lens(lenses=["correctness"], **ANTHROPIC))
        self.assertEqual(self.plan_lines()[0], 0)
        self.charter(charter(drop=("review",)), approve=False)
        code, out, _ = self.reviews()
        self.assertEqual(code, 0)
        self.assertIn("no review plan to compare with", out)


class CharterFileTest(ReviewsTestCase):
    def test_a_dangling_symlink_named_charter_md_exits_2(self):
        (self.sink.run_dir(RUN) / "charter.md").symlink_to(self.root / "nowhere.md")
        code, out, err = self.reviews()
        self.assertEqual((code, out), (2, ""))
        self.assertIn("symlink", err)

    def test_a_directory_named_charter_md_exits_2(self):
        (self.sink.run_dir(RUN) / "charter.md").mkdir()
        code, out, err = self.reviews()
        self.assertEqual((code, out), (2, ""))
        self.assertIn("ledger reviews:", err)


class ImportedTest(ReviewsTestCase):
    def test_an_imported_review_is_marked_in_the_seq_cell_and_still_counts(self):
        self.charter(charter(tier=1, lenses="correctness"))
        self.write_raw({"review": lens(lenses=["correctness"], **ANTHROPIC), "imported": {"from": "decisions.tsv"}})
        code, out, err = self.reviews()
        self.assertEqual((code, err), (0, ""))
        self.assertIn("| 3, imported | lens |", out)
        self.assertIn("- ok: every planned lens was reviewed: `correctness`", out)


class AfterSealTest(unittest.TestCase):
    def test_a_review_written_after_the_seal_is_not_counted_and_is_named(self):
        repo = GitRepo(unittest.TestCase())
        self.addCleanup(shutil.rmtree, repo.root)
        repo.start(RUN_A)
        write_charter(repo.sink, RUN_A, charter(RUN_A, tier=1, lenses="correctness, security"))
        append(repo.sink, RUN_A, actor=AGENT, type=EntryType.REVIEW, summary="r", why="w",
               data={"review": lens(lenses=["correctness"], **ANTHROPIC)})
        repo.commit()
        actor = json.dumps(AGENT.to_wire())
        self.assertEqual(run_cli("seal", RUN_A, "--actor", actor, "--root", repo.root)[0], 0)
        head = repo.sink.read(RUN_A).entries[-1].head
        repo.sink.write(next_entry(head, now=T0, actor=AGENT, type=EntryType.REVIEW, summary="late", why="w",
                                   data={"review": lens(lenses=["security"], **OPENAI)}))
        code, out, err = run_cli("reviews", RUN_A, "--root", repo.root)
        seqs = [e.seq for e in repo.sink.read(RUN_A).entries]
        self.assertEqual(code, 1, (out, err))
        self.assertIn("- missing: lenses never reviewed: `security`", out)
        self.assertNotIn("gpt-5", out)
        self.assertIn(f"note: not counted, entry after the seal: seq {seqs[-1]}", err)


def decode_spans(text):
    """The source texts of `text`, which is code spans joined by ', '."""
    out, pos = [], 0
    while True:
        fence = re.compile(r"`+").match(text, pos)
        close = next(c for c in re.finditer(r"`+", text[fence.end():]) if len(c.group()) == len(fence.group()))
        body = text[fence.end():fence.end() + close.start()]
        if len(body) > 1 and body[0] == body[-1] == " " and body.strip():
            body = body[1:-1]
        out.append("" if body == '""' else body.replace("\\u0020", " "))
        pos = fence.end() + close.end()
        if pos == len(text):
            return out
        assert text.startswith(", ", pos), text
        pos += 2


LENS_TEXT = ["a|b", "||", "`", "``x`", "x`", "`x", " lead", "trail ", "  both  ", "   ", "", "<b>", "@o",
             "two words", "x | `y` | z", "| 9 | lens |"]
PHASE_TEXT = ["a|b", "||", "`", "``x`", "x`", "`x", "<b>", "@o", "two words", "x | `y` | z", "| 9 | lens |", "a  b"]


class HostileListLinesTest(ReviewsTestCase):
    def test_each_list_line_is_one_item_and_its_spans_decode_to_the_source(self):
        for seed in range(40):
            rng = random.Random(seed)
            with self.subTest(seed=seed):
                self.setUp()
                lenses = list(dict.fromkeys(rng.choice(LENS_TEXT) for _ in range(rng.randint(1, 4))))
                phases = sorted({rng.choice(PHASE_TEXT) for _ in range(rng.randint(1, 3))})
                quoted = ", ".join('"' + l + '"' for l in lenses)
                self.charter(charter(lenses=quoted, decision_review="true"))
                for phase in phases:
                    self.add(lens(lenses=["correctness"], phase=phase, **ANTHROPIC))
                code, out, err = self.reviews()
                self.assertEqual(code, 1, err)
                plan = out.split("\n\n", 1)[1].splitlines()
                self.assertTrue(all(l.startswith("- ") for l in plan), plan)
                never = next(l for l in plan if l.startswith("- missing: lenses never reviewed: "))
                self.assertEqual(decode_spans(never[len("- missing: lenses never reviewed: "):]), lenses)
                none = next(l for l in plan if l.startswith("- missing: no decision review for phase: "))
                self.assertEqual(decode_spans(none[len("- missing: no decision review for phase: "):]), phases)
                self.assertEqual(len(plan), 4, plan)


SAFE = ["a|b", "||", "`", "``x`", "x`", "<script>alert(1)</script>", "@octocat", "back\\", "\\|", "\\\\|",
        "| 9 | lens |", "[l](http://x)", "*b* _i_ # h", "![i](http://x/y.png)", "two words", "plain"]
INVISIBLE = ["\n", "\r\n", "\t", "\x00", "\x1b[31m", "\u202eflip", "\u3164", "\u2028", "\u0336", "\x85"]


def piece(rng, invisible):
    parts = [rng.choice(SAFE) for _ in range(rng.randint(1, 3))]
    if invisible:
        parts.insert(rng.randint(0, len(parts)), rng.choice(INVISIBLE))
    return "x" + "".join(parts) + "x"


class HostileTextPropertyTest(unittest.TestCase):
    SEEDS = range(40)
    CASES = 5

    def test_the_table_has_exactly_the_expected_rows_and_columns(self):
        for seed in self.SEEDS:
            rng = random.Random(seed)
            for case in range(self.CASES):
                with self.subTest(seed=seed, case=case):
                    root = Path(tempfile.mkdtemp())
                    self.addCleanup(shutil.rmtree, root)
                    sink = repo_sink(root)
                    init_run(sink, RUN, actor=HumanActor("lyddonb", "lyddonb@github"), why="test")
                    shown = []
                    for _ in range(rng.randint(1, 6)):
                        hidden = rng.random() < 0.3
                        review = {"kind": rng.choice(["lens", "decision"]),
                                  "model": piece(rng, hidden and rng.random() < 0.5),
                                  "family": rng.choice(["anthropic", "openai"]),
                                  "tool": piece(rng, hidden and rng.random() < 0.5)}
                        if review["kind"] == "lens":
                            review["lenses"] = rng.sample(["correctness", "security", "cost"], rng.randint(1, 3))
                        if rng.random() < 0.7:
                            review["phase"] = piece(rng, hidden)
                        invisible = any(re.search("[\\x00-\\x1f\\x7f-\\x9f\\u2028\\u3164\\u202e\\u0336]", v)
                                        for k, v in review.items() if k in ("model", "tool", "phase"))
                        data = {"review": review}
                        if invisible:
                            head = sink.read(RUN).entries[-1].head
                            sink.write(next_entry(head, now=T0, actor=AGENT, type=EntryType.REVIEW,
                                                  summary="s", why="w", data=data))
                        else:
                            append(sink, RUN, actor=AGENT, type=EntryType.REVIEW, summary="s", why="w", data=data)
                            shown.append(len(sink.read(RUN).entries))
                    code, out, err = run_cli("reviews", RUN, "--root", root)
                    self.assertEqual(code, 0, err)
                    if not shown:
                        self.assertTrue(out.startswith(f"{RUN}: no marked reviews\n"), out)
                        continue
                    lines = out.split("\n\n")[0].split("\n")
                    self.assertEqual(len(lines), 2 + len(shown), out)
                    for line in lines:
                        self.assertEqual(len(split_cells(line)), 9, repr(line))
                    self.assertEqual([int(split_cells(l)[0]) for l in lines[2:]], shown)

    def test_a_review_with_hidden_text_written_through_the_sink_adds_no_row_and_is_named(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root)
        sink = repo_sink(root)
        init_run(sink, RUN, actor=HumanActor("lyddonb", "lyddonb@github"), why="test")
        head = sink.read(RUN).entries[-1].head
        sink.write(next_entry(head, now=T0, actor=AGENT, type=EntryType.REVIEW, summary="s", why="w", data={
            "review": lens(model="a\nb | c\u202eflip", tool="x\u3164y", phase="`z`\r\n| 9 |")}))
        code, out, err = run_cli("reviews", RUN, "--root", root)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith(f"{RUN}: no marked reviews\n"), out)
        self.assertEqual(err, "note: not counted, data.review breaks the rules: seq 2\n")


if __name__ == "__main__":
    unittest.main()
