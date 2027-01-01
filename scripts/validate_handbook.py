import argparse
import dataclasses
import datetime
import io
import json
import os
from pathlib import Path
import sys
import tokenize


BANNED_FILENAMES = frozenset({"AGENTS.MD", "CLAUDE.MD"})
REQUIRED_FRONTMATTER_KEYS = ("name", "description", "owner", "last_verified")
HARD_MAX_PAGE_LINES = 180


@dataclasses.dataclass
class ValidationResult:
    errors: list[str] = dataclasses.field(default_factory=list)
    warnings: list[str] = dataclasses.field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def resolve_relative_dir(root: Path, raw_path: object, field_name: str, errors: list[str]) -> Path | None:
    if not isinstance(raw_path, str) or not raw_path.strip():
        errors.append(f"handbook.json: '{field_name}' must be a non-empty string")
        return None
    rel = Path(raw_path)
    if rel.is_absolute() or ".." in rel.parts:
        errors.append(f"handbook.json: '{field_name}' must be a relative path inside the repository")
        return None
    target = root / rel
    if target.is_symlink():
        errors.append(f"{raw_path}: symlinks are forbidden")
        return None
    if not target.exists() or not target.is_dir():
        errors.append(f"handbook.json: directory '{raw_path}' for '{field_name}' does not exist")
        return None
    return target


def check_python_comments(file_path: Path, rel_path: str, errors: list[str]) -> None:
    try:
        source = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"{rel_path}: unable to read file: {exc}")
        return
    try:
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        for token in tokens:
            if token.type == tokenize.COMMENT:
                line_no = token.start[0]
                errors.append(f"{rel_path}:{line_no}: code comments are forbidden")
    except tokenize.TokenError as exc:
        errors.append(f"{rel_path}: invalid Python syntax while scanning tokens: {exc}")


def has_yaml_comment(line: str) -> bool:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if in_double and ch == "\\":
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            continue
        if ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return True
    return False


def check_yaml_comments(file_path: Path, rel_path: str, errors: list[str]) -> None:
    try:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        errors.append(f"{rel_path}: unable to read file: {exc}")
        return
    for line_no, raw_line in enumerate(lines, start=1):
        if has_yaml_comment(raw_line):
            errors.append(f"{rel_path}:{line_no}: code comments are forbidden")


def scan_repository_tree(root: Path, errors: list[str]) -> None:
    if root.is_symlink():
        errors.append(f"{root}: symlinks are forbidden")
        return

    def walk_dir(current: Path) -> None:
        try:
            entries = sorted(os.scandir(current), key=lambda item: item.name)
        except OSError as exc:
            errors.append(f"{current}: unable to scan directory: {exc}")
            return

        for entry in entries:
            entry_path = Path(entry.path)
            rel_path = entry_path.relative_to(root).as_posix()
            is_banned = entry.name.upper() in BANNED_FILENAMES
            if entry.is_symlink():
                errors.append(f"{rel_path}: symlinks are forbidden")
                if is_banned:
                    errors.append(f"{rel_path}: {entry.name} is banned everywhere at any depth")
                continue
            if is_banned:
                errors.append(f"{rel_path}: {entry.name} is banned everywhere at any depth")
                if entry.is_dir(follow_symlinks=False):
                    walk_dir(entry_path)
                continue
            if entry.name in {".git", "__pycache__"}:
                continue
            if entry.is_dir(follow_symlinks=False):
                walk_dir(entry_path)
            elif entry.is_file(follow_symlinks=False):
                if entry.name.endswith(".py"):
                    check_python_comments(entry_path, rel_path, errors)
                elif entry.name.endswith((".yaml", ".yml")):
                    check_yaml_comments(entry_path, rel_path, errors)

    walk_dir(root)


def parse_frontmatter(lines: list[str], rel_path: str, errors: list[str]) -> dict[str, str] | None:
    if not lines or lines[0].strip() != "---":
        errors.append(f"{rel_path}: missing opening YAML frontmatter delimiter '---'")
        return None

    end_index = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_index = idx
            break

    if end_index is None:
        errors.append(f"{rel_path}: missing closing YAML frontmatter delimiter '---'")
        return None

    metadata: dict[str, str] = {}
    for line_offset, raw_line in enumerate(lines[1:end_index], start=2):
        stripped = raw_line.strip()
        if not stripped:
            continue
        if has_yaml_comment(raw_line):
            errors.append(f"{rel_path}:{line_offset}: comments are forbidden in frontmatter")
            continue
        if ":" not in raw_line:
            errors.append(f"{rel_path}:{line_offset}: invalid frontmatter entry")
            continue
        key, raw_value = raw_line.split(":", 1)
        clean_key = key.strip()
        clean_value = raw_value.strip()
        if len(clean_value) >= 2 and clean_value[0] == clean_value[-1] and clean_value[0] in {"'", '"'}:
            clean_value = clean_value[1:-1].strip()
        if not clean_key:
            errors.append(f"{rel_path}:{line_offset}: empty frontmatter key")
            continue
        if clean_key in metadata:
            errors.append(f"{rel_path}:{line_offset}: duplicate frontmatter key '{clean_key}'")
            continue
        metadata[clean_key] = clean_value

    return metadata


def validate_markdown_page(
    page_path: Path,
    root: Path,
    max_page_lines: int,
    stale_days: int,
    today: datetime.date,
    result: ValidationResult,
) -> None:
    rel_path = page_path.relative_to(root).as_posix()
    try:
        content = page_path.read_text(encoding="utf-8")
    except OSError as exc:
        result.errors.append(f"{rel_path}: unable to read markdown page: {exc}")
        return

    lines = content.splitlines()
    if len(lines) > max_page_lines:
        result.errors.append(
            f"{rel_path}: page has {len(lines)} lines, exceeding max_page_lines ({max_page_lines})"
        )

    metadata = parse_frontmatter(lines, rel_path, result.errors)
    if metadata is None:
        return

    for key in REQUIRED_FRONTMATTER_KEYS:
        if not metadata.get(key):
            result.errors.append(f"{rel_path}: missing or empty required frontmatter field '{key}'")

    last_verified_raw = metadata.get("last_verified", "")
    if last_verified_raw:
        if len(last_verified_raw) != 10:
            result.errors.append(f"{rel_path}: 'last_verified' must use YYYY-MM-DD format")
            return
        try:
            verified_date = datetime.date.fromisoformat(last_verified_raw)
        except ValueError:
            result.errors.append(f"{rel_path}: invalid ISO date in 'last_verified': '{last_verified_raw}'")
            return
        age_days = (today - verified_date).days
        if age_days > stale_days:
            result.warnings.append(
                f"{rel_path}: page is stale ({age_days} days old, exceeds stale_days={stale_days})"
            )


def collect_markdown_pages(directory: Path) -> list[Path]:
    pages: list[Path] = []

    def walk_md(current: Path) -> None:
        for entry in sorted(os.scandir(current), key=lambda item: item.name):
            if entry.is_symlink():
                continue
            entry_path = Path(entry.path)
            if entry.is_dir(follow_symlinks=False):
                walk_md(entry_path)
            elif entry.is_file(follow_symlinks=False) and entry.name.endswith(".md"):
                pages.append(entry_path)

    walk_md(directory)
    return pages


def validate_handbook(root: Path, today: datetime.date | None = None) -> ValidationResult:
    result = ValidationResult()
    reference_date = today if today is not None else datetime.date.today()

    if not root.exists() and not root.is_symlink():
        result.errors.append(f"{root}: repository root does not exist")
        return result

    scan_repository_tree(root, result.errors)
    if root.is_symlink():
        return result

    config_path = root / "handbook.json"
    if config_path.is_symlink():
        return result
    if not config_path.exists() or not config_path.is_file():
        result.errors.append("handbook.json: required configuration file is missing")
        return result

    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        result.errors.append(f"handbook.json: invalid JSON: {exc}")
        return result

    if not isinstance(config, dict):
        result.errors.append("handbook.json: top-level JSON value must be an object")
        return result

    schema_version = config.get("schema_version")
    if not is_strict_int(schema_version) or schema_version != 1:
        result.errors.append("handbook.json: 'schema_version' must be integer 1")

    upstream = config.get("upstream")
    if not isinstance(upstream, str) or "/" not in upstream.strip():
        result.errors.append("handbook.json: 'upstream' must be an 'owner/repo' string")

    max_page_lines = config.get("max_page_lines")
    if not is_strict_int(max_page_lines) or max_page_lines < 1 or max_page_lines > HARD_MAX_PAGE_LINES:
        result.errors.append(
            f"handbook.json: 'max_page_lines' must be an integer between 1 and {HARD_MAX_PAGE_LINES}"
        )
        effective_max_lines = HARD_MAX_PAGE_LINES
    else:
        effective_max_lines = int(max_page_lines)

    stale_days = config.get("stale_days")
    if not is_strict_int(stale_days) or stale_days < 1:
        result.errors.append("handbook.json: 'stale_days' must be a positive integer")
        effective_stale_days = 90
    else:
        effective_stale_days = int(stale_days)

    core_dir = resolve_relative_dir(root, config.get("core_dir"), "core_dir", result.errors)
    org_dir = resolve_relative_dir(root, config.get("org_dir"), "org_dir", result.errors)

    if core_dir is not None and org_dir is not None and core_dir.resolve() == org_dir.resolve():
        result.errors.append("handbook.json: 'core_dir' and 'org_dir' must be distinct directories")

    for section_name, section_dir in (("core_dir", core_dir), ("org_dir", org_dir)):
        if section_dir is None:
            continue
        pages = collect_markdown_pages(section_dir)
        if not pages:
            result.errors.append(f"handbook.json: '{section_name}' contains no markdown pages")
            continue
        for page in pages:
            validate_markdown_page(
                page,
                root,
                effective_max_lines,
                effective_stale_days,
                reference_date,
                result,
            )

    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="validate_handbook.py")
    parser.add_argument("root", nargs="?", default=None)
    args = parser.parse_args(argv)

    repo_root = Path(args.root) if args.root is not None else Path(__file__).resolve().parent.parent
    result = validate_handbook(repo_root)

    for warning in result.warnings:
        print(f"WARNING: {warning}", file=sys.stderr)

    for error in result.errors:
        print(f"ERROR: {error}", file=sys.stderr)

    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
