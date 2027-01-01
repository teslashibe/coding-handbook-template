---
name: pattern
description: Approved organization implementation patterns and retired anti-patterns across services and tools
owner: org
last_verified: 2027-01-01
---

# Organization Implementation Patterns

Consistent implementation idioms make every repository in the organization feel familiar on first read. Adopt the patterns below by default and record stack-specific additions here as your organization evolves.

## Explicit Dependency Construction at Startup

Construct stores, clients, clocks, and configuration once in the process entrypoint (`main`) and pass them explicitly into constructors or functions:

- **Preferred:** `validate_handbook(root, today=reference_date)` or `NewService(store, clock)`
- **Rejected:** Package-level `globalStore`, `init()` side effects, service locators, or reading environment variables mid-request

Explicit wiring keeps unit tests fast, parallel-safe, and free of monkey-patching.

## Parse, Don't Re-Validate

Validate raw external inputs once at the system edge and represent validated state with structured types:

- Parse configuration files (`handbook.json`, startup YAML/JSON) immediately on load, verify schema versions and field bounds (`is_strict_int`, relative path checks), and hand typed values to downstream logic.
- Collect all actionable configuration or schema errors in a structured result (`ValidationResult`) when validating static artifacts so callers fix every issue in a single run instead of playing whack-a-mole one error at a time.

## Table-Driven and Subtest Verification

When exercising multiple input variations against the same rule (such as banned filenames across nested paths or invalid schema fields):

- Drive cases from a concise data table and wrap each case in `self.subTest(...)` (Python) or `t.Run(...)` (Go).
- Give each case a self-describing label so test failures pinpoint the exact failing input without comments.

## Safe Filesystem and Path Handling

- Resolve and verify relative paths before opening files; reject absolute paths and `..` traversal components when configuration references in-repo directories.
- Never follow untrusted symlinks (`follow_symlinks=False` / `is_symlink()` checks). In handbook repositories, reject symlinks outright.
- Use UTF-8 encoding explicitly (`encoding="utf-8"`) on every text read and write so behavior never depends on host locale settings.

## Idempotent Operations

Design CLI tools, migrations, background reconcilers, and API mutations so repeating an operation with the same input converges cleanly:

- Validators and linters must never mutate tracked repository files during normal check runs.
- State mutations should guard against duplicate delivery using explicit natural keys, idempotency tokens, or compare-and-swap version checks.

## Retired Anti-Patterns

Reject these patterns during implementation and review:

- Catch-all exception swallowing (`except Exception: pass`) that hides broken invariants
- Boolean trap parameters (`run(root, True, False, True)`) instead of keyword-only flags or option types
- Stringly-typed status checks scattered across layers instead of shared constants or enums
- Sleeping in tests or production retry loops without bounded backoff and cancellation
