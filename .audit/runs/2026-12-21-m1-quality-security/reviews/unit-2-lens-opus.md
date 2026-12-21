# Unit 2 lens review, opus subagent in Claude Code

The orchestrator's record of the reviewer's thirteen findings on m1/unit2-ledger-reviews at c1c742c. The
reviewer was given the brief and the diff, not the orchestrator's reasoning. It proved findings 1 to 9 by
running the real CLI in throwaway repositories and checked rendering with GitHub's Markdown renderer.

1. security, should-fix: the table-cell escape for a pipe is reused in list lines, where GitHub shows the
   backslash, so a phase displays as text that was never written.
2. security, should-fix: a charter lens with a space at each end loses them when rendered, so a missing-lens
   line can name a lens that was reviewed.
3. correctness, should-fix: a plan value the reader does not understand (a text tier, a text
   `decision_review`, a scalar `lenses`) drops its rule, and the plan reads as met.
4. correctness, should-fix: charter lens names are not held to the review lens names, so a plan can be
   impossible to meet; a repeated lens is named twice.
5. correctness, should-fix: the plan is read from the charter as it stands, so weakening `review` after
   approval turns exit 1 into exit 0.
6. correctness, should-fix: `ledger seal` says nothing when the charter cannot be read, where `ledger
   reviews` exits 2.
7. correctness, nit: a dangling symlink or a directory named `charter.md` reads as no plan, exit 0.
8. correctness, should-fix: an imported review counts toward the plan and is not marked, unlike receipts.
9. maintainer, nit: the seal warning joins checks with a separator one check's text also contains.
10. maintainer, should-fix: the test named for the seal warning never reads the warning.
11. maintainer, nit: one table test asserts a slice length that cannot fail on extra rows.
12. maintainer, nit: the hostile-text property test covers the table and not the list lines.
13. maintainer, nit: the command and the seal warning each repeat the comparison and treat errors differently.

## What was done with each (commit 97221c4, tests in tests/test_reviews_cli.py)

| Finding | Result | Test |
|---|---|---|
| 1 | fixed: list lines use a span that does not escape the pipe | HostileListLinesTest |
| 2 | fixed: a space at either end is written as an escape | HostileListLinesTest |
| 3 | fixed: an unreadable plan value is a missing rule | UnreadablePlanTest |
| 4 | open until unit 3 (lens names in charter check); the repeated name is fixed | UnreadablePlanTest.test_a_lens_named_twice_is_named_once |
| 5 | fixed: a charter not approved as it stands is a missing rule at tier 2 and 3 | ApprovalTest |
| 6 | fixed: the seal warns that the charter can't be read | SealWarningTest |
| 7 | fixed: anything named charter.md is handed to the reader, exit 2 | CharterFileTest |
| 8 | fixed: imported reviews are marked and count | ImportedTest |
| 9 | fixed: one warning line per missing rule | SealWarningTest.test_each_missing_check_is_its_own_warning_line |
| 10 | fixed: the test reads the seal's stderr | SealWarningTest.test_the_warning_names_what_reviews_prints |
| 11 | fixed: exact table lines asserted | TableTest |
| 12 | fixed: the property test covers list lines | HostileListLinesTest |
| 13 | fixed: one report function for the command and the seal | covered by the tests above |

The second reviewer's findings map to the same fixes, plus: a review written after the seal is not counted
(AfterSealTest), the seal warns on a retry (SealWarningTest), and a decision review with no phase does not
cover a named phase (PlanTest).
