---
name: testing
description: Deterministic, hermetic automated testing standards covering behavior, boundaries, and failure modes
owner: core
last_verified: 2027-01-01
---

# Deterministic Testing Discipline

Tests are the executable specification of the codebase. Because code comments are forbidden, well-named tests and crisp assertions serve as the authoritative record of edge cases, boundary contracts, and regressions.

## Test Behavior and Invariants, Not Implementation Wiring

Write tests against observable inputs, outputs, state transitions, and diagnostics:

- Exercise the real unit or subsystem boundary (such as `validate_handbook(root, today=...)` and `main([str(root)])`) rather than mocking internal helper calls.
- Assert both the positive contract (valid inputs succeed with zero warnings and zero errors) and each distinct failure mode (oversized pages, missing frontmatter keys, stale dates, symlinks, banned `AGENTS.md`/`CLAUDE.md` files, and forbidden code comments).
- Verify exact boundary values: when a limit is `180` lines or `90` days, test `180` (passes) alongside `181` (fails), and fresh vs `> 90` days (warns without failing).

## Hermetic and Deterministic Execution

Every test suite must pass identically on any machine, at any hour, in any execution order, with zero network access:

- **Inject clocks explicitly.** Never rely on ambient wall-clock dates when testing expiration, staleness, or TTL windows; pass explicit `datetime.date` or timestamp values so tests never start failing 90 days later.
- **Isolate filesystem state.** Build fixture trees inside `tempfile.TemporaryDirectory()` rather than mutating shared directories or leaving artifacts behind in the repository checkout.
- **Zero sleeps or timing guesses.** Never coordinate concurrency with `sleep`; use deterministic synchronization primitives, fake clocks, or bounded local pipes.
- **Zero live external dependencies.** Unit tests must never call external HTTP APIs, cloud control planes, or shared databases.

## Zero Comments Inside Tests

Test files obey the exact same zero-comment rule as production code:

- Encode scenario intent in the test method name (`test_stale_page_emits_warning_without_failing`, `test_agents_md_and_claude_md_banned_at_any_depth`) and `subTest` labels.
- Extract small fixture builders (`create_minimal_repo`, `write_page`) with keyword defaults so each test highlights only the single condition under test.
- Include diagnostic context in assertion messages (`msg=f"Unexpected errors: {result.errors}"`) so CI failures immediately explain what broke without requiring a debugger.

## Canonical Self-Verification

Repositories that define schemas, policies, or templates must test their own checked-in files as part of the standard test run:

- Validate the live repository root (`REPO_ROOT`) alongside synthetic temporary fixtures so broken frontmatter, accidental oversized edits, or stray banned files can never slip past `unittest` or `pytest`.
- Ensure tests run cleanly under standard runner entrypoints (`python3 -m unittest discover -s tests` as well as `pytest` when invoked).

## Regression Rule

Never close a bug or tighten a validation rule without a test that fails before the code change and passes after it. Keep the full unit suite fast (milliseconds to a few seconds) so engineers and harnesses run it continuously on every edit.
