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
