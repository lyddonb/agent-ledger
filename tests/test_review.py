"""Reviews (S3 "Review entries"): `ledger append` refuses a malformed marked review, and a review
that follows the rules round-trips through `parse_review`."""
import copy
import json
import random
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import helpers  # noqa: F401  (puts src on the path)
from test_cli import run_cli

from agent_ledger.entry import AgentActor, EntryError, EntryType, HumanActor, next_entry
from agent_ledger.redact import Redactor
from agent_ledger.review import LENSES, DecisionReview, LensReview, Reviewer, parse_review
from agent_ledger.run import append, init_run, repo_sink

RUN = "2026-12-20-reviews"
T0 = datetime(2026, 12, 20, tzinfo=timezone.utc)
AGENT = AgentActor("beau-agent@claude-code#70d5", "lyddonb@github", "claude-code", "opus", "70d5ca84")


def lens(**overrides):
    base = {"kind": "lens", "lenses": ["correctness", "security"], "model": "claude-opus-4-7",
            "family": "anthropic", "tool": "claude-code"}
    base.update(overrides)
    return {k: v for k, v in base.items() if v is not ...}


def decision(**overrides):
    base = {"kind": "decision", "model": "gpt-5", "family": "openai", "tool": "codex"}
    base.update(overrides)
    return {k: v for k, v in base.items() if v is not ...}


class ReviewTestCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.sink = repo_sink(self.root)
        init_run(self.sink, RUN, actor=HumanActor("lyddonb", "lyddonb@github"), why="test")

    def count(self):
        return len(self.sink.read(RUN).entries)

    def add(self, payload, type=EntryType.REVIEW, **kwargs):
        return append(self.sink, RUN, actor=AGENT, type=type, summary="review ran", why="w",
                      data=payload, **kwargs)


class RefusalTest(ReviewTestCase):
    def refuse(self, review, *names):
        before = self.count()
        with self.assertRaises(EntryError) as caught:
            self.add({"review": review})
        self.assertEqual(caught.exception.kind, "schema")
        for name in names:
            self.assertIn(name, str(caught.exception))
        self.assertEqual(self.count(), before, "a refused review must not be written")

    def test_the_review_is_an_object(self):
        for bad in (None, "lens", ["x"], 3, True):
            with self.subTest(review=bad):
                self.refuse(bad, "data.review must be an object")

    def test_the_kind_is_lens_or_decision(self):
        for bad in ("Lens", "plan", "", None, 1, ["lens"]):
            with self.subTest(kind=bad):
                self.refuse(lens(kind=bad), "data.review.kind")
        self.refuse(lens(kind=...), "data.review.kind")

    def test_a_lens_review_needs_lenses(self):
        self.refuse(lens(lenses=...), "data.review.lenses")
        for bad in ([], "security", None, {"security": 1}, 3):
            with self.subTest(lenses=bad):
                self.refuse(lens(lenses=bad), "data.review.lenses")

    def test_a_lens_must_be_a_known_one(self):
        for bad in ("Security", "speed", "", None, 1, ["security"]):
            with self.subTest(lens=bad):
                self.refuse(lens(lenses=["correctness", bad]), "data.review.lenses")

    def test_lenses_do_not_repeat(self):
        self.refuse(lens(lenses=["cost", "security", "cost"]), "data.review.lenses", "repeat")

    def test_a_decision_review_has_no_lenses(self):
        self.refuse(decision(lenses=["security"]), "data.review.lenses", "decision")
        self.refuse(decision(lenses=[]), "data.review.lenses", "decision")

    def test_every_reviewer_key_is_required_text(self):
        for key in ("model", "family", "tool"):
            self.refuse(lens(**{key: ...}), f"data.review.{key}")
            for bad in ("", None, 7, ["x"]):
                with self.subTest(key=key, value=bad):
                    self.refuse(lens(**{key: bad}), f"data.review.{key}")

    def test_the_family_is_a_slug(self):
        for bad in ("Anthropic", "open ai", "openai\n", "-openai", "openai-", "open--ai", "open_ai", "é", "x.ai"):
            with self.subTest(family=bad):
                self.refuse(lens(family=bad), "data.review.family")

    def test_the_phase_is_non_empty_text(self):
        for bad in ("", None, 3):
            with self.subTest(phase=bad):
                self.refuse(lens(phase=bad), "data.review.phase")

    def test_findings_and_open_are_non_negative_integers(self):
        for key in ("findings", "open"):
            for bad in (-1, 1.5, "2", True, False, None, [1]):
                with self.subTest(key=key, value=bad):
                    self.refuse(lens(**{key: bad}), f"data.review.{key}")

    def test_open_is_at_most_findings(self):
        self.refuse(lens(findings=2, open=3), "data.review.open", "data.review.findings")

    def test_independent_is_a_boolean(self):
        for bad in ("true", 1, 0, None):
            with self.subTest(independent=bad):
                self.refuse(lens(independent=bad), "data.review.independent")

    def test_a_refusal_reaches_the_command_line_as_exit_2(self):
        before = self.count()
        code, out, err = run_cli(
            "append", "--root", self.root, "--run", RUN, "--actor", json.dumps(AGENT.to_wire()),
            "--type", "review", "--summary", "s", "--why", "w",
            "--data", json.dumps({"review": lens(family="OpenAI")}))
        self.assertEqual(code, 2, out + err)
        self.assertIn("data.review.family", err)
        self.assertEqual(self.count(), before)


class RedactionTest(ReviewTestCase):
    def test_a_review_that_redaction_changes_is_refused_and_the_error_says_redaction_did_it(self):
        cases = {"family": r"anthropic", "model": r"claude-opus-4-7", "tool": r"claude-code",
                 "phase": r"unit 1", "lenses": r"security"}
        for key, pattern in cases.items():
            with self.subTest(key=key):
                before = self.count()
                with self.assertRaises(EntryError) as caught:
                    self.add({"review": lens(phase="unit 1")}, redactor=Redactor(extra=[pattern]))
                self.assertIn("redaction changed the review", str(caught.exception))
                self.assertEqual(self.count(), before, f"a review with a redacted {key} must not be written")

    def test_redaction_outside_the_review_leaves_it_writable(self):
        before = self.count()
        append(self.sink, RUN, actor=AGENT, type=EntryType.REVIEW, summary="reviewed by sekrit-bot", why="w",
               data={"review": lens()}, redactor=Redactor(extra=[r"sekrit-bot"]))
        self.assertEqual(self.count(), before + 1)


class OlderLedgerTest(ReviewTestCase):
    def test_verify_and_show_accept_a_marked_review_that_breaks_the_rules(self):
        head = self.sink.read(RUN).entries[-1].head
        self.sink.write(next_entry(head, now=T0, actor=AGENT, type=EntryType.REVIEW, summary="old", why="w",
                                   data={"review": {"kind": "plan"}}))
        for command in (("verify", self.root / ".audit" / "runs" / RUN), ("show", RUN, "--root", self.root)):
            code, out, err = run_cli(*command)
            self.assertEqual(code, 0, f"{command[0]} must not apply the review rules: {out}{err}")


class AcceptedTest(ReviewTestCase):
    def test_a_lens_review_and_a_decision_review(self):
        self.add({"review": lens(phase="unit 1", findings=3, open=1, independent=True)})
        self.add({"review": decision()})
        self.assertEqual(self.count(), 3)

    def test_extra_keys_are_allowed_in_the_review(self):
        self.add({"review": lens(duration_s=42, notes={"a": [1]})})
        self.add({"review": decision(round=2), "other": "kept"})
        self.assertEqual(self.count(), 3)

    def test_a_lens_review_written_through_the_command_line(self):
        code, out, err = run_cli(
            "append", "--root", self.root, "--run", RUN, "--actor", json.dumps(AGENT.to_wire()),
            "--type", "review", "--summary", "s", "--why", "w", "--data", json.dumps({"review": lens()}))
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.count(), 2)

    def test_zero_findings_and_zero_open(self):
        self.add({"review": lens(findings=0, open=0)})
        self.assertEqual(self.count(), 2)

    def test_open_without_findings_is_allowed(self):
        self.add({"review": lens(open=4)})
        self.assertEqual(self.count(), 2)

    def test_a_review_entry_with_no_marker_is_unchanged(self):
        for payload in (None, {}, {"verdict": "ok"}, {"findings": -3, "kind": "nonsense"}):
            self.add(payload)
        self.assertEqual(self.count(), 5)

    def test_another_entry_type_may_carry_a_review_key_untouched(self):
        self.add({"review": 7}, type=EntryType.DECISION)
        self.add({"review": {"kind": "plan"}}, type=EntryType.VERIFICATION)
        self.assertEqual(self.count(), 3)


class ParseTest(unittest.TestCase):
    def test_no_review_key_is_none(self):
        self.assertIsNone(parse_review({}))
        self.assertIsNone(parse_review({"kind": "lens"}))

    def test_a_lens_review_parses_to_its_fields(self):
        self.assertEqual(
            parse_review({"review": lens(phase="u1", findings=2, open=0, independent=False)}),
            LensReview(Reviewer("claude-opus-4-7", "anthropic", "claude-code"),
                       ("correctness", "security"), "u1", 2, 0, False))

    def test_a_decision_review_parses_to_its_fields(self):
        parsed = parse_review({"review": decision()})
        self.assertEqual(parsed, DecisionReview(Reviewer("gpt-5", "openai", "codex")))


def well_formed(rng: random.Random) -> dict:
    review = {
        "kind": rng.choice(["lens", "decision"]),
        "model": "m" + str(rng.randint(0, 99)),
        "family": "-".join(rng.choice(["anthropic", "openai", "xai", "a1", "z9"])
                           for _ in range(rng.randint(1, 3))),
        "tool": rng.choice(["claude-code", "codex", "cursor"]),
    }
    if review["kind"] == "lens":
        review["lenses"] = rng.sample(LENSES, rng.randint(1, len(LENSES)))
    if rng.random() < 0.5:
        review["phase"] = rng.choice(["unit 1", "M1", "p"])
    findings = rng.randint(0, 9) if rng.random() < 0.6 else None
    if findings is not None:
        review["findings"] = findings
    if rng.random() < 0.6:
        review["open"] = rng.randint(0, findings if findings is not None else 9)
    if rng.random() < 0.5:
        review["independent"] = rng.random() < 0.5
    if rng.random() < 0.3:
        review["extra"] = rng.choice([1, "x", None, [1], {"a": 2}])
    return review


def break_one_rule(rng: random.Random, review: dict) -> tuple[dict, str]:
    """A copy of the review with one rule broken, and the key the refusal must name."""
    broken = copy.deepcopy(review)
    hostile = ["", " ", "x ", " x", "a\nb", "\u200b", "gpt-5\u202e5-tpg", None, 5, ["t"]]
    mutations = [
        ("kind", lambda: broken.update(kind=rng.choice(["Lens", "plan", "", None, 3]))),
        ("kind", lambda: broken.pop("kind")),
        ("model", lambda: broken.pop("model")),
        ("family", lambda: broken.pop("family")),
        ("tool", lambda: broken.pop("tool")),
        ("model", lambda: broken.update(model=rng.choice(hostile))),
        ("tool", lambda: broken.update(tool=rng.choice(hostile))),
        ("phase", lambda: broken.update(phase=rng.choice(hostile))),
        ("family", lambda: broken.update(family=rng.choice(
            ["Anthropic", "a b", "a--b", "-a", "a-", "a_b", "", "openai\n", "op\u00e9nai", None, 4]))),
        ("findings", lambda: broken.update(findings=rng.choice([-1, 1.5, "1", True, None]))),
        ("open", lambda: broken.update(open=rng.choice([-1, 0.5, "1", False, None]))),
        ("independent", lambda: broken.update(independent=rng.choice(["yes", 1, 0, None]))),
        ("open", lambda: broken.update(findings=1, open=2)),
    ]
    if broken["kind"] == "lens":
        mutations += [
            ("lenses", lambda: broken.pop("lenses")),
            ("lenses", lambda: broken.update(
                lenses=rng.choice([[], "security", None, ["speed"], [3], ["cost", "cost"], ["Security"]]))),
        ]
    else:
        mutations.append(("lenses", lambda: broken.update(lenses=rng.choice([[], ["security"]]))))
    key, mutate = rng.choice(mutations)
    mutate()
    return broken, key


class PropertyTest(unittest.TestCase):
    def test_well_formed_reviews_parse_and_one_broken_rule_is_refused(self):
        rng = random.Random(20261220)
        for case in range(400):
            review = well_formed(rng)
            parsed = parse_review({"review": review})
            self.assertIsNotNone(parsed, f"case {case}: {review}")
            self.assertEqual(parsed.reviewer, Reviewer(review["model"], review["family"], review["tool"]))
            self.assertEqual(parsed.phase, review.get("phase"))
            self.assertEqual(parsed.findings, review.get("findings"))
            self.assertEqual(parsed.open, review.get("open"))
            self.assertEqual(parsed.independent, review.get("independent"))
            if review["kind"] == "lens":
                self.assertIsInstance(parsed, LensReview)
                self.assertEqual(list(parsed.lenses), review["lenses"])
            else:
                self.assertIsInstance(parsed, DecisionReview)

            broken, key = break_one_rule(rng, review)
            with self.subTest(case=case, broken=broken):
                with self.assertRaises(EntryError) as caught:
                    parse_review({"review": broken})
                self.assertEqual(caught.exception.kind, "schema")
                self.assertIn(f"data.review.{key}", str(caught.exception),
                              "the refusal must name the key whose rule was broken")


if __name__ == "__main__":
    unittest.main()
