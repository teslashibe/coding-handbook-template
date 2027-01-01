---
name: decision-template
description: Canonical template for organization architecture and engineering policy decision records
owner: org
last_verified: 2027-01-01
---

# NNNN Short Decision Title

- **Status:** Proposed
- **Date:** 2027-01-01
- **Deciders:** Engineering leads and service owners

## Context

State the concrete technical, operational, or organizational problem forcing a choice right now. Include hard constraints (latency budgets, security boundaries, team size, existing S'more Camp V2 infrastructure, or external contracts) in plain factual prose.

## Decision

State the chosen approach directly in two to five sentences. Name the exact packages, protocols, schemas, or `handbook/org/` rules that change as a result of this decision.

## Alternatives Considered

### Option A

Summarize the strongest alternative, why it looked attractive, and the specific constraint or trade-off that caused the team to reject it.

### Option B

Summarize the status quo or second alternative and explain why keeping or choosing it fails to solve the problem stated in Context.

## Consequences

- **Positive:** What becomes simpler, safer, faster, or mechanically enforceable across repositories.
- **Costs and Risks:** What migration work, operational overhead, or new constraints the team accepts, and how those risks are mitigated.

## Verification

Describe how this decision is enforced mechanically — such as a `.smore-camp/ci.yaml` check, a `smore-camp-lint` analyzer rule, a `scripts/validate_handbook.py` check, or an integration test suite — so compliance does not rely on manual review memory.
