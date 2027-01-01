---
name: lint
description: Mechanical CI enforcement of banned agent files, zero code comments, page line caps, symlink rejection, and freshness
owner: core
last_verified: 2027-01-01
---

# Mechanical Linting and Policy Enforcement

A rule that relies solely on human memory during code review will eventually be broken. Every non-negotiable invariant in this handbook is enforced mechanically in CI so violations fail fast with exact file and line diagnostics.

## Mandatory Bans (CI Fail)

Two repository-wide bans are enforced across every directory and file depth without exception:

1. **`AGENTS.md` and `CLAUDE.md` Are Banned Everywhere at Any Depth**
   - `scripts/validate_handbook.py` walks the entire repository tree and fails CI if any file, directory, or symlink matches `AGENTS.md` or `CLAUDE.md` case-insensitively (`AGENTS.md`, `agents.md`, `CLAUDE.md`, `handbook/AGENTS.md`, `.claude/CLAUDE.md`, or any deeper path).
   - Governed service repositories enforce the same ban via workspace linters (such as `smore-camp-lint` reporting forbidden agent instruction files).
2. **Zero Code Comments Anywhere**
   - `scripts/validate_handbook.py` tokenizes every Python file (`.py`) using the standard-library `tokenize` module and fails CI on any `tokenize.COMMENT` token, reporting `<path>:<line>: code comments are forbidden`.
   - YAML configuration files (`.yaml`, `.yml`) and Markdown YAML frontmatter blocks are likewise scanned and rejected if they contain `#` comments.
   - No suppression pragmas (`noqa`, `type: ignore`, `nolint`, `eslint-disable`) are allowed; fix the underlying type, structure, or lint violation directly.

## Page Size and Freshness Thresholds

`scripts/validate_handbook.py` reads `handbook.json` and enforces both governance budgets across every `.md` file under `core_dir` and `org_dir`:

- **`max_page_lines: 180` (CI Fail)** — `handbook.json` must set `max_page_lines` to an integer between `1` and `180`. Any handbook page exceeding `max_page_lines` fails validation and exits `1`.
- **`stale_days: 90` (CI Warn)** — `handbook.json` sets `stale_days: 90`. When `(today - last_verified).days > stale_days`, `scripts/validate_handbook.py` prints `WARNING: <path>: page is stale ...` to `stderr` while keeping exit code `0` so teams see aging pages before they drift from reality.

## Structural and Filesystem Integrity Checks (CI Fail)

In addition to bans and line budgets, `scripts/validate_handbook.py` rejects:

- **Symlinks anywhere in the repository** — Symbolic links obscure file ownership, break hermetic workspace mounts, and can smuggle out-of-tree content past path checks. Every symlink anywhere under the repository root fails CI.
- **Invalid `handbook.json` configuration** — Missing `handbook.json`, invalid JSON syntax, `schema_version != 1`, malformed `upstream` (`owner/repo`), missing or non-relative `core_dir`/`org_dir`, identical `core_dir` and `org_dir`, or empty handbook sections all fail CI.
- **Malformed or incomplete frontmatter** — Every `.md` file in `handbook/core/` and `handbook/org/` must start with `---` delimiters and provide non-empty `name`, `description`, `owner`, and valid `YYYY-MM-DD` `last_verified` keys without duplicate keys.

## CI Execution Contract

`.smore-camp/ci.yaml` disables heuristic check guessing (`auto: false`) and runs explicit, zero-dependency standard-library checks:

```yaml
auto: false
checks:
  - name: validate-handbook
    run: python3 scripts/validate_handbook.py
  - name: unit-tests
    run: python3 -m unittest discover -s tests
```

Both checks must exit `0` locally and in CI before any change merges.
