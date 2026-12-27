# Reviews

A review is an entry of type `review` whose `data.review` records one marked review: a `lens` review (which lenses it covered) or a `decision` review, with the model, family and tool that did it. `ledger reviews <run-id>` prints a table of a run's marked reviews and compares them with the charter's review plan (every planned lens reviewed, two model families at tier 2 and 3, a decision review when the charter asks for one). Exit 0 means the plan is met, and exit 1 means a rule line starts with `- missing:` and says what.

## Sub-features

- `reviews-plan-met`: a tier 2 run whose charter asks for a decision review, with two lens reviews from two families and a decision review, prints three table rows and only `- ok:` rule lines (among them `- ok: decision review recorded (1)`), exit 0.
- `reviews-one-family`: a tier 2 run whose lens reviews are all from one family exits 1, and the missing line is `- missing: 1 model family among lens reviews: \`anthropic\`; tier 2 needs 2`.
- `reviews-no-decision`: a lens review with a phase and no decision review for that phase exits 1 with `- missing: no decision review for phase: \`unit-1\``.

## How to get to it (user POV)

- `ledger append --type review --data '{"review": {...}}'`. The drive uses this.
- `ledger reviews <run-id>`. The drive uses this.
- `ledger seal` prints the same missing lines as `warning:` lines and still seals. Not driven here (the unit tests cover it).
- `ledger charter check` holds a charter to its tier's lens panel. The drive runs it on a tier 2 charter.

## Driving it with control-ledger

Preconditions:

- A fresh workspace from `$C launch`, with `$C doctor` exiting 0.
- No run ending in `-reviews` or `-reviews-short`.

- **Start an approved tier 2 run.** `init reviews`, `charter new reviews --date <run date> --tier 2`, fill the template's TODOs in the file and set `decision_review: true`, `charter check` (exit 0, prints the hash), then `charter approve` as the fixed test human with `--typed-by-me` (exit 0).
- **Record three reviews.** Append a lens review of `correctness` from family `anthropic`, a lens review of `maintainer` from family `openai`, and a decision review. Each exits 0.
- **Compare with the plan.** `reviews <run-id>`. Exit 0, three table rows, and every rule line is `- ok:` (the `- count:` line is not a rule).
- **Start a second approved run, `reviews-short`.** The same steps, with a charter that has the same plan.
- **Record two lens reviews from one family.** `correctness` (with phase `unit-1`) and `maintainer`, both `anthropic`, and no decision review. Each exits 0.
- **Compare.** `reviews <run-id>`. Exit 1, and stdout has the exact lines `- missing: 1 model family among lens reviews: \`anthropic\`; tier 2 needs 2` and `- missing: no decision review for phase: \`unit-1\``.

## Gotchas

- Tier 2 and 3 plans also fail with `the charter is not approved as it stands` until the charter is approved, so the drive approves first. The drive's human is a fixed test identity in a throwaway workspace, and `--typed-by-me` records that the human typed it. Never use that flag for a real person's approval from an agent: `control-ledger cli` refuses it.
- The family name is a lower case slug (`anthropic`). `ledger append` refuses an uppercase family with exit 2 and writes nothing.
- Rule lines go to stdout. Notes about entries that are not counted go to stderr, so check them separately.
