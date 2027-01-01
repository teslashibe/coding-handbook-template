---
name: repo
description: Organization repository layout, toolchain conventions, dependency policy, and S'more Camp V2 CI wiring
owner: org
last_verified: 2027-01-01
---

# Organization Repository Standards

This page defines default repository conventions for your organization. After forking `teslashibe/coding-handbook-template`, customize this file to match your languages, deployment targets, and service layout while keeping all `handbook/core/` invariants intact.

## Standard Service Layout

Keep repository top-level directories predictable across services so engineers and automated harnesses orient immediately:

- `.smore-camp/ci.yaml` — Explicit CI check definitions run on every push and pull request
- `README.md` — Concise service purpose, local verification commands, and operational entrypoints
- `cmd/` or `scripts/` — Thin CLI and server entrypoints that wire dependencies without embedding domain policy
- `internal/` or `src/` — Layered application packages (`domain`, `store`, `service`, `transport`)
- `tests/` (or co-located `*_test` files where language toolchains require them) — Hermetic automated test suites

Never add `AGENTS.md`, `CLAUDE.md`, or symlinked handbook copies to any repository. Mount your organization's handbook fork in S'more Camp V2 workspaces instead.

## Branching and Commit Hygiene

- `main` is the single trunk and must remain releasable at every commit.
- Develop changes on short-lived topic branches and merge through pull requests gated by `.smore-camp/ci.yaml`.
- Write direct, imperative commit subjects describing the behavioral change rather than listing edited filenames.
- Keep commits atomic: separate mechanical moves or dependency updates from behavioral changes.

## Dependency Discipline

Every external dependency expands build times, supply-chain surface, and upgrade toil:

- Default to the language standard library whenever a small, clear implementation covers the need (for example, `scripts/validate_handbook.py` uses pure Python 3 standard library).
- Commit exact lockfiles (`go.sum`, `Cargo.lock`, `uv.lock`, `package-lock.json`, or `pnpm-lock.yaml`) whenever external packages are used.
- Reject unmaintained, reflection-heavy, or overlapping libraries when the organization already standardizes on one package for a task.

## Explicit CI Configuration (`.smore-camp/ci.yaml`)

Configure `.smore-camp/ci.yaml` in every repository with `auto: false` and explicit `checks:` entries so local runs and CI execute the exact same commands:

```yaml
auto: false
checks:
  - name: validate-handbook
    run: python3 scripts/validate_handbook.py
  - name: unit-tests
    run: python3 -m unittest discover -s tests
```

For Go, Rust, Python, or TypeScript service repositories, list the organization's exact linter (such as `smore-camp-lint` via `go vet -vettool=...`), type checker, and test runner commands under `checks:`.

## Customization Checklist After Forking

When adapting this page for your organization:

1. List your primary production languages, minimum toolchain versions, and approved build tools.
2. Specify required linters and static analyzers for each stack in `.smore-camp/ci.yaml`.
3. Document container, migration, or deployment directory conventions if your repos ship Kubernetes or GitOps manifests.
4. Update `last_verified` in the frontmatter and run `python3 scripts/validate_handbook.py`.
