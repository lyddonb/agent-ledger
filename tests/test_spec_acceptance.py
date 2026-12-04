import importlib
import re
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
SPECS = TESTS.parent / "docs" / "specs"
BOX = re.compile(r"^\s*[-*] \[(?P<mark>[ x])\] (?P<text>.*)$")
ID = re.compile(r"`(test_[a-z0-9_]+(?:\.[A-Za-z0-9_]+)+)`")
TICKED = re.compile(r"\bProof(?: in another repo)?: ")
OPEN = re.compile(r"\bNo test yet: \S")


def resolve(test_id: str) -> str | None:
    """Why `module.Class.method` names no test in this repo's tests, or None when it does."""
    parts = test_id.split(".")
    if len(parts) != 3:
        return f"{test_id} is not module.TestCase.test_method"
    module_name, class_name, method = parts
    if not (TESTS / f"{module_name}.py").is_file():
        return f"no tests/{module_name}.py"
    if str(TESTS) not in sys.path:
        sys.path.insert(0, str(TESTS))
    try:
        module = importlib.import_module(module_name)
    except Exception as e:
        return f"tests/{module_name}.py does not import: {e}"
    cls = getattr(module, class_name, None)
    if not (isinstance(cls, type) and issubclass(cls, unittest.TestCase)):
        return f"{module_name} has no TestCase {class_name}"
    if not method.startswith("test") or not callable(getattr(cls, method, None)):
        return f"{class_name} has no test {method}"
    return None


def box_problems(line: str) -> list[str]:
    m = BOX.match(line)
    if not m:
        return []
    text, ticked = m["text"], m["mark"] == "x"
    ids = ID.findall(text)
    if not ticked:
        if ids:
            return ["an unticked box names a test; tick it or say what the test misses"]
        return [] if OPEN.search(text) else ["an unticked box must say `No test yet: <why>`"]
    if not TICKED.search(text):
        return ["a ticked box must say `Proof: <test id>`"]
    if not ids and "Proof in another repo: " not in text:
        return ["a ticked box names no test id"]
    return [f"{i}: {why}" for i in ids if (why := resolve(i))]


def acceptance_boxes(path: Path):
    text = path.read_text(encoding="utf-8")
    section = text.split("## Acceptance criteria", 1)
    if len(section) != 2:
        return []
    return [line for line in section[1].splitlines() if BOX.match(line)]


class SpecAcceptanceTest(unittest.TestCase):
    def test_every_box_in_the_specs_has_a_test_that_exists(self):
        for path in sorted(SPECS.glob("S*.md")):
            boxes = acceptance_boxes(path)
            self.assertTrue(boxes, f"{path.name} has no acceptance boxes")
            for line in boxes:
                with self.subTest(path.name, box=line[:70]):
                    self.assertTrue(BOX.match(line), f"not a checkbox line: {line}")
                    self.assertEqual(box_problems(line), [])

    def test_a_box_naming_a_missing_test_fails(self):
        line = "- [x] It works. Proof: `test_charter.ApprovalTest.test_not_a_real_test`"
        self.assertEqual(len(box_problems(line)), 1)
        self.assertIn("no test test_not_a_real_test", box_problems(line)[0])
        self.assertTrue(box_problems("- [x] It works. Proof: `test_nope.Cls.test_x`"))
        self.assertTrue(box_problems("- [x] X. Proof: `test_charter.Nope.test_x`. Proof in another repo: none"))
        self.assertTrue(box_problems("  * [x] It works. Proof: `test_nope.Cls.test_x`"))

    def test_a_box_with_no_test_fails(self):
        self.assertTrue(box_problems("- [x] It works."))
        self.assertTrue(box_problems("- [x] It works. Proof: nothing"))
        self.assertTrue(box_problems("- [ ] It works."))

    def test_a_real_test_and_an_honest_open_box_pass(self):
        real = "`test_charter.ApprovalTest.test_an_agent_cannot_approve`"
        self.assertEqual(box_problems(f"- [x] It works. Proof: {real}"), [])
        self.assertEqual(box_problems("- [ ] It works. No test yet: not built."), [])
        self.assertTrue(box_problems(f"- [ ] It works. Proof: {real}"))


if __name__ == "__main__":
    unittest.main()
