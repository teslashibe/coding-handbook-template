# Coding Handbook Template

This repository is the canonical, forkable engineering handbook template for organizations running on S'more Camp V2. Fork it once per organization, tailor the organization directory to your stack and review workflow, and mount the fork into your Camp V2 workspaces as a single source of engineering truth.

## Why Fork Instead of Scattering Instruction Files

Most teams let repository standards fragment across per-repo prompt files, stale wiki pages, and inline code comments. Within weeks, every service teaches slightly different rules and nobody knows which file wins.

This handbook replaces scattered instruction files with one versioned repository validated in CI. Across this repository and every governed codebase, `AGENTS.md` and `CLAUDE.md` files are banned everywhere at any depth, and source files carry zero code comments. Durable rules live here; code speaks through domain types, clear structure, and deterministic tests.

## Core vs Organization Split

`handbook.json` divides the handbook into two distinct trees so upstream principles and local team choices never collide:

- `handbook/core/` holds universal engineering invariants maintained upstream by `teslashibe/coding-handbook-template`:
  - `separation.md` — boundary between executable source, canonical policy, and decision history, plus the ban on `AGENTS.md`, `CLAUDE.md`, and code comments
  - `ontology.md` — single-noun domain naming and elimination of vague grab-bag terms
  - `layer.md` — unidirectional dependency flow from pure domain logic outward to adapters and entrypoints
  - `sizing.md` — bounded file, function, pull request, and handbook page sizes (`max_page_lines: 180`)
  - `testing.md` — deterministic, hermetic behavior tests with explicit clocks and failure coverage
  - `lint.md` — mechanical CI enforcement of bans, frontmatter, page budgets, symlink prohibition, and freshness (`stale_days: 90`)
- `handbook/org/` belongs to your organization after forking:
  - `repo.md` — service repository layout, runtime toolchain, dependencies, and `.smore-camp/ci.yaml` conventions
  - `review.md` — pull request readiness, review priorities, merge gates, and rollback expectations
  - `pattern.md` — approved implementation idioms and retired anti-patterns across your stack
  - `decision/README.md` and `decision/_template.md` — lightweight decision records capturing durable architectural trade-offs

Keep `handbook/core/` aligned with upstream and put every team-specific rule inside `handbook/org/`.

## Forking for Your Organization

1. Fork `teslashibe/coding-handbook-template` on GitHub into your organization (for example, `acme/coding-handbook`).
2. Keep `"upstream": "teslashibe/coding-handbook-template"` intact inside `handbook.json` so automated tooling and maintainers know where core updates originate.
3. Edit `handbook/org/repo.md`, `handbook/org/review.md`, and `handbook/org/pattern.md` to reflect your languages, deployment targets, and review norms, updating `last_verified` to the date you verified each page.
4. Record major architectural choices as numbered files in `handbook/org/decision/` copied from `handbook/org/decision/_template.md`.
5. Run the validator and test suite before pushing.

## Syncing Upstream Core Updates

Because your organization edits only `handbook/org/`, pulling upstream improvements to `handbook/core/`, `scripts/validate_handbook.py`, and `tests/` stays clean and conflict-free:

```bash
git remote add upstream https://github.com/teslashibe/coding-handbook-template.git
git fetch upstream
git merge upstream/main
python3 scripts/validate_handbook.py
python3 -m unittest discover -s tests
```

If an upstream update tightens a rule in `handbook/core/` or `scripts/validate_handbook.py`, reconcile any affected pages in `handbook/org/` in the same merge commit so CI stays green.

## Mounting in S'more Camp V2 Workspaces

S'more Camp V2 attaches your forked handbook repository directly into agent and engineer workspaces alongside the target application repositories:

1. Connect your organization's `coding-handbook` fork to your S'more Camp V2 workspace repositories.
2. Camp V2 mounts the handbook checkout as a sibling repository in the workspace so harnesses and engineers read `handbook.json`, `handbook/core/`, and `handbook/org/` directly from disk.
3. Application repositories stay completely free of `AGENTS.md`, `CLAUDE.md`, and inline policy comments because every workspace session reads the same mounted handbook.
4. When your team updates `handbook/org/` or merges upstream `handbook/core/` refinements, every workspace picks up the new policy automatically on the next sync without touching dozens of service repos.

## Local Validation and CI

Every handbook page in `handbook/core/` and `handbook/org/` must begin with YAML frontmatter declaring `name`, `description`, `owner`, and `last_verified` (`YYYY-MM-DD`).

`scripts/validate_handbook.py` runs on standard-library Python 3 and enforces:

- Valid `handbook.json` schema (`schema_version: 1`, `max_page_lines: 180`, `stale_days: 90`)
- Hard failure when any page exceeds 180 lines
- Warning (non-fatal) when any page's `last_verified` date is older than 90 days
- Hard failure if any symlink exists anywhere in the repository
- Hard failure if any `AGENTS.md` or `CLAUDE.md` file exists anywhere at any depth
- Hard failure if any code comment appears in Python or YAML files or frontmatter

Run both checks locally:

```bash
python3 scripts/validate_handbook.py
python3 -m unittest discover -s tests
```

`.smore-camp/ci.yaml` sets `auto: false` and runs these two commands on every push and pull request.
