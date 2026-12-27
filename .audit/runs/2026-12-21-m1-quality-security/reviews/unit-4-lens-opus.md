# Unit 4 lens review, claude-opus-5-5 subagent in Claude Code

The orchestrator's record of the subagent's return on m1/unit4-gate-run at a6862ec. It was given the brief
and the diff, not the orchestrator's reasoning. It reports running nine mutations of `ledger reviews`
against tests/test_m1_run.py alone: five were caught (always exit 0, ignore families, count decision
reviews as families, family rule only at tier 2, ignore phases) and four survived there but are caught by
the full suite (count unmarked entries, count rule-breaking entries, ignore the approval rule, a broken
`charter approve`). Eleven findings:

1. correctness, should-fix: the approval step goes through the library, so `ledger charter approve` never
   runs in a test that says it drives the real CLI.
2. correctness, should-fix: the verify-ledger drive's charter has `decision_review: false`, so the drive
   never exercises the decision-review rule its feature file says it checks.
3. correctness, nit: the drive's check that the missing-family line names the family it has can never
   fail, because the table already holds that name.
4. correctness, nit: the one-family case also removes the only operability and compliance reviews, so its
   exit 1 is not caused by the family rule alone.
5. correctness, should-fix: no change record for the unit or the 1.4.0 bump.
6. correctness, nit: the ticked S3 box leaves out the seal-warning test.
7. security, should-fix: the guard against using `--typed-by-me` for a real person is one sentence in the
   feature file; the skill's `cli` passthrough accepts `--root` and the flag, so an agent following the
   skill could record a real person's typed approval.
8. security, nit: the approval helper the test uses records the repository owner's real handle as having
   typed an approval.
9. maintainer, nit: the gate test imports helpers from five test modules, and the charter-filling helper
   has a near-copy in the drive script.
10. maintainer, nit: a test name says "no second operability review" where it removes the only one, and a
    magic index picks the review.
11. maintainer, nit: ROADMAP cites this run, whose folder is on another branch until that branch merges.

## What was done with each (commits f9fd5a5, 98e533d, 873a684 on m1/unit4-gate-run)

| Finding | Result | How it was shown |
|---|---|---|
| 1 | fixed: the test runs `ledger charter approve` as a fixed fake human | with the flag ignored in src, all six tests fail |
| 2 | fixed: the drive's charter sets decision_review true and asserts the ok and missing lines | two breaks of the rule fail the feature |
| 3 | fixed: the drive asserts the whole missing-family line | read |
| 4 | fixed: the one-family case keeps the whole panel and asserts exactly one missing line | with one family accepted in src, the test fails |
| 5 | fixed by the orchestrator: the change record is commit d8fdeea | debrief check |
| 6 | fixed: the S3 box lists the seal-warning test | test_spec_acceptance |
| 7 | partly fixed: the passthrough refuses --typed-by-me and SKILL.md states the rule and the relay flags. Open: the passthrough still accepts --root outside its workspace, which predates this unit; listed as a follow-up | the refusal run live, exit 2 |
| 8 | fixed for this test: it approves as a fake human. The older helper in test_reviews_cli still uses the owner's handle | read |
| 9 | partly fixed: the placeholder filler moved to tests/helpers.py; the other imports stay | answered |
| 10 | fixed: renamed, and the review is picked by its lens | read |
| 11 | answered: the run branch merges last by design | none |

The second reviewer's ten findings map to the same fixes, plus: an unmarked review entry added to the gate
run, the quiet seal asserted as empty stderr, the placeholder order fixed in the test helper and the drive,
and the uppercase-family sentence corrected in the feature file.
