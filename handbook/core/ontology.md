---
name: ontology
description: Canonical domain vocabulary, single-noun naming rules, and elimination of vague grab-bag identifiers
owner: core
last_verified: 2027-01-01
---

# Domain Ontology and Naming

Because code comments are forbidden, every package, module, type, function, variable, database column, and wire field must carry exact domain meaning on its own. Shared ontology ensures that a reader who learns one noun in the domain model recognizes that exact noun everywhere in the system.

## One Concept, One Canonical Noun

Pick a single noun for each domain entity and use it identically across every boundary:

- **Good:** `Workspace`, `workspace_id`, `WorkspaceStore`, `/v1/workspaces`
- **Bad:** Mixing `Workspace`, `Project`, `Environment`, and `Tenant` for the same concept across layers

Before introducing a new type or module name, check existing domain packages and `handbook/org/` pages. Reuse the established term if the concept already exists; coin a distinct, concrete term only when the domain lifecycle and invariants genuinely differ.

## Banned Grab-Bag Identifiers

Reject names that hide responsibility behind filler nouns. The following package, file, and type names indicate missing domain boundaries and must not be introduced:

- `util`, `utils`, `utility`, `helpers`, `helper`
- `common`, `shared`, `misc`, `general`, `base`
- `manager`, `processor`, `handler_utils`, `data`, `info`, `object`

When tempted to create `string_utils` or `common`, look at the actual domain value being parsed, validated, or transformed — such as `Slug`, `RepoRef`, `Frontmatter`, or `LeaseWindow` — and name the module or type after that value.

## Package and Qualified Naming Without Stutter

Module and package names form part of every qualified reference. Design identifiers as a clean phrase when read alongside their module path:

- Prefer `handbook.Validate(root)` or `validate_handbook(root)` over `validator.ValidateHandbookValidator(root)`
- Prefer `lease.Acquire` over `lease.AcquireLease`
- Keep package names singular, lowercase, concrete nouns (`store`, `sandbox`, `transport`, `vault`) rather than plural grab-bags

## Expressing Invariants Through Types

Replace raw primitives and boolean flag clusters with explicit domain types:

- Parse raw strings (`owner/repo`, ISO dates, identifiers, paths) once at the outer boundary into validated value types or structured records.
- Prefer explicit enums, tagged unions, or named status constants over unnamed booleans in function signatures (`follow_symlinks=False` or dedicated types beat positional `False, True`).
- Name predicates as direct truth claims (`is_strict_int`, `result.ok`) and avoid double negations (`not_disabled`, `skip_no_verify`).

## Error and Diagnostic Vocabulary

Error messages and validation diagnostics are part of the public ontology for operators and automated harnesses:

- Include the relative subject path or identifier (`handbook/core/sizing.md: ...`), the specific field or constraint, and the observed violation.
- Use consistent verbs across diagnostics (`missing`, `invalid`, `exceeding`, `forbidden`, `banned`) so callers and tests can reason about failure categories without fragile guesswork.

## Renaming Without Legacy Cruft

When domain understanding sharpens and an existing name proves misleading:

1. Rename the type, file, route, or field cleanly across all call sites in a single change.
2. Do not leave deprecated aliases, wrapper pass-throughs, `v2` suffixes (`WorkspaceV2`, `NewRepoConfig`), or legacy filenames behind unless an external wire contract requires a staged migration recorded in `handbook/org/decision/`.
3. Update corresponding terms in `handbook/org/` in the same window so code and handbook vocabulary never drift apart.
