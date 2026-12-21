---
name: rattlegraph
description: Use the rattlegraph MCP tools (rattlegraph_search, rattlegraph_explore, rattlegraph_status) for Rattle/.rt and AnTT/.antt symbol lookups in this repo, instead of grep, whenever the project's own MCP server is connected.
license: MIT
---

# Using rattlegraph in this repo

This repo registers `rattlegraph` as a project MCP server (`.mcp.json`) - a
local, dependency-free code-knowledge-graph for Rattle/AnTT, built
specifically for this kind of codebase (see
`/home/spectra/repos/rattlegraph`, a sibling repo). `.mcp.json`'s path is
machine-specific (this laptop); if it's missing or the tools aren't
connected, fall back to `grep`/`Read` as usual rather than stalling on it.

## When to reach for it instead of grep

- **Finding a symbol's definition(s)** across `common/` and `messages/`
  crates: `rattlegraph_explore` with the exact name (e.g. `is_valid`,
  `valid_payment_instruction`) returns every definition, its file:line,
  its raw signature, and - scope-aware, not a blind name match - its real
  callers and callees. This matters here specifically because many crates
  share identical function names (`is_valid`, `check`, `valid`); a plain
  `grep -rn "fn is_valid"` can't tell you which crate's `is_valid` a given
  call site actually resolves to, and `rattlegraph_explore` already has.
- **Locating anything by a substring** in a name or signature:
  `rattlegraph_search`.
- **A quick sanity check that the index is live and non-trivial**:
  `rattlegraph_status` (symbol/distinct-name/call-edge counts).

## When *not* to reach for it

- Reading a function's actual *body* (the proof/implementation logic) -
  `rattlegraph` only surfaces signatures and the call graph, not bodies.
  Read the file directly for that.
- Anything in `reference/` (the eRepository dictionary, Ecore metamodel,
  "For Dummies" text) - that's prose/XML, not Rattle/AnTT source; grep it
  as the project's own README already says to.
- AGENTS.md itself, or any other prose file - not indexed.

## Known imprecision

Call-edge resolution is a best-effort qualifier/scope heuristic, not real
import resolution. Treat `explore`'s "called by"/"calls" lists as a strong
hint to go verify at the actual call site, not as ground truth on their
own - especially across files that shadow a name in an unusual way.
