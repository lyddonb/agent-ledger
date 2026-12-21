# Unit 1 lens review, opus subagent in Claude Code

The orchestrator's record of the reviewer's seven findings and what was done with each. The reviewer was
given the brief and the diff of m1/unit1-review-entries at eba4281, not the orchestrator's reasoning, and
proved findings 1, 2, 3 and 5 by running them.

1. security, should-fix: `model`, `tool` and `phase` accepted blank, padded, zero-width and bidi text, so a
   review could name no reviewer or display as another. Fixed in 337e8b3.
2. correctness, should-fix: a redaction pattern matching `model` or `tool` left a placeholder that passed the
   rules, against the spec's own sentence. Fixed in 337e8b3: a review that redaction changes is refused.
3. correctness and maintainer, should-fix: a charter's `review.lenses` takes any text while a marked review
   takes only the seven names, so a charter can plan a lens no review can record. Not fixed in unit 1. Open
   until unit 3 gives `charter check` the same list.
4. maintainer, nit: the module docstring said `parse_review` holds every rule, but the entry-type gate is in
   `run.check_review`. Docstring fixed in 337e8b3.
5. maintainer, nit: a review entry shaped like a marked review but without the `review` key gets no hint. Not
   fixed in unit 1. Open until unit 2, where `ledger reviews` names unmarked review entries.
6. maintainer, nit: the property test only checked that the error mentioned `data.review`; one test checked
   dataclass layout. Fixed in 337e8b3: each refusal must name the broken key.
7. maintainer, nit: the spec left `"review": null` unclassified. Fixed in 337e8b3: any `review` key marks the
   entry and its value must be an object.
