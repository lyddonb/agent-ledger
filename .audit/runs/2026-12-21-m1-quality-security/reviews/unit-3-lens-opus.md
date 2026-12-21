# Unit 3 lens review, opus subagent in Claude Code

The orchestrator's record of the reviewer's eight findings on m1/unit3-charter-panel at 51e18de. The
reviewer was given the brief and the diff, not the orchestrator's reasoning. It proved findings 1, 2, 3, 6
and 7 by running inputs; 4, 5 and 8 come from reading. It also proved that odd front matter does not crash
the check, that repeated keys are refused, and that `spec_why` text cannot change how the printed values read.

1. security, should-fix: a tier 3 charter passes the panel rule with no reviewer in `staffing` and
   `estimate.calls.reviews: 0`, so the approver sees five lenses and no review is planned.
2. security, should-fix: `spec_why` passes as non-empty when it holds only an invisible character written
   as an escape.
3. correctness, nit: the spec says lens names are checked at any tier, but a tier 1 `lenses` that is not a
   list is not reported.
4. maintainer, should-fix: S1 restates the lens names and panels by hand in three places the generator
   does not update.
5. maintainer, nit: the tier 3 panel restates the tier 2 panel instead of building on it, and nothing
   checks that panel names are lens names.
6. correctness, nit: a missing or empty `lenses` at tier 2 or 3 reports two problems on one line.
7. maintainer, nit: the unknown-lens message prints a Python repr while the line above it prints JSON.
8. maintainer, nit: the `charter new` template does not list the allowed lens names beside `review`.

## What was done with each (commits a69c439 and 43a79af, tests in tests/test_charter.py)

| Finding | Result | Test |
|---|---|---|
| 1 | answered, not fixed: `ledger reviews` fails such a run for each lens with no review, and a staffing rule is beyond the approved unit. Named in the pull request for Beau to overrule | none |
| 2 | fixed: spec_why must be readable text with a letter or digit | test_spec_why_is_required_at_tier_3_and_checked_wherever_it_appears |
| 3 | fixed: a lenses that is not a list is reported at every tier | test_lenses_that_are_not_a_list_are_reported_at_every_tier |
| 4 | fixed: the lens table is generated from one mapping in review.py; prose points at it | test_spec_tables |
| 5 | fixed: tier 3's panel is built from tier 2's | test_every_panel_name_is_a_lens_and_tier_3_contains_tier_2 |
| 6 | fixed: one message for a missing or empty lenses | test_missing_or_empty_lenses_at_tier_2_and_3_give_one_message |
| 7 | fixed: unknown and repeated lenses print as JSON | test_an_unknown_lens_is_printed_as_json_like_the_review_line |
| 8 | fixed: the new-charter review line lists the lens names | the tier 3 new-charter test |

The second reviewer's three findings: the invisible spec_why (finding 2 above), the hand-written lens names
(finding 4 above), and that `charter check` did not print the title, fixed in a69c439.
