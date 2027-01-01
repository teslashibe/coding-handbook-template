import datetime
import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.validate_handbook import main, validate_handbook


def write_page(
    path: Path,
    *,
    name: str = "sample-page",
    description: str = "Sample handbook page",
    owner: str = "core",
    last_verified: str = "2027-01-01",
    body_lines: int = 5,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = [
        "---",
        f"name: {name}",
        f"description: {description}",
        f"owner: {owner}",
        f"last_verified: {last_verified}",
        "---",
        "",
        f"# {name}",
    ]
    filler = [f"Line {idx}" for idx in range(1, body_lines + 1)]
    path.write_text("\n".join(header + filler) + "\n", encoding="utf-8")


def create_minimal_repo(root: Path, *, max_page_lines: int = 180, stale_days: int = 90) -> None:
    config = {
        "schema_version": 1,
        "upstream": "teslashibe/coding-handbook-template",
        "core_dir": "handbook/core",
        "org_dir": "handbook/org",
        "max_page_lines": max_page_lines,
        "stale_days": stale_days,
    }
    (root / "handbook.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    write_page(root / "handbook" / "core" / "separation.md", name="separation", owner="core")
    write_page(root / "handbook" / "org" / "repo.md", name="repo", owner="org")


class ValidateHandbookTests(unittest.TestCase):
    def test_canonical_repository_is_valid(self) -> None:
        result = validate_handbook(REPO_ROOT, today=datetime.date(2027, 1, 1))
        self.assertTrue(result.ok, msg=f"Unexpected errors: {result.errors}")
        self.assertEqual(result.warnings, [])
        self.assertEqual(main([str(REPO_ROOT)]), 0)

    def test_valid_minimal_repository_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_minimal_repo(root)
            write_page(
                root / "handbook" / "core" / "exact_limit.md",
                name="exact-limit",
                body_lines=172,
            )
            exact_lines = (root / "handbook" / "core" / "exact_limit.md").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(exact_lines), 180)

            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertTrue(result.ok, msg=f"Unexpected errors: {result.errors}")
            self.assertEqual(result.warnings, [])

    def test_over_180_line_page_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_minimal_repo(root)
            write_page(
                root / "handbook" / "core" / "oversized.md",
                name="oversized",
                body_lines=173,
            )
            lines = (root / "handbook" / "core" / "oversized.md").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 181)

            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertFalse(result.ok)
            self.assertTrue(any("oversized.md" in err and "181" in err for err in result.errors))
            self.assertEqual(main([str(root)]), 1)

    def test_max_page_lines_above_180_in_config_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_minimal_repo(root, max_page_lines=181)
            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertFalse(result.ok)
            self.assertTrue(any("max_page_lines" in err for err in result.errors))

    def test_stale_page_emits_warning_without_failing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_minimal_repo(root, stale_days=90)
            write_page(
                root / "handbook" / "org" / "stale.md",
                name="stale-page",
                owner="org",
                last_verified="2026-09-01",
            )
            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertTrue(result.ok, msg=f"Unexpected errors: {result.errors}")
            self.assertEqual(len(result.warnings), 1)
            self.assertIn("handbook/org/stale.md", result.warnings[0])
            self.assertEqual(main([str(root)]), 0)

    def test_missing_frontmatter_field_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_minimal_repo(root)
            bad_page = root / "handbook" / "core" / "bad.md"
            bad_page.write_text(
                "---\nname: bad\ndescription: missing owner\nlast_verified: 2027-01-01\n---\n\n# Bad\n",
                encoding="utf-8",
            )
            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertFalse(result.ok)
            self.assertTrue(any("owner" in err for err in result.errors))

    def test_symlink_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_minimal_repo(root)
            target = root / "handbook" / "core" / "separation.md"
            link = root / "handbook" / "org" / "linked.md"
            link.symlink_to(target)

            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertFalse(result.ok)
            self.assertTrue(any("linked.md" in err and "symlink" in err for err in result.errors))
            self.assertEqual(main([str(root)]), 1)

    def test_agents_md_and_claude_md_banned_at_any_depth(self) -> None:
        banned_paths = [
            Path("AGENTS.md"),
            Path("CLAUDE.md"),
            Path("handbook/AGENTS.md"),
            Path("handbook/org/decision/CLAUDE.md"),
            Path("nested/deep/path/agents.md"),
            Path(".claude/CLAUDE.md"),
        ]
        for rel_banned in banned_paths:
            with self.subTest(path=rel_banned.as_posix()):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    create_minimal_repo(root)
                    full_path = root / rel_banned
                    full_path.parent.mkdir(parents=True, exist_ok=True)
                    full_path.write_text("# Banned\n", encoding="utf-8")

                    result = validate_handbook(root, today=datetime.date(2027, 1, 1))
                    self.assertFalse(result.ok)
                    self.assertTrue(
                        any(rel_banned.as_posix() in err and "banned" in err for err in result.errors),
                        msg=f"Expected banned file error for {rel_banned}, got {result.errors}",
                    )
                    self.assertEqual(main([str(root)]), 1)


if __name__ == "__main__":
    unittest.main()
