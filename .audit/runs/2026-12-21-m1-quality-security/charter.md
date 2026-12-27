---
run_id: 2026-12-21-m1-quality-security
title: "M1: review entries the ledger can check, and charter rules for lenses and the spec rung"
tier: 2                      # 1 routine, 2 significant, 3 critical
predicate: "On main, tests/test_m1_run.py drives a tier 3 test run whose charter passes `ledger charter check`, and `ledger reviews` exits 0 for it and exits 1 on each copy with one planned lens review, the second model family, or one phase's decision review removed; and `ledger reviews 2026-12-21-m1-quality-security` exits 0 for this run before it is sealed"
scope: [src/agent_ledger/**, tests/**, docs/specs/**, scripts/gen_spec_tables.py, ROADMAP.md, README.md, pyproject.toml, uv.lock, .changes/**, .agents/skills/verify-ledger/**, .audit/runs/2026-12-21-m1-quality-security/**, .audit/INDEX.jsonl]
budget: {usd: 50, tokens: 8000000, wall_clock: 8h, max_parallel_agents: 3}
estimate: {usd: 34, tokens: 5000000, wall_clock: 6h, calls: {rollouts: 0, reviews: 12}}
gates: [migration, delete-data, public-api, deploy, auth-permissions, new-dependency, secrets, outbound-message, license, spend]
staffing:
  - {role: orchestrator, tool: claude-code, model: fable, count: 1, why: "holds the run branch and the ledger, writes the spec text, reads every diff"}
  - {role: code, tool: claude-code, model: sonnet, count: 1, isolation: worktree, why: "one unit at a time; units 2 to 4 each build on the one before"}
  - {role: reviewers, tool: claude-code, model: opus, count: 1, why: "interrogate each unit pull request"}
  - {role: reviewers, tool: cursor-agent, model: "gpt-5.6-sol-high", count: 1, why: "a second model family on each unit pull request, read only"}
review: {lenses: [correctness, security, maintainer], decision_review: true}
spec_level: property-tests
rollback: {review-entry-check: "the append check fires only on an entry that carries data.review, so reverting the pull request leaves every ledger verifying; entries already written are plain review entries to older versions", charter-check-rules: "revert the pull request; approvals are bound to a charter's hash and are not touched by the check", release: "no tag is cut in this run, so nothing installed changes until Beau tags 1.4.0"}
soc2: {approved_before_build: true, tested: true, independent_review: true, recorded: true}
---

# M1: review entries the ledger can check, and charter rules for lenses and the spec rung

## Goal

For Beau and for agents running tier 2 and tier 3 work. A charter promises reviews: which lenses, on how many model families, and a decision review at tier 3. Today nobody can check from the ledger that those reviews ran. Done means a run's reviews are recorded in one shape, one command compares them with the charter, and `ledger charter check` holds a charter to the lens panel and the spec rung its tier calls for.

The plan is the "Governed agent runs" doc (a Claude Docs artifact, not a file in `plans/`). Its M1 list gives this repo three things, from its S4 and S5: the spec ladder in the charter, lenses by tier, and decision review recorded as `review` entries. Its M1 gate is "survey PRs merged on agent-kit and one app repo, and a tier 3 test run with decision review". The second half is this repo's part. The first half lands in agent-kit, so M1's gate does not pass when this run closes, and M2's trigger stays unmet until the survey pull requests merge. Neither the plan's S1 nor its S3 defines a shape for review data or a place for the rung's reason (both read 2026-12-20), so units 1 and 3 propose them.

What is already built, read on main at `a3a876b`:

- The charter has `spec_level` with the four rungs, `review.lenses` and `review.decision_review` (`charter.py` lines 43 to 49). Tier 2 and 3 must set all three. Tier 3 must list `security` and set `decision_review: true` (lines 440 to 447). So the plan's criterion "a tier 3 charter without a spec rung fails `ledger charter check`" passes today.
- `review` is an entry type, and `ledger append` writes one.

What is missing, with the evidence:

- **Review entries have no shape.** The 53 `review` entries in this project (13 of its 18 runs have any) use 37 different sets of `data` keys: `reviewer` or `reviewers`, `lens` or `lenses` or neither, `blockers`, `findings`, `verdict`, `result`. Three have empty `data`. Only 3 name a lens, and 1 marks a decision review. No tool can read them.
- **Nothing compares a charter's review plan with the reviews recorded.** S1's criterion "Close reports planned versus recorded calls and spend" is unticked, with the note that the comparison is not built.
- **Lens names are free text.** A tier 2 charter with `lenses: [secuirty]` passes `check`. The plan's S5 names seven lenses and a panel per tier; `check` knows neither.
- **The rung has no reason.** S4 says the charter "records the rung and why". There is nowhere for the why that `check` reads.

## Scope and non-scope

**In scope:** the `ledger` CLI and charter contract in `src/agent_ledger/`, their tests, specs S1 and S3 (and the table generator if a new generated table needs it), this repo's `ROADMAP.md` (M1's entry only), the README status line, the version in `pyproject.toml` and `uv.lock`, change records under `.changes/`, the `verify-ledger` skill's feature map, and this run's own folder.

**Not in scope:**

- agent-kit. Its charter template, the Large work item playbook's step 11, show-me-your-work and interrogate must teach agents to write the new shape and to pick the panel by tier. Until they do, only runs that read S3 write marked review entries. That is a follow-up for agent-kit's roadmap, listed under Risks. Other sessions are working in agent-kit now.
- The rest of the plan's M1: the `/correct` survey, the security baseline, the security lens triggers on a diff, bias checks, blind comparison and the `make-doors-two-way` principle. All land in agent-kit.
- A format bump. The review shape is a convention inside `data`, as receipts and flags are. `ledger verify` does not check it.
- Wiring `ledger reviews` into `ledger verify`, `ledger seal` as a refusal, or the `ledger-verify` Action. In this run it reports and sets an exit code, and `seal` only warns.
- The `new-dependency` gate's four recorded checks and the review entry for a new MCP server (S4's security baseline). Neither is in this repo's M1 row.
- Tagging or publishing 1.4.0. Unit 4 sets the version; the tag is Beau's.

## Plan

Each unit is one pull request from a branch cut from main, opened as a draft and marked ready once its reviews are answered. Beau merges each one. This branch is the run branch: it holds only the run folder and merges last, with a merge commit.

1. **Review entries (Feature playbook).** S3 gains a "Review entries" section. A marked review is a `review` entry whose `data` has a `review` object: `kind` (`lens` or `decision`), `lenses` (a non-empty list, required when `kind` is `lens`: one reviewer often covers several lenses in one pass, as 2 of the 3 past entries that name a lens show), `model`, `family`, `tool`, and optional `phase`, `findings`, `open` and `independent`. One entry is one reviewer's one pass. `ledger append` refuses a marked review that breaks the rules, checked again after redaction, as it does for receipts. A `review` entry with no `data.review` is unchanged. **Done when:** property-style tests with fixed seeds show every malformed `data.review` is refused and every well-formed one is written; and the replay below is at its ceiling.
   **Replay (this unit adds a check that can refuse an entry):** run the new append rule over all 53 existing `review` entries in this project. Ceiling, written before the replay: 0 of 53 refused, because none carries `data.review`. Any refusal stops the unit, and the result goes to Beau before the pull request is marked ready.
2. **`ledger reviews RUN_ID` (Feature playbook).** It prints the run's marked reviews as a Markdown table and compares them with the charter: each lens in `review.lenses` has a review; a tier 2 or 3 run has reviews from two model families; with `decision_review: true`, every `phase` that has a lens review also has a decision review, and there is at least one; and the number of marked reviews beside `estimate.calls.reviews`. The count is printed and never changes the exit code, because an estimate is not a promise. Exit 0 when the plan is met, 1 when something planned is missing or the run fails verify, 2 unreadable. Text from entries is escaped as `ledger receipts` escapes it. `ledger seal` warns when the comparison fails, and still seals. **Done when:** tests drive each missing case to exit 1 and name what is missing; a review entry holding a pipe, a line break and a bidi override cannot add a row or markup; and S1's criterion on planned versus recorded calls names its test for the reviews half.
   **Replay:** run `ledger reviews` over the 13 existing runs that have a charter. It refuses nothing, so there is no fire-rate ceiling. Expected: all 13 report missing reviews, since no entry is marked. The table goes to Beau with the pull request, so the cost of adopting the shape is known before anything depends on the exit code.
3. **Charter check: the panel by tier and the rung's reason (Feature playbook).** `check` accepts only the seven lens names from the plan's S5 (`correctness`, `security`, `operability`, `maintainer`, `customer`, `compliance`, `cost`). Tier 2 needs `correctness` and `maintainer`. Tier 3 adds `security` (required today), `operability` and `compliance`. A new key, `spec_why`, holds the reason for the rung: required at tier 3, allowed at any tier. `charter new` writes the panel for the tier. **Done when:** tests show each missing or misspelled lens and a missing `spec_why` named with its line; the generated tables in S1 match the code; and the replay is at its ceiling.
   **Replay:** run the new `check` over the 13 existing charters in this project. Ceiling, written before the replay: at most 2 of 13 fail, and only these two. They are the only two charters on record that dropped `maintainer`, and the second is the only tier 3 charter on record, so the rule as written fails every tier 3 charter approved so far: agent-kit's `2026-11-27-r32-hook-gates` (tier 2) and quality's `2026-11-22-protect-gates` (tier 3, which also lacks `compliance` and `spec_why`). If any other charter fails, the unit stops and the result goes to Beau. Those two charters stay approved either way: approval is bound to the charter's hash, and nothing in CI runs `check` on a merged charter (grep of this repo's workflows and Action, and of agent-kit and agentfiles, 2026-12-20).
4. **The gate run and release prep (Feature playbook).** `tests/test_m1_run.py`, beside `test_m0_run.py`, drives a tier 3 run in a scratch repo through the CLI: `charter new --tier 3`, fill, `check`, `init`, two reviewers from different families who each cover all five tier 3 lenses in each of two phases (4 lens review entries), a decision review per phase (2 entries), then `ledger reviews`, `seal` and `verify`. It then removes one piece at a time and expects exit 1. The `verify-ledger` skill's feature map gains the new command. The version becomes 1.4.0, the README status line and `ROADMAP.md` M1 entry are updated to say this repo's part of M1 is built and the gate still waits on agent-kit's survey, and a change record is written. **Done when:** the predicate's first half passes in CI on the pull request.
5. **Close.** This run records its own reviews in the new shape from unit 1 on, using the branch's code, so `ledger reviews 2026-12-21-m1-quality-security` must exit 0 before the seal. Walked through unit 2's rules: each unit is a `phase`; each of its two reviewers writes one entry with `lenses: [correctness, security, maintainer]`, so all three lenses are covered on two families (8 lens review entries over four units); and each unit has one decision review (4 entries). That is the 12 reviews in the estimate. Unit 1's own reviews are recorded once its code exists on the branch. Then the spend comparison, lessons, session archive and seal, per the playbook.

Units run in order. Unit 2 reads the shape unit 1 defines, unit 3 is independent of 1 and 2 but edits the same spec file as unit 2, and unit 4 needs all three.

## Gates and rollback

`public-api` fires in units 1, 2 and 3: a new refusal in `ledger append`, a new command, and stricter `ledger charter check` with a new front matter key. All three are additive for existing ledgers, and unit 3 is stricter for new charters. The run records one `gate` entry after `ledger init` naming the three changes, and no unit pull request opens until Beau answers it. Approving this charter does not answer the gate; a separate reply does.

No other gate is expected. Adding any dependency is `new-dependency`: this repo is standard library only, and the run adds none. `spend` fires at any budget limit, or if the predicate has not moved after two units with half the budget spent.

Rollback is reverting a unit's pull request. No chain written before or during the run stops verifying, because `verify` checks none of this. No tag is cut, so installed copies of `ledger` stay at 1.3.0 until Beau tags.

## Staffing and why

One orchestrator on the run branch, one `code` agent at a time in its own worktree, and two reviewers from different model families per unit: opus in Claude Code, and gpt-5.6-sol-high through `cursor-agent`, which only reads. The units are sequential, so more code agents would only collide on `cli.py` and S3. The cap of 3 parallel agents covers one code agent and two reviewers.

## Guardrails

- The specs are the contract: each unit's pull request changes the spec text and the code together, and `tests/test_spec_tables.py` and `tests/test_spec_acceptance.py` fail when they disagree.
- `.agents/checklist.json` item `entry-format` applies to unit 1: run this branch's `verify` on the sealed runs here and on another repo's ledgers written by 1.3.0, and expect no new failure.
- Each unit's tests run locally for the files it changes; CI runs the full suite on push.
- Other sessions are working in sibling repos. Before editing a file outside `src/agent_ledger/**`, `docs/specs/**`, `tests/**` and `ROADMAP.md`, the run checks `inflight.py` for another claim on it. On 2026-12-20 it showed no other claim in agent-ledger.
- This run is attended: Beau answers the gate and merges each pull request. The policy asks for a sandbox when a tier 2 run is unattended. Claude Code here runs in a worktree, not a sandbox, so the run does not continue unattended past a gate or a merge.

## Security notes

- `ledger reviews` prints text that an agent wrote into an entry, into a table that lands in a pull request. That text is data: it goes through the same escaping as `ledger receipts`, and unit 2 tests that it cannot add a row, a column or markup, or display as something else.
- A review entry is a claim. The ledger shows the entry was not edited; it cannot show the review happened or that the `family` named is true. `ledger reviews` checks that the plan was recorded as met, and S3 will say so in the words it uses for receipts.
- The actor is still not authenticated, so an agent can write a review naming any model. Review of the pull request and the session archive are the check, as for approvals in M0.
- Redaction runs on review entries as on any entry; the rules are checked again after it. Tests use only fake secrets that match the patterns.

## Review plan

interrogate on each unit pull request on opus and gpt-5.6-sol-high. Each reviewer covers the correctness, security and maintainer lenses and is recorded as one review entry. Each finding is fixed or answered before the pull request is marked ready. A decision review after each unit: a reviewer on a different model from the orchestrator reads `ledger show` for the run and checks each decision against its evidence. That is more than tier 2 requires; the run does it so that its own ledger exercises what it builds. verify-work on the real CLI at close, with the `verify-ledger` skill.

## Budget and estimate

The budget is the policy's tier 2 ceiling: $50, 8 million tokens, 8 hours. The estimate is $34 and 5 million tokens: four units at about $6 each for code and orchestration, 8 lens reviews and 4 decision reviews at about $0.75 each, and about $1 for close. The criterion-receipts run, of similar size in this repo, is the basis; its figures were estimates too. Claude Code does not report billed spend to the agent, so the budget is advisory: every `spend` entry carries `estimate: true` and says how it was worked out. Dollars are the main measure; tokens exclude cache reads.

## Risks (pre-mortem)

- **The shape lands and nobody writes it.** agent-kit's playbooks still tell agents to write free-form review data. Caught by: unit 2's replay shows all 13 past runs with no marked review, and the close names the agent-kit follow-up (charter template, playbook step 11, show-me-your-work, interrogate by tier) with its source, this section.
- **Unit 3 is too strict.** A charter may have good reason to drop `maintainer`, as two past charters did. Caught by: the replay's ceiling names those two, and Beau sees it before the rule merges. If the answer is that the panel is a default and not a floor, unit 3 shrinks to the lens names and `spec_why`.
- **Two model families is not checkable from a name.** `family` is what the writer says it is. Caught by: the Security notes say so, and the decision review reads the reviewers' output, not only the entries.
- **The phase rule is wrong for runs without phases.** Caught by: the rule needs one decision review per `phase` that a lens review names, and at least one overall, so a run that names no phase needs exactly one.
- **The predicate is met by a scripted run only.** The plan's gate says "test run", and this run's own ledger is the second, real use. A first tier 3 run by an agent that learned the shape from agent-kit is not part of this run.
