---
name: separation
description: Separation of executable code, canonical handbook policy, and decision history with bans on agent instruction files and code comments
owner: core
last_verified: 2027-01-01
---

# Separation of Concerns Across Code and Policy

Software systems rot fastest when executable code, engineering policy, prompt instructions, and historical commentary are mixed into the same files. Every artifact in an organization belongs in exactly one home with one verification mechanism.

## Three Distinct Planes

Keep these three concerns physically separate:

1. **Executable Source Code (Service Repositories)** — Expresses runtime behavior, domain invariants, types, and automated tests. Verified by compilers, type checkers, linters, and test suites.
2. **Canonical Engineering Policy (`handbook/core/` and `handbook/org/`)** — Expresses how software is structured, named, layered, sized, tested, and reviewed across the organization. Verified mechanically by `scripts/validate_handbook.py` and workspace linters.
3. **Durable Decision History (`handbook/org/decision/`)** — Captures architectural trade-offs, rejected alternatives, and migration context at a point in time. Kept separate from day-to-day code so modules stay lean.

When you mix policy prose into source trees or bury architectural rationale inside functions, neither humans nor automated harnesses can tell live invariants apart from stale folklore.

## Core vs Organization Policy Split

Within this handbook repository, `handbook.json` enforces a strict directory boundary:

- `handbook/core/` (`owner: core`) contains universal engineering rules inherited from `teslashibe/coding-handbook-template`. Forks treat `handbook/core/` as upstream-owned so updates merge cleanly without local drift.
- `handbook/org/` (`owner: org`) contains organization-specific conventions: stack choices (`repo.md`), review workflow (`review.md`), recurring implementation patterns (`pattern.md`), and decision records (`decision/`).

Never edit `handbook/core/` to encode team-local preferences, and never duplicate `handbook/core/` rules inside `handbook/org/`. If an organization adopts a stricter local threshold, document the concrete stack binding in `handbook/org/` while preserving the upstream core rule.

## Mandatory Ban on `AGENTS.md` and `CLAUDE.md` Everywhere

`AGENTS.md` and `CLAUDE.md` files (in any casing) are **banned everywhere at any depth** across this handbook repository and across every governed codebase:

- No root `AGENTS.md` or `CLAUDE.md`
- No nested directory `AGENTS.md` or `CLAUDE.md` (such as `handbook/AGENTS.md`, `services/api/CLAUDE.md`, or `.claude/CLAUDE.md`)
- No symlinks or generated copies standing in for per-directory agent prompt files

Per-repository and per-directory agent instruction files create shadow handbooks that silently diverge across services, contradict canonical rules, and rot without freshness tracking. In S'more Camp V2, workspaces mount the organization's handbook repository directly; every engineer and automated harness reads the exact same `handbook/core/` and `handbook/org/` pages.

`scripts/validate_handbook.py` scans the full repository tree at every directory depth and fails CI immediately if any `AGENTS.md` or `CLAUDE.md` entry exists.

## Mandatory Zero Code Comments Rule

Alongside the ban on `AGENTS.md` and `CLAUDE.md`, **zero code comments** are permitted in source and configuration files:

- Do not write inline explanations, section banners, `TODO` notes, commented-out code, or linter suppression comments.
- If a block of code seems to need a comment to explain *what* it does, rename the types, variables, or helper functions until the code reads plainly on its own.
- If a tricky constraint needs *behavioral* proof, encode it as a deterministic unit test whose name and assertions state the invariant directly.
- If an organization-wide architectural trade-off needs *historical* explanation, record it in `handbook/org/decision/` rather than leaving prose inside source files.

Code comments are never compiled or executed; they go stale the first time a signature or invariant changes beneath them. Eliminating comments forces every module to carry its meaning in checked identifiers, explicit types, and runnable tests, while `scripts/validate_handbook.py` enforces zero comments mechanically in CI.

## Forbidden Cross-Pollination Checklist

Before merging changes to either this handbook or a governed service repository, verify:

- Zero `AGENTS.md` or `CLAUDE.md` files exist at the root or any nested directory depth.
- Zero code comments exist in source files, test files, scripts, YAML configs, or frontmatter blocks.
- Upstream invariants stay in `handbook/core/` and organization-specific rules stay in `handbook/org/`.
- No symlinks bridge across directories or repositories to bypass ownership boundaries.
