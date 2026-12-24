# S1. Run charter, rigor tiers and budget

> **Status: draft.** Mirrors S1 in the "Governed agent runs" plan doc, which stays canonical until you approve this spec. After approval, this file is canonical.

A run charter is the one document a human approves before a large run starts. It fixes scope, gates, staffing, rigor and budget, and everything the run does afterward is checked against it.

**Lands in:** agent-ledger (the `ledger charter` commands) and agent-kit (the playbook and template, in the bstack plugin). **Milestone:** M0 (rendering to audio and video: M2). **Requirements:** R1, R2, R8, R9, R15.

## What ships

- agent-kit: a new beau-mode playbook, `large-work-item.md`. beau-mode routes to it when the work spans several PRs, runs unattended, or touches a default gate. figure-it-out calls it as its framing phase.
- agent-kit: a charter template, `references/charter-template.md`, in beau-mode.
- agent-ledger: the `ledger charter` commands (listed below).

## The charter file

Path: `.audit/runs/<run-id>/charter.md`. The run id is `<yyyy-mm-dd>-<slug>`. Front matter carries the fields tools read; the body carries the prose a person reads.

```yaml
---
run_id: 2026-10-20-export-retries
title: Make export retries idempotent
tier: 2                      # 1 routine, 2 significant, 3 critical
predicate: "60k-row export writes 60,000 rows after a mid-run retry"
scope: [src/export/**, tests/export/**]
budget: {usd: 40, tokens: 6000000, wall_clock: 6h, max_parallel_agents: 4}
estimate: {usd: 25, tokens: 3500000, wall_clock: 3h, calls: {rollouts: 0, reviews: 4}}
gates: [migration, new-dependency, public-api, spend]   # from policy, plus any added here
staffing:
  - {role: code, tool: claude-code, model: sonnet, count: 2, isolation: worktree}
  - {role: reviewers, tool: claude-code, model: [opus, sonnet], count: 2}
review: {lenses: [correctness, operability, maintainer], decision_review: false}
spec_level: property-tests   # types | schemas | property-tests | model-check
rollback: {migration: "expand then contract; old column kept until PR 3"}
soc2: {approved_before_build: true, tested: true, independent_review: true, recorded: true}
---
```

A heading may add words after its name, such as `## Risks (pre-mortem)`; `## SOC 2 gaps` is added when a `soc2` value is not `true`.

### The `ledger charter` commands (M0 unit 5)

<!-- GENERATED: charter-commands (scripts/gen_spec_tables.py) -->
| Usage | Summary |
|---|---|
| `ledger charter new --title TITLE [--tier {1,2,3}] [--date DATE] slug` | write a template charter for a new run |
| `ledger charter check [--require-approved] RUN_ID` | check a charter against its tier, and show its approval |
| `ledger charter approve --actor ACTOR --sha256 HEX [--why WHY] [--quote QUOTE] [--channel CHANNEL] [--relayed-by RELAYED_BY] [--typed-by-me] [--redact-pattern REGEX] RUN_ID` | record a human's approval of the charter as it is now |
| `ledger charter render` | read the charter aloud or as video (M2, not built) |
<!-- END GENERATED: charter-commands -->

Behavior beyond the usage above:

- **`ledger charter new`**: Writes the template to `.audit/runs/<run-id>/charter.md`; its `TODO` placeholders fail `check` until filled in. The `review` line ends with a comment listing the lens names. Refuses an existing charter
- **`ledger charter check`**: Prints the charter's full sha256, its `title` and every other value the tools enforce, as they read it; then every problem for its tier with its line, and the approval state. Exit 0 complete, 1 problems (or not approved, with `--require-approved`), 2 unreadable
- **`ledger charter approve`**: `--sha256` is the hash (at least 12 hex characters) that `check` printed for the version the human reviewed; a charter edited since is refused. The approval must say who typed it (S3 "Who typed a human's entry"): an agent relaying it passes `--relayed-by` and `--quote`, and `--quote` must contain that prefix, so the archived session shows which version the human approved; the human approving in their own terminal passes `--typed-by-me`, recorded as `data.self_typed`. With neither, or both, it is refused. Appends an `approval` entry whose `data.charter_sha256` (and evidence) is the charter's sha256, plus `supersedes` when it replaces an earlier approval. The charter must pass `check` and the run must be started (`ledger init`); the actor must be human. Approving the same bytes again is a no-op

The front matter holds exactly these keys; the body sections follow in order.

<!-- GENERATED: charter-fields (scripts/gen_spec_tables.py) -->
| Front matter key | Nested keys |
|---|---|
| `run_id` |  |
| `title` |  |
| `tier` |  |
| `predicate` |  |
| `scope` |  |
| `budget` | `usd`, `tokens`, `wall_clock`, `max_parallel_agents` |
| `estimate` | `usd`, `tokens`, `wall_clock`, `calls` |
| `gates` |  |
| `staffing` |  |
| `review` | `lenses`, `decision_review` |
| `spec_level` |  |
| `spec_why` |  |
| `rollback` |  |
| `soc2` | `approved_before_build`, `tested`, `independent_review`, `recorded` |

`spec_level` is one of `types`, `schemas`, `property-tests`, `model-check`.

Body sections, in order: Goal, Scope and non-scope, Plan, Gates and rollback, Staffing and why, Guardrails, Security notes, Review plan, Budget and estimate, Risks.
<!-- END GENERATED: charter-fields -->

**What `check` requires.** Every tier: `run_id` (equal to the folder), `title`, `tier` (1 to 3), `predicate`, a non-empty `scope`, and `gates` holding every default gate from S2 (a charter adds gates, never removes one). Tier 2 and 3 add `budget` (positive `usd`, `tokens`, `max_parallel_agents`, and a `wall_clock` like `90m`, `8h` or `2d`), `estimate` (with `calls`, and no figure over the budget), `staffing` (each with role, tool, model and a positive count), `review` (`lenses` and `decision_review`), `spec_level`, `rollback`, `soc2` (all its keys), and the body sections in order. Tier 3 adds `decision_review: true` and `spec_why`. Three rules cover the review panel and the spec rung. `review.lenses`, when present, must be a list at any tier. Every lens in it must be one of the lens names listed under Rigor tiers, and none may repeat. The tier sets the minimum panel, listed there too. A charter may add lenses. An unknown lens is named as JSON text. A missing or empty `review.lenses` at tier 2 or 3 gets the one message about `review`, not a panel message as well. A tier 3 charter needs `spec_why`, the reason for its `spec_level`. At any tier a `spec_why` that is present must be readable text: no invisible, control or bidi character, even written as an escape such as `\u200b`, and at least one letter or digit. At every tier: no unknown field at the top level or in `budget`, `estimate`, `review` or `soc2` (a field nothing enforces would mislead a reviewer); `budget` and `estimate` are checked whenever present; `estimate.calls` counts are whole numbers; `scope` holds paths or `repo: [paths]` items; a `soc2` value other than `true` needs a `## SOC 2 gaps` section; no placeholder (`TODO`, `TBD`, `FIXME`, `XXX`, any case) in a key, value or the body.

**Approval state.** The ledger is the source of truth: the charter is approved when the latest approval entry names its exact sha256, stale when that approval names an earlier version (the charter was edited, so it is back to draft), and draft otherwise. Only a human entry counts. Approvals written before these commands carry the hash only in evidence, as exactly `charter.md sha256 <hex>` or `charter.md sha256 <hex>, as committed in <commit>`; `check` reads that form too.

**Binding approval to what was read.** The approving human reads `check`'s output (the enforced values and the sha256) and gives the hash prefix with the approval, such as "Approved c37ae9b1a466". The agent relays it with `--sha256`, `--quote` and `--relayed-by`; a human approving in their own terminal passes `--typed-by-me` instead, so no approval is recorded without saying who typed it. In M0 the actor is not authenticated, so this binds the approval to the transcript that the session archive keeps; signed approvals come with M4.

**The front matter subset.** Charters are read without a YAML library, so the front matter is limited to `key: value` lines; plain scalars (whole numbers, `true`, `false`, `null`, and unquoted text); double- or single-quoted strings; flow lists `[a, b]` and maps `{k: v}`, nested; and a key followed by `  - item` lines, where an item is a value or one `key: value` pair. Comments start with ` #` outside quotes. Anchors, block scalars, nested block maps and tabs are refused with the line, so a field is never read wrong. So are plain values a YAML parser would type differently (`0x1f`, `1e3`, `.5`, `2026-11-10`, `10:30`, `yes`, `On`, `-`, a leading `#`, a flow `?` or `key:`): quote them. Unicode line breaks (U+0085, U+2028, U+2029), other control characters and bidi overrides are refused anywhere in the charter, and zero-width characters in the front matter, because each can make the text a person sees differ from what is parsed. `tests/vectors/charter-yaml.json` holds PyYAML's reading of 800 generated values, and the reader must agree wherever it accepts one.

## Lifecycle

A run moves through fixed states, and every move is a ledger entry (S3):

1. **draft**: the agent grounds itself cheaply (how, why, recall; no fan-outs) and writes the charter. `ledger charter check` validates it.
2. **approved**: a human approves. The ledger records who and the charter's hash. Editing the charter after this returns it to draft.
3. **running**: the agent works without asking about reversible, in-budget work.
4. **gated**: a gate was reached. Only that thread stops; independent units continue. The human's answer is a `gate-answer` entry that says who typed it (S3), then the run returns to running.
5. **closing**: verify against the predicate, run the tier's reviews, propose levers and lessons.
6. **sealed**: the chain is sealed into the PR (S3). Or **abandoned**, with a reason entry.

## Rigor tiers

| Tier | When | What runs |
|---|---|---|
| 1. Routine | Reversible, small blast radius | Playbook, verify-work, one reviewer. No charter needed unless unattended |
| 2. Significant | Several PRs, shared code, user-facing changes | Charter, ledger, interrogate with two model families and the lenses tier 2 requires (listed below), live verification lanes |
| 3. Critical | One-way doors, money, permissions, customer data, migrations | Tier 2 plus architect with arena, the extra lenses tier 3 requires (listed below), decision review, formal or property specs where feasible, a human review per PR |

The lens names are the ones a marked review may carry (S3 "Review entries"), so a charter can never plan a lens that no review can record. The tier decides the minimum panel and a charter may add lenses.

<!-- GENERATED: lens-panels (scripts/gen_spec_tables.py) -->
The lens names are `correctness`, `security`, `operability`, `maintainer`, `customer`, `compliance`, `cost`.

| Tier | Lenses `review.lenses` must include |
|---|---|
| 2 | `correctness`, `maintainer` |
| 3 | `correctness`, `maintainer`, `security`, `operability`, `compliance` |

| Lens | What it hunts for |
|---|---|
| `correctness` | Wrong behavior, missed cases, broken invariants |
| `security` | Injection, auth gaps, secrets, unsafe defaults |
| `operability` | What on-call sees: errors, logs, rollback, timeouts |
| `maintainer` | What the next agent copying this code will get wrong |
| `customer` | What a user notices: UX, latency, data shown |
| `compliance` | Personal data, retention, audit gaps |
| `cost` | Wasted work, hot paths, runaway spend |
<!-- END GENERATED: lens-panels -->

## Budget

- Three limits, all required for tier 2 and 3: dollars, tokens, wall-clock time. Plus a cap on parallel agents.
- Dollars are the main measure, since they weight each kind of token by its price. Tokens count input, output and cache writes, but not cache reads. An agent re-reads its cached context on every turn, so counting cache reads would trip the token limit on any long run while adding little cost. The ledger reports cache reads separately (S3 "Spend entries").
- The estimate lists planned calls (executions, reviews, panels). At close, the ledger CLI compares the plan with recorded calls and flags any difference, as Harness² does with its budget identity.
- Reaching any limit is the `spend` gate. `ledger spend <run-id>` adds up the run's spend entries against `budget.usd` and `budget.tokens` and exits non-zero at either limit (S3 "Spend entries"), so check it each time a unit's spend is recorded. A stop-loss applies too: if the predicate hasn't moved in N units and half the budget is spent, stop and write up.
- Where a tool reports no spend, the budget is advisory and the charter says so.

## Rendering (M2)

`ledger charter render --audio` reads the charter aloud as a two-minute briefing; `--video` narrates generated slides. Both come from the Markdown file on demand and are not committed.

## Acceptance criteria

- [ ] beau-mode routes a multi-PR or unattended task to the Large work item playbook. No test yet: the playbook is agent-kit prose with no check.
- [x] `ledger charter check` rejects a charter missing any required field for its tier. Proof: `test_charter.CheckTest.test_each_required_field_is_named_when_missing`, `test_charter.CheckTest.test_tier_1_needs_only_the_basics`.
- [x] `ledger charter check` rejects a lens it does not know and a charter missing a lens its tier requires. Proof: `test_charter.CheckTest.test_an_unknown_or_repeated_lens_is_named_with_the_review_line_at_every_tier`, `test_charter.CheckTest.test_each_missing_panel_lens_is_named`.
- [x] A tier 3 charter without a spec rung or its reason fails `ledger charter check`. Proof: `test_charter.CheckTest.test_spec_why_is_required_at_tier_3_and_checked_wherever_it_appears`, `test_charter.CheckTest.test_tier_3_needs_the_full_panel_a_spec_why_and_decision_review`.
- [x] Approving writes a ledger entry with the approver and the charter hash; editing afterward forces re-approval. Proof: `test_charter.ApprovalTest.test_approve_records_the_hash_and_editing_returns_it_to_draft`.
- [ ] A test run reaches a gate, stops only that thread, and resumes after an approval entry. No test yet: gate stops are agent behavior, and only the `gate` and `gate-answer` entry types are built.
- [ ] Close reports planned versus recorded calls and spend. No test yet: the reviews half is `ledger reviews` (S3) and the spend half is `ledger spend`, but one command comparing all planned calls with recorded ones is not built.
- [ ] One real tier 2 run completes end to end with an approved charter. No test yet: ROADMAP.md records the gate run that did this; it is a run, not a test.
