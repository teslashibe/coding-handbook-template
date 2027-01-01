---
name: review
description: Organization pull request readiness gates, review focus areas, and merge and rollback expectations
owner: org
last_verified: 2027-01-01
---

# Pull Request and Review Standards

Code review protects domain clarity, architectural boundaries, and production safety. Mechanical rules belong in linters and `.smore-camp/ci.yaml`; human and harness reviewers focus on design soundness and failure behavior.

## Pre-Review Readiness Gates

An author or automated harness must verify all of the following before requesting review:

1. Every check in `.smore-camp/ci.yaml` exits `0` locally without warnings or skipped suites.
2. Zero code comments and zero `AGENTS.md` or `CLAUDE.md` files appear anywhere in the diff or working tree.
3. New and modified behavior is covered by deterministic unit or integration tests, including boundary and error cases.
4. Diff size respects `handbook/core/sizing.md` — single concern, clean commit history, and zero unrelated formatting churn.
5. Any change to organization-wide conventions or architectural trade-offs updates `handbook/org/` or adds a decision record in `handbook/org/decision/`.

## What Reviewers Evaluate

Reviewers inspect changes in this priority order:

1. **Domain Ontology (`ontology.md`)** — Do type, package, table, and field names match canonical domain nouns without introducing `util`/`helper`/`manager` grab-bags or duplicate synonyms?
2. **Layer Integrity (`layer.md`)** — Do dependencies point strictly inward toward domain logic? Are untrusted inputs validated at the outer boundary before reaching core functions?
3. **Correctness and Failure Modes** — What happens on partial failure, invalid input, concurrent access, empty collections, timeouts, or restarts? Are errors surfaced with clear context?
4. **Test Quality (`testing.md`)** — Would the tests fail if the core invariant regressed tomorrow? Are clocks, directories, and external boundaries hermetic?
5. **Operational Impact** — Are schema changes, wire contracts, and configuration changes safe across rolling deploys and instant rollbacks?

## Review Anti-Patterns to Avoid

- Do not spend review cycles debating formatting or import order; enforce formatting mechanically in CI.
- Do not ask authors to add inline code comments explaining tricky blocks; ask them to clarify the identifier names, split the function, or add a targeted test.
- Do not approve oversized grab-bag diffs with a promise to clean up tests or layering later.

## Merge and Rollback Discipline

- Merge only when all required `.smore-camp/ci.yaml` checks are green on the exact head commit.
- If a merged commit breaks `main` or degrades staging/production behavior, revert first to restore a healthy trunk, then re-introduce the fix with a regression test in a fresh pull request.
