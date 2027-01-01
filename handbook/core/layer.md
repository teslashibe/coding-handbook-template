---
name: layer
description: Unidirectional architectural layering from pure domain models outward to adapters, orchestration, and transport
owner: core
last_verified: 2027-01-01
---

# Unidirectional Architectural Layering

Every codebase must form a strict directed acyclic graph of layers. Dependencies point inward toward domain concepts and never backward toward outer transport, persistence, or CLI wiring.

## Standard Layer Stack

Organize non-trivial services and tools into four clear rings, ordered from innermost to outermost:

1. **Domain (Innermost)** — Pure types, value validation, state transitions, and policy rules. Zero network calls, zero database drivers, zero HTTP or RPC frameworks, and zero environment variable reads.
2. **Adapters and Stores** — Concrete implementations for persistence, filesystems, git checkouts, clocks, external APIs, and cryptographic primitives. Adapters translate between external formats and domain types.
3. **Application / Orchestration** — Coordinates multi-step workflows across domain logic and stores, manages transactions, leases, retries, and concurrency boundaries.
4. **Transport and Entrypoints (Outermost)** — HTTP handlers, RPC servers, webhook receivers, and CLI `main` entrypoints. Parses raw wire or command-line input, invokes orchestration or domain functions, and formats exit codes or responses.

Small command-line validators (such as `scripts/validate_handbook.py`) may live in a single module when small enough, provided internal functions still follow the same flow: pure parsing and validation returning structured results (`ValidationResult`), separated from CLI argument parsing and `stderr` printing in `main()`.

## Hard Dependency Rules

Enforce these import invariants without exception:

- **Inner layers never import outer layers.** Domain code must never import HTTP packages, SQL drivers, CLI flag parsers, or service orchestrators.
- **Sibling adapters stay independent.** An HTTP client adapter does not import a SQLite store directly; orchestration composes them through narrow domain types or interfaces.
- **Entrypoints wire, never decide.** `cmd/` or `main()` constructs concrete dependencies, parses startup configuration, and starts the process. Business branching, policy checks, and data transformations do not belong in `main()`.
- **No circular dependencies.** If two packages appear to need each other, extract the shared domain noun into a lower layer rather than introducing callbacks or untyped maps to dodge the cycle.

## Boundary Translation Discipline

Treat every outer edge as a translation firewall:

- Validate untrusted JSON, YAML, environment variables, file paths, and HTTP payloads immediately at the boundary. Reject path traversal (`..`), unexpected symlinks, malformed dates, and wrong scalar types (such as booleans masquerading as integers in Python) before passing values inward.
- Never pass raw transport containers (`http.Request`, raw `dict[str, Any]` payloads, database cursor rows) into core domain functions.
- Translate adapter errors into clear domain or diagnostic values carrying actionable context rather than leaking opaque driver stack traces to end users.

## Controlling Ambient State

Hidden globals collapse layer boundaries even when imports look clean:

- Do not read wall-clock time (`datetime.date.today()`, `time.Now()`), random sources, or process environment variables deep inside domain validation without allowing callers to inject explicit values (`today: datetime.date | None = None`).
- Do not mutate module-level singletons or global registries at import time.
- Pass filesystem roots (`root: Path`) explicitly so every check runs identically against real repositories and isolated temporary directories in parallel tests.
