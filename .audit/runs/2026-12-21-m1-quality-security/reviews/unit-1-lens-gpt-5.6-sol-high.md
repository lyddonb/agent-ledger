# Unit 1 lens review, gpt-5.6-sol-high through cursor-agent (read only, 332 s)

The reviewer's findings as returned, with its preamble cut. Brief: correctness, security and maintainer lenses over `git diff origin/main..HEAD` on m1/unit1-review-entries at eba4281.

1. **Correctness — should-fix — `docs/specs/S3-audit-ledger.md:150`, `src/agent_ledger/review.py:83-89`**  
   The spec says only a `review` object marks an entry, but the code treats any `review` key as opting in. For example, `--data '{"review":"external-reference"}'` is refused even though the literal spec defines it as unmarked. Clarify the spec or change the marker check.

2. **Security — blocker — `src/agent_ledger/run.py:194-211`, `src/agent_ledger/review.py:51-57`**  
   Post-redaction validation checks only shape, not whether required identifying values changed. A valid review with `"model":"gpt-5"` and `--redact-pattern gpt-5` is accepted and written with `"model":"[REDACTED:policy_1]"`; `tool` behaves likewise. This violates the requirement to refuse when redaction changes a value the review needs. The existing test at `tests/test_review.py:132-139` only uses `family`, whose placeholder happens to fail the slug regex.

3. **Maintainer — should-fix — `tests/test_review.py:164-174`, `src/agent_ledger/verify.py:142-145`**  
   No behavior test pins the requirement that malformed historical marked reviews still pass `ledger verify`. A future maintainer could call `parse_review` from `decode_entry` or verification, causing an older entry such as `{"review":{"kind":"plan"}}` to fail verification while all review tests remain green.

Review principles used: Boundary Discipline for the redaction boundary, Test Behavior Not Implementation for the missing compatibility test, and Prove It Works for read-only in-memory probes.

**Total findings: 3.**
