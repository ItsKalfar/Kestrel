# Workflow and conventions

> Snapshot of Linear, 2026-11-27. Source: the "Workflow and conventions" document and team settings.
> The rules for working on an issue are in [CLAUDE.md](../CLAUDE.md).

## Focus

Linear team key: `SAG`. Weekly cycles, one primary project per cycle.
Kestrel is High priority, In Progress and primary. Other projects get at most two issues each per cycle, preferably agent-driven.

## Statuses

Intended flow: Backlog, Needs Spec, Ready for Agent, Todo, In Progress, In Review, Done, Canceled.

- **Needs Spec:** the idea exists but acceptance criteria are missing.
- **Ready for Agent:** fully specified and labeled `agent-ok`. Only these get delegated.

**Gap:** the team currently has Backlog, Todo, In Progress, In Review, Done, Canceled and Duplicate.
`Needs Spec` and `Ready for Agent` do not exist yet and must be added by hand in the team workflow settings.
Until then, the CLAUDE.md step "move it to Needs Spec" cannot be done: comment on the issue and say so.

## Labels

- **Type:** Feature, Bug, Improvement, Spike, Chore, Docs.
- **Execution (one per issue):** `agent-ok` or `human-only`.
- **Area:** `kestrel/api`, `kestrel/search`, `kestrel/inference`, `kestrel/benchmark`.

Spikes and decisions are always `human-only`.
Implementation issues become `agent-ok` once the stack is chosen and the issue has acceptance criteria.

## Issue size

One issue is one pull request, about half a day of work or less. Split anything bigger.

## Issue template

```
## Context
Why this matters and what it connects to.

## Acceptance criteria
- [ ] Observable, testable outcomes

## Out of scope
What this issue must not touch.

## Test plan
How we know it works.

+++ Agent notes

File paths, constraints, hints, links.

+++
```
