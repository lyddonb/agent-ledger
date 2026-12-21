# Unit 2 lens review, gpt-5.6-sol-high through cursor-agent (read only, 412 s)

The reviewer's combined findings as returned, with its earlier incremental passes cut. Brief: correctness, security and maintainer lenses over the diff of m1/unit2-ledger-reviews at c1c742c.

Combined review, superseding the incremental counts: no blockers.

1. **Correctness — should-fix — `src/agent_ledger/review.py:165`**  
   Malformed but parseable plan values silently disable rules. A tier-1 charter with `lenses: security` and `decision_review: "true"` records no reviews yet exits 0.

2. **Security — should-fix — `src/agent_ledger/cli.py:331`**  
   A dangling or directory-targeting `charter.md` symlink makes `is_file()` false, producing “no review plan” and exit 0 instead of unreadable/exit 2.

3. **Correctness — should-fix — `src/agent_ledger/cli.py:338`**  
   A hand-chained review after a seal is counted. It can satisfy the plan and return 0 although repository verification reports `after-seal`.

4. **Correctness — should-fix — `src/agent_ledger/cli.py:431`**  
   Warnings print only for a newly created seal. If indexing fails after writing the seal, retrying indexes it without ever warning about the unmet plan.

5. **Correctness — should-fix — `src/agent_ledger/cli.py:364`**  
   Charter read failures are inconsistent: malformed syntax is silently ignored, while `PermissionError` aborts sealing. The advisory review check should warn and still seal in both cases.

6. **Security — should-fix — `src/agent_ledger/_text.py:24`**  
   Pipe escaping is table-specific but reused in list lines. Phase `unit|1` renders as `unit\|1` in the missing-phase line. `tests/test_reviews_cli.py:222` currently locks in the wrong representation.

7. **Security — should-fix — `src/agent_ledger/_text.py:24`**  
   Empty and edge-space charter lens names are not represented faithfully: empty text becomes `(blank)`, and CommonMark normalizes surrounding spaces.

8. **Maintainer — should-fix — `tests/test_reviews_cli.py:279`**  
   `test_the_warning_names_what_reviews_prints` discards seal stderr. A warning that omits one missing rule still passes.

9. **Maintainer — nit — `tests/test_reviews_cli.py:91`**  
   The slice-length assertion cannot detect extra rows. Showing the invalid seq 5 as another table row would still pass.

10. **Maintainer — nit — `tests/test_reviews_cli.py:155`**  
    Mixed phased/unphased reviews are untested. A mutation allowing an unphased decision review to cover every named phase would pass the suite.

11. **Maintainer — nit — `docs/specs/S3-audit-ledger.md:178`**  
    Imported reviews count without being marked imported, unlike receipts. An imported security review is indistinguishable from a contemporaneous one in the table; the spec should state whether that is intentional.

11 findings in total.
