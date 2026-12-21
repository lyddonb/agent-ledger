"""Shared test fixtures: random but seeded chains, and byte-level ledger surgery."""
import hashlib
import random
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from agent_ledger._canon import canonical_bytes  # noqa: E402
from agent_ledger.entry import (  # noqa: E402
    HUMAN_ONLY_TYPES, AgentActor, ChainHead, EntryType, HumanActor, encode_line, next_entry,
)

RUN_ID = "2026-11-08-property"
T0 = datetime(2026, 11, 8, 12, 0, 0, tzinfo=timezone.utc)

# Characters that stress the canonical form: JSON escapes, non-ASCII, astral plane, U+2028, DEL.
_TEXT_POOL = list("abcxyz019 _-./:#@") + ['"', "\\", "/", "é", "中", "😀", "ß"]
_DATA_POOL = _TEXT_POOL + ["\u2028", "\n", "\t", "\x00", "\x1b", "\x7f"]


def rand_text(rng: random.Random, pool=_TEXT_POOL) -> str:
    return "".join(rng.choice(pool) for _ in range(rng.randint(1, 24)))


def rand_value(rng: random.Random, depth: int = 0):
    roll = rng.random()
    if depth >= 3 or roll < 0.5:
        return rng.choice([
            None, True, False, 0, -1, rng.randint(-(2**53 - 1), 2**53 - 1), rand_text(rng, _DATA_POOL),
        ])
    if roll < 0.75:
        return [rand_value(rng, depth + 1) for _ in range(rng.randint(0, 3))]
    return {rand_key(rng): rand_value(rng, depth + 1) for _ in range(rng.randint(0, 3))}


def rand_key(rng: random.Random) -> str:
    return rng.choice("abcdefghijklmnopqrstuvwxyz") + "".join(
        rng.choice("abcz019_") for _ in range(rng.randint(0, 8)))


def rand_actor(rng: random.Random, human: bool):
    if human:
        return HumanActor(rng.choice(["lyddonb", "a-reviewer"]), "lyddonb@github")
    session = "".join(rng.choice("0123456789abcdef") for _ in range(8))
    return AgentActor(f"beau-agent@claude-code#{session[:4]}", "lyddonb@github", "claude-code",
                      rng.choice(["opus", "sonnet"]), session)


def build_chain(rng: random.Random, n: int, run_id: str = RUN_ID) -> list[bytes]:
    """n valid, chained ledger lines (each ending in LF)."""
    head = ChainHead.genesis(run_id)
    lines = []
    for i in range(n):
        etype = rng.choice(list(EntryType))
        human = etype in HUMAN_ONLY_TYPES or rng.random() < 0.2
        entry = next_entry(
            head, now=T0 + timedelta(seconds=i), actor=rand_actor(rng, human), type=etype,
            summary=rand_text(rng), why=rand_text(rng),
            evidence=[rand_text(rng) for _ in range(rng.randint(0, 3))],
            data={rand_key(rng): rand_value(rng) for _ in range(rng.randint(0, 3))},
        )
        lines.append(encode_line(entry))
        head = entry.head
    return lines


def resign(line: bytes, **changes) -> bytes:
    """Apply `changes` to a line's fields and recompute its hash, as a forger with write access would."""
    import json
    obj = json.loads(line)
    obj.update(changes)
    obj.pop("hash")
    obj["hash"] = hashlib.sha256(canonical_bytes(obj)).hexdigest()
    return canonical_bytes(obj) + b"\n"


GROWTH_STEP = 8
GROWTH_LIMIT = 20


def cpu_growth(work, small, large, rounds: int = 3) -> float:
    """How much longer work(large) takes than work(small), in CPU time, best of `rounds`
    interleaved runs. CPU time leaves out time spent waiting for a core, so a busy machine
    doesn't change the answer. With large GROWTH_STEP times small, linear code gives about
    GROWTH_STEP and quadratic code about its square; GROWTH_LIMIT sits between the two."""
    work(small)
    best_small = best_large = float("inf")
    for _ in range(rounds):
        start = time.process_time()
        work(small)
        best_small = min(best_small, time.process_time() - start)
        start = time.process_time()
        work(large)
        best_large = min(best_large, time.process_time() - start)
    return best_large / best_small


def fill_placeholders(text):
    """Fill every TODO a `ledger charter new` template leaves, with values that pass `charter check`."""
    return (text.replace("TODO: the observable result that means the run is done", "it is done")
            .replace("{usd: TODO, tokens: TODO, wall_clock: TODO, max_parallel_agents: TODO}",
                     "{usd: 40, tokens: 6000000, wall_clock: 6h, max_parallel_agents: 4}")
            .replace("{usd: TODO, tokens: TODO, wall_clock: TODO, calls: {rollouts: 0, reviews: TODO}}",
                     "{usd: 25, tokens: 3500000, wall_clock: 3h, calls: {rollouts: 0, reviews: 4}}")
            .replace("model: [TODO]", "model: [opus]").replace("model: TODO", "model: sonnet")
            .replace("[TODO]", "[src/**]")
            .replace("spec_level: TODO", "spec_level: property-tests")
            .replace("TODO: why this rung fits the risk and what can be formalized", "retries need ordering proofs")
            .replace('{TODO: "TODO: how each risky change is undone"}', '{migration: "expand then contract"}')
            .replace("TODO: units in order, each verifiable on its own.", "Units.")
            .replace("TODO: a short pre-mortem.", "Pre-mortem.")
            .replace("TODO", "Text."))
