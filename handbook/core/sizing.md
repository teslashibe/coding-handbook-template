---
name: sizing
description: Hard line budgets and scope limits for handbook pages, source files, functions, and pull requests
owner: core
last_verified: 2027-01-01
---

# Sizing Budgets for Code, Changes, and Pages

Unbounded files and sprawling pull requests hide bugs, stall reviews, and overwhelm context windows. Explicit size ceilings force decomposition around sharp responsibilities before complexity compounds.

## Handbook Page Budget (`max_page_lines: 180`)

`handbook.json` sets two mandatory governance thresholds across `handbook/core/` and `handbook/org/`:

- **`max_page_lines: 180` (CI Fail)** — Every markdown page (including YAML frontmatter) must be `180` lines or fewer. `scripts/validate_handbook.py` fails with a non-zero exit code if any page reaches `181` lines or if `handbook.json` configures `max_page_lines` above `180`.
- **`stale_days: 90` (CI Warn)** — Every page's `last_verified` frontmatter date must be reviewed within `90` days. Pages older than `90` days trigger a `WARNING:` on `stderr` so owners re-verify accuracy against current code and delete obsolete guidance.

When a handbook page approaches 180 lines, tighten prose first. Remove repetition, collapse wordy intros into direct rules, and split only if two genuinely separate topics share the file.

## Source File and Module Sizing

Keep production and test files small enough to understand completely in a single pass:

- **Target:** 100 to 300 lines per source file for focused modules.
- **Ceiling:** Treat 500 lines as an upper boundary requiring deliberate justification; split files well before they turn into thousand-line monoliths.
- **Cohesive splits only:** Never slice a single class or tightly coupled algorithm across `part1` and `part2` files just to hit a number. Split along real domain nouns or layer seams (for example, separating configuration parsing, tree scanning, and frontmatter validation).

## Function and Type Sizing

Small, linear functions eliminate the urge to write section comments:

- Aim for functions under 40–50 lines with flat control flow and early returns on guard conditions.
- Keep indentation shallow (ideally 2–3 levels maximum). Deeply nested loops and conditionals signal a missing helper function with a clear domain verb.
- Keep parameter lists compact (typically 1–5 parameters). When several parameters travel together repeatedly, group them into a named value struct or dataclass (`ValidationResult`).

## Pull Request and Commit Scope

Small changes ship faster, fail less often, and revert cleanly:

- **One concern per pull request.** Do not bundle mechanical renames, dependency upgrades, and behavioral feature work in the same diff.
- **Target reviewable diffs.** Aim for changes under ~300–400 net lines whenever practical. Break larger initiatives into vertical slices that each leave main green and deployable.
- **Tests travel with implementation.** Every behavioral change includes its unit or integration tests in the same commit rather than deferring verification to a follow-up PR.

## Pruning Over Growing

Adding lines is always easier than curating them. Whenever you touch a module or handbook page:

- Delete dead branches, unused parameters, and redundant prose immediately.
- Prefer standard-library primitives over heavyweight helper wrappers when 5 clear lines do the job.
- Treat line budgets as design feedback: difficulty staying small almost always points to muddled responsibilities.
