import importlib.util
import re
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("gen_spec_tables", ROOT / "scripts" / "gen_spec_tables.py")
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)


class SpecTablesTest(unittest.TestCase):
    def test_every_generated_block_matches_the_code(self):
        self.assertEqual(gen.stale(), [], "run python scripts/gen_spec_tables.py and commit the specs")

    def test_forced_colour_does_not_reach_the_specs(self):
        with unittest.mock.patch.dict("os.environ", {"FORCE_COLOR": "1"}):
            self.assertEqual(gen.stale(), [], "argparse colour codes leaked into a generated block")

    def test_a_stale_block_is_found_and_rewritten(self):
        text = "<!-- GENERATED: default-gates (scripts/gen_spec_tables.py) -->\n| old |\n<!-- END GENERATED: default-gates -->"
        fresh = gen.render(text)
        self.assertNotEqual(fresh, text)
        self.assertIn("`spend`", fresh)
        self.assertEqual(gen.render(fresh), fresh)

    def test_every_block_in_the_specs_is_a_known_generator(self):
        for path in gen.SPECS.glob("S*.md"):
            for m in gen.BLOCK.finditer(path.read_text(encoding="utf-8")):
                self.assertIn(m["id"], gen.GENERATORS, path.name)

    def test_every_generator_is_used_in_a_spec(self):
        used = {m["id"] for p in gen.SPECS.glob("S*.md") for m in gen.BLOCK.finditer(p.read_text(encoding="utf-8"))}
        self.assertEqual(used, set(gen.GENERATORS))

    def test_every_problem_kind_the_spec_prose_describes_is_a_real_kind(self):
        text = (gen.SPECS / "S3-audit-ledger.md").read_text(encoding="utf-8")
        outside = gen.BLOCK.sub("", text)
        kinds = {k.value for k in gen.Kind}
        named = set(re.findall(r"`([a-z]+(?:-[a-z0-9]+)+)`", outside)) & {
            "non-canonical", "bad-json", "hash-mismatch", "prev-mismatch", "seq-mismatch", "run-id-mismatch",
            "torn-line", "after-seal", "unindexed-seal", "index-mismatch", "seal-commit", "base-changed",
            "not-a-file", "uncommitted"}
        self.assertTrue(named <= kinds, named - kinds)


if __name__ == "__main__":
    unittest.main()
