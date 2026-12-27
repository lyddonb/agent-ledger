# Unit 4 decision review, claude-sonnet-5-5 subagent in Claude Code

The orchestrator's record of the subagent's return. It read ledger seq 27 to 30, the review files, pull
request 72, the proof and the change record, checked every claimed fix in the code (all held), and ran
test_m1_run and test_spec_acceptance. Seven findings, with what was done:

1. The passthrough refused only the exact flag; argparse accepts shortened forms, so `--typed` got through.
   Fixed in d410b4b and eec3d3b: every shortened form is refused on `charter approve`, checked live, and
   SKILL.md now says the refusal stops an accident, not a determined caller. No automated test: the script
   has none. Open.
2. The gate run splits the tier 3 panel between two reviewers and covers operability once; the charter's
   plan said each reviewer covers all five lenses in each phase. Recorded in seq 32 as a departure.
3. "On main" is not met until pull requests 70 to 72 merge. Recorded: the close reruns the gate test on main.
4. The proof is a transcript at an earlier commit and the mutations are prose. Answered in seq 32: the
   pull request's CI ran the suite on the head; the mutations stay marked as reported by subagents.
5. The gpt review file had no table. Fixed: the table and the six overlaps are in that file.
6. tests/test_charter.py now uses the shared placeholder filler with a corrected order. Recorded in seq 32.
7. README says v1.4.0 before a tag exists. Answered: the stack merges before the tag, and the change record
   and pull request say the tag is Beau's.
