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
