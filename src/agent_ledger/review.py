"""Reviews: a `review` entry that records one reviewer's one pass, by lens or as a decision review
(S3 "Review entries"). `parse_review` holds every rule for `data.review`, so `ledger append` and any
command that reads reviews can't disagree about what a valid review is. Only a `review` entry is a
review: the caller checks the entry's type, as `run.check_review` does."""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping

from ._text import visible
from .entry import EntryError

LENSES = ("correctness", "security", "operability", "maintainer", "customer", "compliance", "cost")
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
