"""M1's gate run (S1 "Rigor tiers", S3 "Review entries"): a tier 3 run driven through the real CLI, from
`charter new` to `seal`, with lens reviews from two model families and a decision review for each phase."""
import json
import unittest

from helpers import T0  # noqa: F401  (puts src on the path)
from test_charter import PANEL_3, fill_placeholders
from test_cli import run_cli
from test_review import AGENT, decision, lens
from test_reviews_cli import ANTHROPIC, OPENAI, write_charter
from test_seal import GitRepo

SLUG, DATE = "m1-gate", "2026-12-20"
RUN = f"{DATE}-{SLUG}"
ACTOR = json.dumps(AGENT.to_wire())
PHASES = ("unit-1", "unit-2")


def full_run():
    """Per phase: two lens reviews from two families, then that phase's decision review. Together the lens
    reviews cover the tier 3 panel, and only unit-1's second reviewer covers `operability`."""
    second = {"unit-1": ["security", "operability", "compliance"], "unit-2": ["security", "compliance"]}
    reviews = []
    for phase in PHASES:
        reviews += [
            lens(lenses=["correctness", "maintainer", "security"], phase=phase, findings=2, open=0, **ANTHROPIC),
            lens(lenses=second[phase], phase=phase, findings=1, open=0, **OPENAI),
            decision(phase=phase, **OPENAI),
        ]
    return reviews


def without(reviews, drop):
    return [r for r in reviews if not drop(r)]


class Tier3RunTest(unittest.TestCase):
    def cli(self, repo, *args):
        return run_cli(*args, "--root", repo.root)

    def build_run(self, reviews):
        """A fresh git repo holding the whole tier 3 run with exactly these review payloads; returns the repo."""
        repo = GitRepo(self)
        code, out, err = self.cli(repo, "charter", "new", SLUG, "--date", DATE, "--title", "M1 gate run", "--tier", "3")
        self.assertEqual(code, 0, f"charter new: {err}")
        path = repo.sink.run_dir(RUN) / "charter.md"
        text = fill_placeholders(path.read_text())
        self.assertIn(f"lenses: [{PANEL_3}], decision_review: true", text, "the tier 3 template keeps its panel")
        self.assertIn("spec_why:", text)
        path.write_text(text)
        code, out, err = self.cli(repo, "charter", "check", RUN)
        self.assertEqual(code, 0, f"charter check on the filled tier 3 charter: {out}{err}")
        code, out, err = self.cli(repo, "init", SLUG, "--date", DATE, "--actor", ACTOR)
        self.assertEqual(code, 0, f"init: {err}")
        write_charter(repo.sink, RUN, text)
        code, out, err = self.cli(repo, "charter", "check", RUN, "--require-approved")
        self.assertEqual(code, 0, f"charter check --require-approved after the human approval: {out}{err}")
        for review in reviews:
            code, out, err = self.cli(repo, "append", "--run", RUN, "--actor", ACTOR, "--type", "review",
                                      "--summary", f"{review['kind']} review ran", "--why", "tier 3 run",
                                      "--data", json.dumps({"review": review}))
            self.assertEqual(code, 0, f"append {review}: {err}")
        return repo

    def reviews(self, repo):
        code, out, err = self.cli(repo, "reviews", RUN)
        rules = [l for l in out.splitlines() if l.startswith("- ") and not l.startswith("- count:")]
        rows = [l for l in out.splitlines() if l.startswith("| ") and not l.startswith(("| Seq", "| ---"))]
        return code, rules, rows, err

    def test_a_complete_tier_3_run_meets_its_charter(self):
        repo = self.build_run(full_run())
        code, rules, rows, err = self.reviews(repo)
        self.assertEqual((code, err), (0, ""), f"ledger reviews on the complete run: {rules}")
        self.assertTrue(rules and all(l.startswith("- ok:") for l in rules), f"every rule line is ok: {rules}")
        self.assertEqual(len(rows), 6, f"two lens reviews and a decision review in each of two phases: {rows}")

    def test_no_second_operability_review_leaves_the_lens_missing(self):
        reviews = full_run()
        unit_1_operability = reviews[1]
        self.assertIn("operability", unit_1_operability["lenses"])
        repo = self.build_run([r for r in reviews if r is not unit_1_operability])
        code, rules, _, _ = self.reviews(repo)
        self.assertEqual(code, 1, "ledger reviews with the only operability review gone")
        self.assertEqual([l for l in rules if l.startswith("- missing:")],
                         ["- missing: lenses never reviewed: `operability`"])

    def test_one_family_is_not_enough_at_tier_3(self):
        repo = self.build_run(without(full_run(), lambda r: r["family"] == OPENAI["family"] and r["kind"] == "lens"))
        code, rules, _, _ = self.reviews(repo)
        self.assertEqual(code, 1, "ledger reviews with every second-family lens review gone")
        self.assertIn("- missing: 1 model family among lens reviews: `anthropic`; tier 3 needs 2", rules)

    def test_a_phase_without_its_decision_review_is_named(self):
        reviews = full_run()
        repo = self.build_run(without(reviews, lambda r: r["kind"] == "decision" and r["phase"] == "unit-2"))
        code, rules, _, _ = self.reviews(repo)
        self.assertEqual(code, 1, "ledger reviews with unit-2's decision review gone")
        self.assertEqual([l for l in rules if l.startswith("- missing:")],
                         ["- missing: no decision review for phase: `unit-2`"])

    def test_seal_is_quiet_on_the_complete_run_and_verify_passes(self):
        repo = self.build_run(full_run())
        repo.commit()
        code, out, err = self.cli(repo, "seal", RUN, "--actor", ACTOR)
        self.assertEqual(code, 0, f"seal: {err}")
        self.assertNotIn("review plan", err, "no warning when the review plan is met")
        repo.commit()
        code, out, err = self.cli(repo, "verify")
        self.assertEqual(code, 0, f"verify after the seal: {out}{err}")

    def test_seal_warns_about_a_missing_lens_and_still_seals(self):
        reviews = full_run()
        repo = self.build_run([r for r in reviews if r is not reviews[1]])
        repo.commit()
        code, out, err = self.cli(repo, "seal", RUN, "--actor", ACTOR)
        self.assertEqual(code, 0, f"seal with a missing lens: {err}")
        self.assertIn("sealed", out)
        self.assertIn(f"warning: {RUN}: review plan: lenses never reviewed: `operability`", err.splitlines())


if __name__ == "__main__":
    unittest.main()
