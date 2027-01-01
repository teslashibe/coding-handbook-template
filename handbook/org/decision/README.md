---
name: decision-index
description: Index and workflow for recording durable organization architecture and policy decisions
owner: org
last_verified: 2027-01-01
---

# Organization Decision Records

`handbook/org/decision/` stores concise, durable records of significant architectural and engineering policy choices made by your organization. Because inline code comments are forbidden, decision records preserve the historical *why* behind non-obvious trade-offs without cluttering source files.

## When to Write a Decision Record

Create a decision record when a choice affects multiple repositories, changes organization defaults, or involves meaningful trade-offs future engineers might question:

- Adopting, replacing, or retiring a language, database, queue, RPC protocol, or build tool
- Defining cross-service authentication, tenancy, schema migration, or deployment boundaries
- Tightening or amending an organization-wide convention in `handbook/org/repo.md`, `review.md`, or `pattern.md`
- Recording a deliberate staged migration when an external contract prevents an atomic rename

Routine bug fixes, single-module refactors, and straightforward feature additions do not need a decision record.

## File Naming and Frontmatter Rules

Every markdown file inside `handbook/org/decision/` is validated by `scripts/validate_handbook.py` under the exact same rules as the rest of the handbook:

1. Copy `handbook/org/decision/_template.md` to `handbook/org/decision/NNNN-short-noun-phrase.md` using a zero-padded four-digit sequence number (for example, `0001-postgres-primary-store.md`).
2. Populate all four required YAML frontmatter fields at the top of the file:
   - `name`: matching identifier such as `0001-postgres-primary-store`
   - `description`: one-sentence summary of the decision
   - `owner`: `org`
   - `last_verified`: ISO date (`YYYY-MM-DD`) when the record was written or re-verified
3. Keep the entire file at or below `180` lines (`max_page_lines: 180`), with zero comments in frontmatter or code blocks.

## Decision Lifecycle

Track lifecycle state explicitly in the document body (`Proposed`, `Accepted`, or `Superseded by NNNN-...`):

- **Proposed** — Under review in a pull request alongside affected `handbook/org/` updates.
- **Accepted** — Merged to `main` and active across governed repositories.
- **Superseded** — Replaced by a newer decision record. Update the older record's status line to point to the replacement and refresh `last_verified` so readers never follow obsolete guidance.

## Active Decisions

No organization-specific decisions have been recorded in this upstream template yet. Fork this repository and add `0001-...` as your team locks in stack choices.
