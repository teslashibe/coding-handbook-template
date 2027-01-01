import argparse
import dataclasses
import datetime
import io
import json
import os
from pathlib import Path
import re
import sys
import tokenize


BANNED_FILENAMES = frozenset({"AGENTS.MD", "CLAUDE.MD"})
REQUIRED_FRONTMATTER_KEYS = ("name", "description", "owner", "last_verified")
HARD_MAX_PAGE_LINES = 180
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
UPSTREAM_OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?$")
UPSTREAM_REPO_RE = re.compile(r"^[A-Za-z0-9._-]+$")


@dataclasses.dataclass
class ValidationResult:
    errors: list[str] = dataclasses.field(default_factory=list)
    warnings: list[str] = dataclasses.field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_valid_upstream(value: object) -> bool:
    if not isinstance(value, str) or value != value.strip():
        return False
    parts = value.split("/")
    if len(parts) != 2:
        return False
    owner, repo = parts
    if not owner or not repo:
        return False
    if owner in {".", ".."} or repo in {".", ".."}:
        return False
    if not UPSTREAM_OWNER_RE.fullmatch(owner):
        return False
    if not UPSTREAM_REPO_RE.fullmatch(repo) or not any(ch.isalnum() for ch in repo):
        return False
    return True


def resolve_relative_dir(root: Path, raw_path: object, field_name: str, errors: list[str]) -> Path | None:
    if not isinstance(raw_path, str) or not raw_path.strip():
        errors.append(f"handbook.json: '{field_name}' must be a non-empty string")
        return None
    if raw_path != raw_path.strip():
        errors.append(f"handbook.json: '{field_name}' must not have leading or trailing whitespace")
        return None
    rel = Path(raw_path)
    if rel.is_absolute() or ".." in rel.parts or not rel.parts:
        errors.append(f"handbook.json: '{field_name}' must be a relative path inside the repository")
        return None

    current = root
    for part in rel.parts:
        current = current / part
        if current.is_symlink():
            rel_display = current.relative_to(root).as_posix()
            symlink_error = f"{rel_display}: symlinks are forbidden"
            if symlink_error not in errors:
                errors.append(symlink_error)
            return None

    target = current
    if not target.exists() or not target.is_dir():
        errors.append(f"handbook.json: directory '{raw_path}' for '{field_name}' does not exist")
        return None

    try:
        resolved_root = root.resolve(strict=True)
        resolved_target = target.resolve(strict=True)
    except OSError as exc:
        errors.append(f"handbook.json: unable to resolve '{raw_path}' for '{field_name}': {exc}")
        return None

    if resolved_target == resolved_root or not resolved_target.is_relative_to(resolved_root):
        errors.append(f"handbook.json: '{field_name}' must resolve inside the repository")
        return None

    return target


def check_python_comments(file_path: Path, rel_path: str, errors: list[str]) -> None:
    try:
        source = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        errors.append(f"{rel_path}: unable to read file: {exc}")
        return
    try:
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        for token in tokens:
            if token.type == tokenize.COMMENT:
                line_no = token.start[0]
                errors.append(f"{rel_path}:{line_no}: code comments are forbidden")
    except (tokenize.TokenError, IndentationError, SyntaxError) as exc:
        errors.append(f"{rel_path}: invalid Python syntax while scanning tokens: {exc}")


def is_mapping_colon(line: str, idx: int, flow_depth: int, seen_block_colon: bool) -> bool:
    if line[idx] != ":" or (flow_depth == 0 and seen_block_colon):
        return False
    next_ch = line[idx + 1] if idx + 1 < len(line) else ""
    return not next_ch or next_ch.isspace() or (flow_depth > 0 and next_ch in (",", "]", "}"))


def has_yaml_comment(line: str) -> bool:
    state = "start"
    flow_depth = 0
    seen_block_colon = False
    idx = 0
    length = len(line)

    while idx < length:
        ch = line[idx]
        next_ch = line[idx + 1] if idx + 1 < length else ""
        if state == "single":
            if ch == "'" and next_ch == "'":
                idx += 2
                continue
            if ch == "'":
                state = "after_quote"
            idx += 1
            continue
        if state == "double":
            if ch == "\\":
                idx += 2
                continue
            if ch == '"':
                state = "after_quote"
            idx += 1
            continue
        if ch == "#" and (idx == 0 or line[idx - 1].isspace()):
            return True
        if flow_depth > 0 and ch in ("]", "}"):
            flow_depth -= 1
            state = "after_quote"
        elif flow_depth > 0 and ch == ",":
            state = "start"
        elif state == "property":
            if ch.isspace():
                state = "start"
        elif state == "start":
            if ch == "'":
                state = "single"
            elif ch == '"':
                state = "double"
            elif ch in ("[", "{"):
                flow_depth += 1
            elif ch in ("]", "}"):
                state = "after_quote"
            elif ch in ("!", "&"):
                state = "property"
            elif is_mapping_colon(line, idx, flow_depth, seen_block_colon):
                seen_block_colon = seen_block_colon or flow_depth == 0
            elif not ch.isspace() and not (ch in ("-", "?") and (not next_ch or next_ch.isspace())):
                state = "plain"
        elif state == "after_quote":
            if ch == ":" and (flow_depth > 0 or not seen_block_colon):
                seen_block_colon = seen_block_colon or flow_depth == 0
                state = "start"
            elif not ch.isspace():
                state = "plain"
        elif is_mapping_colon(line, idx, flow_depth, seen_block_colon):
            seen_block_colon = seen_block_colon or flow_depth == 0
            state = "start"
        idx += 1

    return False


def check_yaml_comments(file_path: Path, rel_path: str, errors: list[str]) -> None:
    try:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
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
            lower_name = entry.name.lower()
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
            if entry.name == ".git":
                continue
            if entry.is_dir(follow_symlinks=False):
                walk_dir(entry_path)
            elif entry.is_file(follow_symlinks=False):
                if lower_name.endswith(".py"):
                    check_python_comments(entry_path, rel_path, errors)
                elif lower_name.endswith((".yaml", ".yml")):
                    check_yaml_comments(entry_path, rel_path, errors)

    walk_dir(root)


def unquote_frontmatter_scalar(raw_value: str) -> str | None:
    text = raw_value.strip()
    if not text:
        return ""
    quote = text[0]
    if quote == "'":
        chars: list[str] = []
        idx = 1
        while idx < len(text):
            if text[idx] == "'":
                if idx + 1 < len(text) and text[idx + 1] == "'":
                    chars.append("'")
                    idx += 2
                    continue
                if idx != len(text) - 1:
                    return None
                return "".join(chars).strip()
            chars.append(text[idx])
            idx += 1
        return None
    if quote == '"':
        chars = []
        idx = 1
        while idx < len(text):
            if text[idx] == "\\":
                if idx + 1 >= len(text):
                    return None
                chars.append(text[idx + 1])
                idx += 2
                continue
            if text[idx] == '"':
                if idx != len(text) - 1:
                    return None
                return "".join(chars).strip()
            chars.append(text[idx])
            idx += 1
        return None
    return text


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
        if not clean_key:
            errors.append(f"{rel_path}:{line_offset}: empty frontmatter key")
            continue
        clean_value = unquote_frontmatter_scalar(raw_value)
        if clean_value is None:
            errors.append(f"{rel_path}:{line_offset}: invalid quoted frontmatter value")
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
    except (OSError, UnicodeDecodeError) as exc:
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
        if not ISO_DATE_RE.fullmatch(last_verified_raw):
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


def collect_markdown_pages(directory: Path, errors: list[str]) -> list[Path]:
    pages: list[Path] = []

    def walk_md(current: Path) -> None:
        try:
            entries = sorted(os.scandir(current), key=lambda item: item.name)
        except OSError as exc:
            scan_error = f"{current}: unable to scan directory: {exc}"
            if scan_error not in errors:
                errors.append(scan_error)
            return

        for entry in entries:
            if entry.is_symlink():
                continue
            entry_path = Path(entry.path)
            if entry.is_dir(follow_symlinks=False):
                walk_md(entry_path)
            elif entry.is_file(follow_symlinks=False) and entry.name.lower().endswith(".md"):
                pages.append(entry_path)

    walk_md(directory)
    return pages


def validate_handbook(root: Path, today: datetime.date | None = None) -> ValidationResult:
    result = ValidationResult()
    reference_date = today if today is not None else datetime.date.today()

    if root.is_symlink():
        result.errors.append(f"{root}: symlinks are forbidden")
        return result

    if not root.exists() or not root.is_dir():
        result.errors.append(f"{root}: repository root does not exist")
        return result

    scan_repository_tree(root, result.errors)

    config_path = root / "handbook.json"
    if config_path.is_symlink():
        return result
    if not config_path.exists() or not config_path.is_file():
        result.errors.append("handbook.json: required configuration file is missing")
        return result

    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        result.errors.append(f"handbook.json: invalid JSON: {exc}")
        return result

    if not isinstance(config, dict):
        result.errors.append("handbook.json: top-level JSON value must be an object")
        return result

    schema_version = config.get("schema_version")
    if not is_strict_int(schema_version) or schema_version != 1:
        result.errors.append("handbook.json: 'schema_version' must be integer 1")

    upstream = config.get("upstream")
    if not is_valid_upstream(upstream):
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

    if core_dir is not None and org_dir is not None:
        resolved_core = core_dir.resolve()
        resolved_org = org_dir.resolve()
        if (
            resolved_core == resolved_org
            or resolved_core.is_relative_to(resolved_org)
            or resolved_org.is_relative_to(resolved_core)
        ):
            result.errors.append("handbook.json: 'core_dir' and 'org_dir' must be distinct directories")

    for section_name, section_dir in (("core_dir", core_dir), ("org_dir", org_dir)):
        if section_dir is None:
            continue
        pages = collect_markdown_pages(section_dir, result.errors)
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
