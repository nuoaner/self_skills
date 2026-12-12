from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_skills import audit_package


class SingleSkillAuditTests(unittest.TestCase):
    def test_isolate_package_and_never_run_its_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "skills" / "sticker"
            (good / "scripts").mkdir(parents=True)
            (root / "skills" / "uncataloged").mkdir()
            (good / "SKILL.md").write_text(
                "---\nname: sticker\ndescription: Export GIFs.\n---\n"
                "[helper](scripts/check.py)\n", encoding="utf-8",
            )
            script = good / "scripts" / "check.py"
            script.write_text("raise RuntimeError('do not execute me')\n", encoding="utf-8")
            self.assertEqual([], audit_package(root, "sticker"))
            script.write_text("def incomplete(\n", encoding="utf-8")
            self.assertTrue(any("check.py" in failure for failure in audit_package(root, "sticker")))
            script.unlink()
            self.assertTrue(any("resource link" in failure for failure in audit_package(root, "sticker")))
            self.assertTrue(audit_package(root, "../sticker"))
