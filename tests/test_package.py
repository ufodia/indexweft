"""Check that the personal package can operate away from its checkout."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/indexweft"


class PackagedSkill(unittest.TestCase):
    def test_routing_and_links(self):
        source = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(source.startswith("---\nname: indexweft\ndescription: "))
        self.assertIn("$indexweft", (SKILL / "agents/openai.yaml").read_text(encoding="utf-8"))
        for path in [ROOT / "README.md", *SKILL.rglob("*.md")]:
            text = path.read_text(encoding="utf-8")
            for target in re.findall(r"\]\(([^)\s]+)\)", text):
                if target.startswith(("https://", "#")):
                    continue
                link = (path.parent / target.split("#")[0]).resolve()
                self.assertTrue(link.is_relative_to(ROOT if path.parent == ROOT else SKILL))
                self.assertTrue(link.exists(), target)
        for guide in (SKILL / "references").glob("*.md"):
            self.assertIn("references/" + guide.name, source)

    def test_copy_runs_from_unrelated_folder(self):
        with tempfile.TemporaryDirectory() as parent:
            package = Path(parent) / "Türkçe dizin" / "indexweft"
            shutil.copytree(SKILL, package)
            data = package / "assets"
            script = package / "scripts"

            def run(*args):
                result = subprocess.check_output([sys.executable, "-I", "-B", *args],
                                                 cwd=parent, timeout=12)
                return json.loads(result)

            review = run(script / "audit.py", data / "after.json", "--before", data / "before.json", "--strict")
            self.assertEqual(len(review["comparison"]["cleared"]), 8)
            self.assertEqual(review["comparison"]["unverified"], [])
            search = run(script / "search_delta.py", data / "search-before.csv", data / "search-after.csv")
            self.assertEqual(search["click_delta"], 17)
            self.assertNotIn("walk.example", json.dumps(search))
