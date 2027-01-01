import contextlib
import datetime
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.validate_handbook import has_yaml_comment, main, resolve_relative_dir, validate_handbook


EXPECTED_CORE_PAGES = (
    "handbook/core/separation.md",
    "handbook/core/ontology.md",
    "handbook/core/layer.md",
    "handbook/core/sizing.md",
    "handbook/core/testing.md",
    "handbook/core/lint.md",
)

EXPECTED_ORG_PAGES = (
    "handbook/org/repo.md",
    "handbook/org/review.md",
    "handbook/org/pattern.md",
    "handbook/org/decision/README.md",
    "handbook/org/decision/_template.md",
)


def run_cli(args: list[str]) -> tuple[int, str]:
    stderr_buf = io.StringIO()
    with contextlib.redirect_stderr(stderr_buf):
        code = main(args)
    return code, stderr_buf.getvalue()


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

        exit_code, stderr_text = run_cli([str(REPO_ROOT)])
        self.assertEqual(exit_code, 0, msg=stderr_text)

        for rel_page in EXPECTED_CORE_PAGES + EXPECTED_ORG_PAGES:
            self.assertTrue((REPO_ROOT / rel_page).is_file(), msg=f"Missing required page: {rel_page}")

        self.assertTrue((REPO_ROOT / ".smore-camp" / "ci.yaml").is_file())
        readme_lines = (REPO_ROOT / "README.md").read_text(encoding="utf-8").splitlines()
        for line in readme_lines:
            if line.lstrip().startswith("#"):
                self.assertFalse(line.rstrip().endswith("."), msg=f"Heading ends in a period: {line}")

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

            exit_code, stderr_text = run_cli([str(root)])
            self.assertEqual(exit_code, 1)
            self.assertIn("ERROR:", stderr_text)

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
                last_verified="2025-01-01",
            )
            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertTrue(result.ok, msg=f"Unexpected errors: {result.errors}")
            self.assertEqual(len(result.warnings), 1)
            self.assertIn("handbook/org/stale.md", result.warnings[0])

            exit_code, stderr_text = run_cli([str(root)])
            self.assertEqual(exit_code, 0)
            self.assertIn("WARNING:", stderr_text)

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

            exit_code, stderr_text = run_cli([str(root)])
            self.assertEqual(exit_code, 1)
            self.assertIn("symlinks are forbidden", stderr_text)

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
                    full_path.write_text("Banned instructions\n", encoding="utf-8")

                    result = validate_handbook(root, today=datetime.date(2027, 1, 1))
                    self.assertFalse(result.ok)
                    self.assertTrue(
                        any(rel_banned.as_posix() in err and "banned" in err for err in result.errors),
                        msg=f"Expected banned file error for {rel_banned}, got {result.errors}",
                    )
                    exit_code, _ = run_cli([str(root)])
                    self.assertEqual(exit_code, 1)

    def test_code_comments_in_python_and_yaml_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_minimal_repo(root)
            comment_marker = chr(35)
            (root / "scripts").mkdir(parents=True, exist_ok=True)
            (root / "scripts" / "sample.py").write_text(
                f"value = 1  {comment_marker} forbidden note\n",
                encoding="utf-8",
            )
            (root / ".smore-camp").mkdir(parents=True, exist_ok=True)
            (root / ".smore-camp" / "ci.yaml").write_text(
                f"auto: false\n{comment_marker} forbidden yaml note\n",
                encoding="utf-8",
            )

            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertFalse(result.ok)
            self.assertTrue(any("scripts/sample.py:1" in err for err in result.errors))
            self.assertTrue(any(".smore-camp/ci.yaml:2" in err for err in result.errors))

    def test_intermediate_symlink_and_invalid_section_dirs_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_repo, tempfile.TemporaryDirectory() as tmp_outside:
            root = Path(tmp_repo)
            outside = Path(tmp_outside)
            write_page(outside / "core" / "separation.md", name="separation", owner="core")
            write_page(outside / "org" / "repo.md", name="repo", owner="org")
            config = {
                "schema_version": 1,
                "upstream": "teslashibe/coding-handbook-template",
                "core_dir": "handbook/core",
                "org_dir": "handbook/org",
                "max_page_lines": 180,
                "stale_days": 90,
            }
            (root / "handbook.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
            (root / "handbook").symlink_to(outside)

            direct_errors: list[str] = []
            resolved = resolve_relative_dir(root, "handbook/core", "core_dir", direct_errors)
            self.assertIsNone(resolved)
            self.assertTrue(any("handbook: symlinks are forbidden" in err for err in direct_errors))

            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertFalse(result.ok)
            self.assertTrue(any("handbook: symlinks are forbidden" in err for err in result.errors))

        invalid_dirs = [".", "..", "../outside", "/abs/path", " handbook/core", "handbook/core "]
        for bad_dir in invalid_dirs:
            with self.subTest(core_dir=bad_dir):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    create_minimal_repo(root)
                    cfg = json.loads((root / "handbook.json").read_text(encoding="utf-8"))
                    cfg["core_dir"] = bad_dir
                    (root / "handbook.json").write_text(json.dumps(cfg) + "\n", encoding="utf-8")
                    result = validate_handbook(root, today=datetime.date(2027, 1, 1))
                    self.assertFalse(result.ok)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_minimal_repo(root)
            cfg = json.loads((root / "handbook.json").read_text(encoding="utf-8"))
            cfg["core_dir"] = "handbook"
            cfg["org_dir"] = "handbook/org"
            (root / "handbook.json").write_text(json.dumps(cfg) + "\n", encoding="utf-8")
            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertFalse(result.ok)
            self.assertTrue(any("distinct" in err for err in result.errors))

    def test_python_indentation_error_and_non_utf8_files_fail_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_minimal_repo(root)
            (root / "scripts").mkdir(parents=True, exist_ok=True)
            (root / "scripts" / "bad_indent.py").write_text(
                "def broken():\n    x = 1\n  y = 2\n",
                encoding="utf-8",
            )
            (root / "scripts" / "bad_utf8.py").write_bytes(b"\xff\xfe\n")
            (root / ".smore-camp").mkdir(parents=True, exist_ok=True)
            (root / ".smore-camp" / "bad_utf8.yaml").write_bytes(b"\xff\xfe\n")
            (root / "handbook" / "core" / "bad_utf8.md").write_bytes(b"\xff\xfe\n")

            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertFalse(result.ok)
            self.assertTrue(any("scripts/bad_indent.py" in err for err in result.errors))
            self.assertTrue(any("scripts/bad_utf8.py" in err for err in result.errors))
            self.assertTrue(any(".smore-camp/bad_utf8.yaml" in err for err in result.errors))
            self.assertTrue(any("handbook/core/bad_utf8.md" in err for err in result.errors))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_minimal_repo(root)
            (root / "handbook.json").write_bytes(b"\xff\xfe\n")
            result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertFalse(result.ok)
            self.assertTrue(any("handbook.json" in err for err in result.errors))

    def test_yaml_and_frontmatter_apostrophes_and_quoted_scalars(self) -> None:
        comment_marker = chr(35)
        self.assertFalse(has_yaml_comment("description: S'more Camp V2 handbook"))
        self.assertTrue(has_yaml_comment(f"description: S'more Camp V2 {comment_marker} trailing note"))
        self.assertFalse(has_yaml_comment(f'items: [it\'s, "Bob\'s {comment_marker} literal"]'))
        self.assertFalse(has_yaml_comment(f"title: 'S''more {comment_marker}1'"))
        self.assertTrue(has_yaml_comment(f"title: 'S''more' {comment_marker} trailing note"))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_minimal_repo(root)
            write_page(
                root / "handbook" / "org" / "apostrophe.md",
                name="apostrophe",
                description="S'more organization's handbook",
                owner="org",
            )
            (root / ".smore-camp").mkdir(parents=True, exist_ok=True)
            (root / ".smore-camp" / "ci.yaml").write_text(
                f'items: [team\'s, "literal {comment_marker} value"]\n',
                encoding="utf-8",
            )
            valid_result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertTrue(valid_result.ok, msg=f"Unexpected errors: {valid_result.errors}")

            (root / "handbook" / "org" / "apostrophe.md").write_text(
                "---\n"
                "name: apostrophe\n"
                f"description: S'more handbook {comment_marker} sneaky frontmatter comment\n"
                "owner: org\n"
                "last_verified: 2027-01-01\n"
                "---\n\n"
                "# Apostrophe\n",
                encoding="utf-8",
            )
            (root / ".smore-camp" / "ci.yaml").write_text(
                f"label: team's check {comment_marker} sneaky yaml comment\n",
                encoding="utf-8",
            )
            invalid_result = validate_handbook(root, today=datetime.date(2027, 1, 1))
            self.assertFalse(invalid_result.ok)
            self.assertTrue(any("apostrophe.md:3" in err for err in invalid_result.errors))
            self.assertTrue(any(".smore-camp/ci.yaml:1" in err for err in invalid_result.errors))

    def test_upstream_slug_validation(self) -> None:
        malformed_values: list[object] = [
            "",
            "/",
            "owner/",
            "/repo",
            "a/b/c",
            "owner//repo",
            " owner/repo",
            "owner/repo ",
            "owner / repo",
            "./repo",
            "../repo",
            "owner/.",
            "owner/..",
            "-owner/repo",
            "owner/---",
            "https://github.com/owner/repo",
            123,
        ]
        for bad_upstream in malformed_values:
            with self.subTest(upstream=bad_upstream):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    create_minimal_repo(root)
                    cfg = json.loads((root / "handbook.json").read_text(encoding="utf-8"))
                    cfg["upstream"] = bad_upstream
                    (root / "handbook.json").write_text(json.dumps(cfg) + "\n", encoding="utf-8")
                    result = validate_handbook(root, today=datetime.date(2027, 1, 1))
                    self.assertFalse(result.ok)
                    self.assertTrue(any("upstream" in err for err in result.errors))

        valid_values = ["teslashibe/coding-handbook-template", "acme/handbook", "a/b", "org_1/.github"]
        for good_upstream in valid_values:
            with self.subTest(upstream=good_upstream):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    create_minimal_repo(root)
                    cfg = json.loads((root / "handbook.json").read_text(encoding="utf-8"))
                    cfg["upstream"] = good_upstream
                    (root / "handbook.json").write_text(json.dumps(cfg) + "\n", encoding="utf-8")
                    result = validate_handbook(root, today=datetime.date(2027, 1, 1))
                    self.assertTrue(result.ok, msg=f"Unexpected errors for {good_upstream}: {result.errors}")


if __name__ == "__main__":
    unittest.main()
