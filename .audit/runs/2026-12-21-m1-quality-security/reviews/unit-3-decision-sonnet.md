# Unit 3 decision review, claude-sonnet-5-5 subagent in Claude Code

The reviewer read ledger seq 21 to 24, the review files, pull request 71, the proof file and the change
record, and checked every fixed finding against the code and its test (all held). Six findings, with what
was done:

1. Seq 23 and the pull request said `ledger reviews` "fails that run at close". It exits 1 and the seal
   warns, but nothing blocks the run, and the gap shows after the work, not at approval. Fixed: seq 25 and
   the pull request say exactly that.
2. Seq 23's reason that a staffing rule "could fail more past charters than the ceiling" was a guess. Fixed:
   the rule was run over the same charters and fails none; seq 25 withdraws the reason. What is left is
   scope: the gate answer named the lens panel and spec_why, not a staffing rule. It is put to Beau.
3. Decisions in the diff were not recorded. Fixed: seq 25.
4. The replay could not be checked and its timing was unclear. Partly fixed: it was rerun at the branch head
   with one row per charter, and seq 25 records the result and the commit. The rows name runs in private
   repositories, so they go to Beau in the session and not into this public folder. Open: nobody outside
   can reproduce it.
5. The opus review files are the orchestrator's record, not the reviewer's raw return. Answered in seq 25:
   the subagent's return reaches the orchestrator as a message and was summarised; "independent" and
   "proved" are the orchestrator's account of how it was run.
6. The pull request said the panel is a floor "as answered at the public-api gate"; seq 4 holds only the
   option label. Answered in seq 25: the option Beau picked read "with the lens panel as a floor" in its
   description, which seq 4 did not record.
