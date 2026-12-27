"""Reviews: a `review` entry that records one reviewer's one pass, by lens or as a decision review
(S3 "Review entries"). `parse_review` holds every rule for `data.review`, so `ledger append` and any
command that reads reviews can't disagree about what a valid review is. Only a `review` entry is a
review: the caller checks the entry's type, as `run.check_review` does. `collect_reviews` and
`compare` read a run's reviews against its charter's review plan (S3 "Review entries")."""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping, Sequence

from ._text import code_span, inline_span, visible
from .entry import Entry, EntryError, EntryType

LENS_HUNTS = (
    ("correctness", "Wrong behavior, missed cases, broken invariants"),
    ("security", "Injection, auth gaps, secrets, unsafe defaults"),
    ("operability", "What on-call sees: errors, logs, rollback, timeouts"),
    ("maintainer", "What the next agent copying this code will get wrong"),
    ("customer", "What a user notices: UX, latency, data shown"),
    ("compliance", "Personal data, retention, audit gaps"),
    ("cost", "Wasted work, hot paths, runaway spend"),
)
LENSES = tuple(name for name, _ in LENS_HUNTS)
FAMILY_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


class ReviewKind(Enum):
    LENS = "lens"
    DECISION = "decision"


@dataclass(frozen=True)
class Reviewer:
    model: str
    family: str
    tool: str


@dataclass(frozen=True)
class LensReview:
    reviewer: Reviewer
    lenses: tuple[str, ...]
    phase: str | None = None
    findings: int | None = None
    open: int | None = None
    independent: bool | None = None


@dataclass(frozen=True)
class DecisionReview:
    reviewer: Reviewer
    phase: str | None = None
    findings: int | None = None
    open: int | None = None
    independent: bool | None = None


def _refuse(rule: str) -> EntryError:
    return EntryError("schema", rule)


def _text(obj: Mapping[str, Any], key: str) -> str:
    if key not in obj:
        raise _refuse(f"data.review.{key} is required")
    value = obj[key]
    if not isinstance(value, str) or not value or value != value.strip() or visible(value) != value:
        raise _refuse(f"data.review.{key} must be non-empty text with no space at either end and no "
                      f"invisible, control or bidi character")
    return value


def _count(obj: Mapping[str, Any], key: str) -> int | None:
    if key not in obj:
        return None
    value = obj[key]
    if type(value) is not int or value < 0:  # bool is an int subclass; refuse it
        raise _refuse(f"data.review.{key} must be a non-negative integer")
    return value


def _lenses(obj: Mapping[str, Any]) -> tuple[str, ...]:
    raw = obj.get("lenses")
    if not isinstance(raw, (list, tuple)) or not raw:
        raise _refuse("data.review.lenses is required for a lens review and must be a non-empty list")
    for lens in raw:
        if not isinstance(lens, str) or lens not in LENSES:
            raise _refuse("data.review.lenses must each be one of " + ", ".join(LENSES))
    if len(set(raw)) != len(raw):
        raise _refuse("data.review.lenses must not repeat a lens")
    return tuple(raw)


def parse_review(data: Mapping[str, Any]) -> LensReview | DecisionReview | None:
    """The review in a review entry's `data`, or None when `data` has no `review` key.
    Raises EntryError("schema", ...) naming the key and the rule when the review breaks one."""
    if "review" not in data:
        return None
    raw = data["review"]
    if not isinstance(raw, Mapping):
        raise _refuse("data.review must be an object")

    kinds = {k.value: k for k in ReviewKind}
    kind = raw.get("kind")
    if not isinstance(kind, str) or kind not in kinds:
        raise _refuse("data.review.kind is required and must be one of " + ", ".join(kinds))
    if kinds[kind] is ReviewKind.LENS:
        lenses = _lenses(raw)
    elif "lenses" in raw:
        raise _refuse("data.review.lenses is not allowed on a decision review")

    model = _text(raw, "model")
    family = _text(raw, "family")
    if not FAMILY_RE.fullmatch(family):
        raise _refuse("data.review.family must be a slug such as anthropic or openai: lowercase letters "
                      "and digits, joined by single dashes")
    reviewer = Reviewer(model, family, _text(raw, "tool"))

    phase = _text(raw, "phase") if "phase" in raw else None
    findings = _count(raw, "findings")
    open_ = _count(raw, "open")
    if findings is not None and open_ is not None and open_ > findings:
        raise _refuse("data.review.open can't be more than data.review.findings")
    independent = raw.get("independent")
    if "independent" in raw and type(independent) is not bool:
        raise _refuse("data.review.independent must be true or false")

    if kinds[kind] is ReviewKind.LENS:
        return LensReview(reviewer, lenses, phase, findings, open_, independent)
    return DecisionReview(reviewer, phase, findings, open_, independent)


@dataclass(frozen=True)
class ReviewRow:
    review: LensReview | DecisionReview
    seq: int
    imported: bool = False  # the entry carries data.imported: transcribed from an older record


@dataclass(frozen=True)
class Collected:
    rows: tuple[ReviewRow, ...]      # valid marked reviews, in seq order
    invalid: tuple[int, ...] = ()    # seqs of marked reviews that break the rules
    unmarked: tuple[int, ...] = ()   # seqs of review entries with no `data.review`


def collect_reviews(entries: Sequence[Entry]) -> Collected:
    rows: list[ReviewRow] = []
    invalid: list[int] = []
    unmarked: list[int] = []
    for e in entries:
        if e.type is not EntryType.REVIEW:
            continue
        try:
            review = parse_review(e.data)
        except EntryError:
            invalid.append(e.seq)
            continue
        if review is None:
            unmarked.append(e.seq)
        else:
            rows.append(ReviewRow(review, e.seq, "imported" in e.data))
    return Collected(tuple(rows), tuple(invalid), tuple(unmarked))


@dataclass(frozen=True)
class ReviewPlan:
    lenses: tuple[str, ...]
    tier: int | None
    decision_review: bool
    planned: int | None  # estimate.calls.reviews
    unreadable: tuple[str, ...] = ()  # keys whose value the reader doesn't understand

    @classmethod
    def from_charter(cls, fields: Mapping[str, Any]) -> ReviewPlan | None:
        """The plan in a charter's front matter, or None when it has no `review` map. A `tier`,
        `review.lenses` or `review.decision_review` the reader doesn't understand is named in
        `unreadable`, not dropped."""
        review = fields.get("review")
        if not isinstance(review, Mapping):
            return None
        unreadable: list[str] = []
        tier = fields.get("tier")
        if type(tier) is not int or tier not in (1, 2, 3):
            unreadable.append("tier")
            tier = None
        lenses = review.get("lenses", [])
        if not isinstance(lenses, list) or not all(isinstance(l, str) for l in lenses):
            unreadable.append("review.lenses")
            lenses = []
        decision_review = review.get("decision_review", False)
        if type(decision_review) is not bool:
            unreadable.append("review.decision_review")
            decision_review = False
        estimate = fields.get("estimate")
        calls = estimate.get("calls") if isinstance(estimate, Mapping) else None
        planned = calls.get("reviews") if isinstance(calls, Mapping) else None
        return cls(tuple(dict.fromkeys(lenses)), tier, decision_review,
                   planned if type(planned) is int else None, tuple(unreadable))


@dataclass(frozen=True)
class Check:
    ok: bool
    text: str


@dataclass(frozen=True)
class Comparison:
    checks: tuple[Check, ...]
    count: str

    @property
    def missing(self) -> tuple[Check, ...]:
        return tuple(c for c in self.checks if not c.ok)


def _names(items: Sequence[str]) -> str:
    return ", ".join(inline_span(i) for i in items)


def compare(plan: ReviewPlan, rows: Sequence[ReviewRow], unapproved: str | None = None) -> Comparison:
    """Each rule of the plan against the valid marked reviews. The count is information, not a rule.
    `unapproved` says in plain words why the charter is not approved as it stands; it is a rule only
    at tier 2 and 3."""
    lens_rows = [r.review for r in rows if isinstance(r.review, LensReview)]
    decisions = [r.review for r in rows if isinstance(r.review, DecisionReview)]
    checks = [Check(False, f"the charter's review plan can't be read: {key}") for key in plan.unreadable]
    if unapproved is not None and plan.tier in (2, 3):
        checks.append(Check(False, f"the charter is not approved as it stands ({unapproved})"))

    if plan.lenses:
        reviewed = {lens for r in lens_rows for lens in r.lenses}
        absent = [lens for lens in plan.lenses if lens not in reviewed]
        checks.append(Check(False, f"lenses never reviewed: {_names(absent)}") if absent
                      else Check(True, f"every planned lens was reviewed: {_names(plan.lenses)}"))

    if plan.tier in (2, 3):
        families = sorted({r.reviewer.family for r in lens_rows})
        found = f"{len(families)} model {'family' if len(families) == 1 else 'families'} among lens reviews" + (
            f": {_names(families)}" if families else "")
        checks.append(Check(len(families) >= 2, found if len(families) >= 2
                            else f"{found}; tier {plan.tier} needs 2"))

    if plan.decision_review:
        phases = sorted({r.phase for r in lens_rows if r.phase is not None})
        decided = {r.phase for r in decisions}
        absent = [p for p in phases if p not in decided]
        if absent:
            checks.append(Check(False, f"no decision review for phase: {_names(absent)}"))
        elif not decisions:
            checks.append(Check(False, "no decision review recorded"))
        else:
            checks.append(Check(True, f"decision review recorded ({len(decisions)})"))

    recorded = f"{len(rows)} marked {'review' if len(rows) == 1 else 'reviews'} recorded"
    count = recorded if plan.planned is None else f"{recorded}, {plan.planned} planned in estimate.calls.reviews"
    return Comparison(tuple(checks), count)


HEADER = ("Seq", "Kind", "Lenses", "Model", "Family", "Tool", "Phase", "Findings", "Open")


def _row(row: ReviewRow) -> tuple[str, ...]:
    r = row.review
    kind, lenses = ("lens", r.lenses) if isinstance(r, LensReview) else ("decision", ())

    def opt(text: str | None) -> str:
        return code_span(text) if text is not None else ""

    def number(n: int | None) -> str:
        return str(n) if n is not None else ""

    return (str(row.seq) + (", imported" if row.imported else ""), kind, opt(", ".join(lenses) if lenses else None), code_span(r.reviewer.model),
            code_span(r.reviewer.family), code_span(r.reviewer.tool), opt(r.phase), number(r.findings),
            number(r.open))


def render_table(rows: Sequence[ReviewRow]) -> str:
    """A Markdown table, built as `receipt.render_table` is: every piece of entry text sits in a
    code span, and the other cells are fixed words and integers."""
    lines = [HEADER, ("---",) * len(HEADER), *(_row(r) for r in rows)]
    return "\n".join("| " + " | ".join(cells) + " |" for cells in lines)


def render_comparison(comparison: Comparison) -> str:
    lines = [f"- {'ok' if c.ok else 'missing'}: {c.text}" for c in comparison.checks]
    return "\n".join([*lines, f"- count: {comparison.count}"])
