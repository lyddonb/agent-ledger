"""Writes the tables in docs/specs that restate the code, between GENERATED markers.

    python scripts/gen_spec_tables.py          rewrite the blocks
    python scripts/gen_spec_tables.py --check  exit 1 if a block is stale
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from agent_ledger import charter, cli  # noqa: E402
from agent_ledger.entry import HUMAN_ONLY_TYPES, EntryType  # noqa: E402
from agent_ledger.review import LENS_HUNTS, LENSES  # noqa: E402
from agent_ledger.verify import Kind  # noqa: E402

SPECS = ROOT / "docs" / "specs"
BLOCK = re.compile(r"(<!-- GENERATED: (?P<id>[a-z-]+) \(scripts/gen_spec_tables\.py\) -->\n)(?P<body>.*?)(<!-- END GENERATED: (?P=id) -->)", re.S)


def _usage(parser) -> str:
    plain = re.sub(r"\x1b\[[0-9;]*m", "", parser.format_usage())
    text = " ".join(plain.removeprefix("usage:").split())
    return text.replace(" [-h]", "", 1).replace(" [--root ROOT]", "")


def _subcommands(parser):
    for action in parser._actions:
        if action.__class__.__name__ == "_SubParsersAction":
            helps = {a.dest: a.help for a in action._choices_actions}
            return [(name, sp, helps.get(name)) for name, sp in action.choices.items()]
    return []


def _command_rows(charter_only: bool):
    rows = []
    for name, sp, help_text in _subcommands(cli.build_parser()):
        if (name == "charter") != charter_only:
            continue
        children = _subcommands(sp)
        if children:
            rows += [(_usage(csp), chelp) for _child, csp, chelp in children]
        else:
            rows.append((_usage(sp), help_text))
    return rows


def _table(rows) -> str:
    out = ["| Usage | Summary |", "|---|---|"]
    out += [f"| `{u.replace('|', chr(92) + '|')}` | {h} |" for u, h in rows]
    return "\n".join(out)


def commands() -> str:
    return _table(_command_rows(False))


def charter_commands() -> str:
    return _table(_command_rows(True))


def entry_types() -> str:
    names = ", ".join(f"`{t.value}`" for t in EntryType)
    human = ", ".join(f"`{t.value}`" for t in EntryType if t in HUMAN_ONLY_TYPES)
    return f"{names}. Only a human actor may write {human}."


def problem_kinds() -> str:
    return ", ".join(f"`{k.value}`" for k in Kind)


def gates_table() -> str:
    out = ["| Gate | Fires when |", "|---|---|"]
    out += [f"| `{g}` | {fires} |" for g, fires in charter.GATE_FIRES.items()]
    return "\n".join(out)


def charter_fields() -> str:
    out = ["| Front matter key | Nested keys |", "|---|---|"]
    for key in charter.TOP_KEYS:
        nested = charter.NESTED_KEYS.get(key)
        out.append(f"| `{key}` | {', '.join(f'`{k}`' for k in nested) if nested else ''} |")
    out.append("")
    out.append("`spec_level` is one of " + ", ".join(f"`{s}`" for s in charter.SPEC_LEVELS) + ".")
    out.append("")
    out.append("Body sections, in order: " + ", ".join(charter.BODY_SECTIONS) + ".")
    return "\n".join(out)


def lens_panels() -> str:
    names = ", ".join(f"`{lens}`" for lens in LENSES)
    out = [f"The lens names are {names}.", "", "| Tier | Lenses `review.lenses` must include |", "|---|---|"]
    out += [f"| {tier} | {', '.join(f'`{lens}`' for lens in panel)} |" for tier, panel in charter.PANELS.items()]
    out += ["", "| Lens | What it hunts for |", "|---|---|"]
    out += [f"| `{name}` | {hunts} |" for name, hunts in LENS_HUNTS]
    return "\n".join(out)


GENERATORS = {
    "cli-commands": commands,
    "charter-commands": charter_commands,
    "entry-types": entry_types,
    "problem-kinds": problem_kinds,
    "default-gates": gates_table,
    "charter-fields": charter_fields,
    "lens-panels": lens_panels,
}


def render(text: str) -> str:
    def swap(m):
        gen = GENERATORS.get(m["id"])
        if gen is None:
            raise SystemExit(f"unknown GENERATED block id {m['id']!r}; known: {', '.join(GENERATORS)}")
        return f"{m[1]}{gen()}\n{m[4]}"
    return BLOCK.sub(swap, text)


def stale() -> list[Path]:
    out = []
    for path in sorted(SPECS.glob("S*.md")):
        text = path.read_text(encoding="utf-8")
        if render(text) != text:
            out.append(path)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ns = ap.parse_args(argv)
    if ns.check:
        bad = stale()
        for p in bad:
            print(f"{p.relative_to(ROOT)}: a GENERATED block is stale; run python scripts/gen_spec_tables.py", file=sys.stderr)
        return 1 if bad else 0
    for path in SPECS.glob("S*.md"):
        text = path.read_text(encoding="utf-8")
        new = render(text)
        if new != text:
            path.write_text(new, encoding="utf-8")
            print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
