# Unit 4 lens review, gpt-5.6-sol-high through cursor-agent (read only, 485 s)

The reviewer's findings as returned, with its preamble cut. Brief: correctness, security and maintainer lenses over the diff of m1/unit4-gate-run at a6862ec.

1. **Maintainer — blocker — `.github/workflows/changes.yml:3-4`**  
   No `.changes/<date>-<slug>.json` was added. A PR targeting `main` will fail the mandatory change-record job. The 1.3.0 bump also added release evidence under `.changes/`; 1.4.0 does not.

2. **Correctness — should-fix — `tests/test_m1_run.py:55`**  
   The claimed real-CLI journey bypasses `ledger charter approve`; `write_charter` calls the Python append API directly. A broken approval CLI would leave this test green, while `docs/specs/S3-audit-ledger.md:417` still claims an end-to-end run.

3. **Correctness — should-fix — `tests/test_m1_run.py:89-92`**  
   The one-family negative case also removes the only `operability` and `compliance` reviews. If family failures were printed but did not affect exit status, missing lenses would still produce exit 1 and the test would pass for the wrong reason.

4. **Correctness — nit — `tests/test_m1_run.py:58-63`**  
   The gate run contains no unmarked review entry. A plausible regression that counted unmarked entries would not fail this test, although lower-level tests currently cover that boundary.

5. **Correctness — nit — `tests/test_m1_run.py:106`**  
   “Seal is quiet” only asserts that stderr lacks `"review plan"`. Any unrelated warning would still pass. Assert empty stderr to prove quiet operation.

6. **Correctness — should-fix — `.agents/skills/verify-ledger/scripts/control-ledger:604-620`**  
   The drive claims to compare decision reviews with the plan, but its tier-2 charter has `decision_review: false`. If decision-review enforcement disappeared, the drive would still pass.

7. **Correctness — should-fix — `.agents/skills/verify-ledger/scripts/control-ledger:627-629`**  
   The family-name check searches all stdout. `` `anthropic` `` appears in the review table, so a generic missing-family rule that stopped naming the present family would still pass.

8. **Maintainer — should-fix — `tests/test_charter.py:530`, `.agents/skills/verify-ledger/scripts/control-ledger:563`**  
   Replacing `[TODO]` first changes `model: [TODO]` to `model: [src/**]`; the later model replacement never runs. Tests and verification therefore approve a semantically nonsensical reviewer model.

9. **Security — nit — `tests/test_m1_run.py:55`**  
   The imported helper records a fabricated self-typed approval as real-looking actor `lyddonb@github`. If this fixture pattern is reused in persisted evidence, it falsely attributes approval to a real person. Use an obviously fake human.

10. **Correctness — nit — `.agents/skills/verify-ledger/features/reviews.md:34`**  
    The gotcha says an uppercase family is “not counted” and reported by `reviews`; normal `ledger append` rejects it immediately. A user following the recipe sees exit 2 and no entry instead.

The verification script’s `--typed-by-me` use is otherwise adequately bounded: throwaway workspace, explicit fake identity, and an explicit prohibition on real-person approvals. Versions are consistent, ROADMAP changes only M1 and correctly preserves the external gate, and no secret-like test values were found.

Review basis: Test Behavior, Not Implementation and Prove It Works drove the mutation scenarios; Minimize Reader Load drove the helper review.

**10 findings total.**

## What was done with each (the orchestrator's record)

| Finding | Result | Same as opus finding |
|---|---|---|
| 1 | fixed: change record, commit d8fdeea | 5 |
| 2 | fixed: the test runs `ledger charter approve` | 1 |
| 3 | fixed: the one-family case keeps the whole panel | 4 |
| 4 | fixed: an unmarked review entry is in the gate run | none |
| 5 | fixed: the quiet seal asserts empty stderr | none |
| 6 | fixed: the drive's charter sets decision_review true | 2 |
| 7 | fixed: the drive asserts the whole line | 3 |
| 8 | fixed: placeholder order, in the test helper and the drive | none |
| 9 | fixed for the gate test: a fake human approves | 8 |
| 10 | fixed: the uppercase-family sentence | none |

Six findings overlap, so the two reviewers found 15 distinct things: 12 fixed, 3 partly fixed or answered
(opus 7, 9 and 11).
