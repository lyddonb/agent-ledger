"""M1's gate run (S1 "Rigor tiers", S3 "Review entries"): a tier 3 run driven through the real CLI, from
`charter new` to `seal`, with lens reviews from two model families and a decision review for each phase."""
import json
import unittest

from helpers import T0, fill_placeholders  # noqa: F401  (puts src on the path)
from test_charter import PANEL_3
from test_cli import run_cli
from test_review import AGENT, decision, lens
from test_reviews_cli import ANTHROPIC, OPENAI
from test_seal import GitRepo

SLUG, DATE = "m1-gate", "2026-12-20"
RUN = f"{DATE}-{SLUG}"
ACTOR = json.dumps(AGENT.to_wire())
HUMAN = json.dumps({"kind": "human", "id": "m1-gate-test-human", "on_behalf_of": "m1-gate-test-human@github"})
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


def one_family_run():
    """Only the anthropic family reviews, and its lens reviews cover the whole tier 3 panel, so the one
    thing the plan lacks is a second family."""
    reviews = []
    for phase in PHASES:
        reviews += [lens(lenses=PANEL_3.split(", "), phase=phase, findings=2, open=0, **ANTHROPIC),
                    decision(phase=phase, **ANTHROPIC)]
    return reviews


def the_only_operability_review(reviews):
    (found,) = [r for r in reviews if "operability" in r.get("lenses", [])]
    return found


def without(reviews, drop):
    return [r for r in reviews if not drop(r)]


class Tier3RunTest(unittest.TestCase):
    def cli(self, repo, *args):
        return run_cli(*args, "--root", repo.root)

    def build_run(self, reviews):
        """A fresh git repo holding the whole tier 3 run with exactly these review payloads; returns the repo.
        A payload of None is a `review` entry with no `data.review`."""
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
        code, out, err = self.cli(repo, "charter", "check", RUN)
        sha = out.split("sha256 ", 1)[1].split()[0][:12]
        code, out, err = self.cli(repo, "charter", "approve", RUN, "--actor", HUMAN, "--sha256", sha, "--typed-by-me")
        self.assertEqual(code, 0, f"charter approve: {err}")
        code, out, err = self.cli(repo, "charter", "check", RUN, "--require-approved")
        self.assertEqual(code, 0, f"charter check --require-approved after the human approval: {out}{err}")
        for review in reviews:
            data = {"note": "a review entry with nothing marked"} if review is None else {"review": review}
            code, out, err = self.cli(repo, "append", "--run", RUN, "--actor", ACTOR, "--type", "review",
                                      "--summary", "review ran", "--why", "tier 3 run", "--data", json.dumps(data))
            self.assertEqual(code, 0, f"append {review}: {err}")
        return repo

    def reviews(self, repo):
        code, out, err = self.cli(repo, "reviews", RUN)
        rules = [l for l in out.splitlines() if l.startswith("- ") and not l.startswith("- count:")]
        rows = [l for l in out.splitlines() if l.startswith("| ") and not l.startswith(("| Seq", "| ---"))]
        return code, rules, rows, err

    def test_a_complete_tier_3_run_meets_its_charter(self):
        reviews = full_run()
        reviews.insert(2, None)
        repo = self.build_run(reviews)
        code, rules, rows, err = self.reviews(repo)
        self.assertEqual((code, err), (0, "note: not counted, no data.review: seq 5\n"),
                         f"ledger reviews on the complete run: {rules}")
        self.assertTrue(rules and all(l.startswith("- ok:") for l in rules), f"every rule line is ok: {rules}")
        self.assertEqual(len(rows), 6, f"two lens reviews and a decision review in each of two phases: {rows}")

    def test_without_the_only_operability_review_the_lens_is_missing(self):
        reviews = full_run()
        only = the_only_operability_review(reviews)
        repo = self.build_run([r for r in reviews if r is not only])
        code, rules, _, _ = self.reviews(repo)
        self.assertEqual(code, 1, "ledger reviews with the only operability review gone")
        self.assertEqual([l for l in rules if l.startswith("- missing:")],
                         ["- missing: lenses never reviewed: `operability`"])

    def test_one_family_is_not_enough_at_tier_3(self):
        repo = self.build_run(one_family_run())
        code, rules, _, _ = self.reviews(repo)
        self.assertEqual(code, 1, "ledger reviews with only one family reviewing")
        self.assertEqual([l for l in rules if l.startswith("- missing:")],
                         ["- missing: 1 model family among lens reviews: `anthropic`; tier 3 needs 2"])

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
        self.assertEqual(err, "", "a met review plan adds no warning")
        self.assertIn("sealed", out)
        repo.commit()
        code, out, err = self.cli(repo, "verify")
        self.assertEqual(code, 0, f"verify after the seal: {out}{err}")

    def test_seal_warns_about_a_missing_lens_and_still_seals(self):
        reviews = full_run()
        only = the_only_operability_review(reviews)
        repo = self.build_run([r for r in reviews if r is not only])
        repo.commit()
        code, out, err = self.cli(repo, "seal", RUN, "--actor", ACTOR)
        self.assertEqual(code, 0, f"seal with a missing lens: {err}")
        self.assertIn("sealed", out)
        self.assertIn(f"warning: {RUN}: review plan: lenses never reviewed: `operability`", err.splitlines())


if __name__ == "__main__":
    unittest.main()
