---
name: formalization-audit
description: Independently re-derive a crate's AnTT spec from the cited standard text, without looking at the existing spec, then diff. Catches a spec that quietly drifted from what it claims to formalize - the kind of mistake the agent that wrote it is least likely to catch by re-reading its own work. Use when picking up this project after time away, before a release, or whenever you want a second, decorrelated opinion that the project hasn't drifted. Not for routine use - it costs a full fresh review per crate.
license: Apache-2.0
---

# Formalization audit: checking the spec against the standard, not just the proof

A Rattle/AnTT proof only checks that code matches its contract. It says
nothing about whether the contract matches the real-world standard it
claims to formalize (the "formalization gap"). This skill is the closest
thing this project has to a check for that gap - not a tool, a procedure.

**Run this with a fresh, full-strength agent, never a cheaper model.** The
entire point is decorrelating from whatever mistake the original author
(often an earlier turn of this same session) might have made. A weaker
model reviewing doesn't decorrelate the risk, it just adds noise - see
`AGENTS.md`'s "Delegating to subagents" section for why cost-cutting is the
wrong tradeoff specifically here.

## Procedure

For each crate to audit (default: every crate under `common/` and
`messages/` that has a `specs/Lib.antt`):

1. **Find the source text the crate claims to formalize.** The doc comment
   at the top of `src/lib.rt` names the eRepository identifier (e.g.
   `BICFIDec2014Identifier`) and/or standard (ISO 7064, ISO 9362). Re-grep
   `reference/eRepository/eRepository.formatted.xml` (or the relevant
   `reference/` file) for that identifier's `pattern`/`definition` text
   yourself - do not trust the doc comment's transcription of it.

2. **Spawn a fresh subagent with zero sight of this crate's existing
   files.** Give it ONLY: the raw pattern/definition text you just
   re-extracted, the standard's name, and the AnTT syntax primer from
   `../rattle/skills/rattle/SKILL.md`'s "A whole crate" and "How clauses
   see values" sections (paste those sections into the prompt - don't just
   link them, it has no filesystem context to follow a link with). Ask it
   to write its own `specs/Lib.antt`-style definition from that text
   alone, with a short explanation of each clause's reasoning. Explicitly
   tell it not to look at `common/<crate>/` or any existing file in this
   repo - if it reports having read one anyway, discard the run and redo
   it.

3. **Diff the fresh draft against the real `specs/Lib.antt`.** Look for:
   - A boundary that's off by one (`<` vs `≤`, a byte range's endpoints).
   - A constant that disagrees (a modulus, an ASCII base like `'A'`, a
     length bound).
   - A case the real spec handles that the fresh draft didn't think of, or
     vice versa (e.g. lowercase allowed in one but not the other).
   - Two definitions that happen to be identical in a suspicious way (if
     the fresh agent reproduced the exact same unusual phrasing, check it
     didn't in fact see the file).

4. **Run a short mutation sweep** on the crate under audit, focused on
   whatever boundary the diff step flagged as suspicious (see `AGENTS.md`'s
   "Trusting a proof, not just getting one"): flip a comparison, change a
   constant, swap two similar branches, confirm `bazel build //PACKAGE:NAME`
   and `//PACKAGE:NAME.tests` both fail each time, then revert every
   change. A mutation that still passes means the contract (or a proved
   test) has a gap.

5. **Report a verdict per crate**, not a vague reassurance: PASS, or FAIL
   with the specific disagreement (file, line, what the standard says vs.
   what the spec says), or INCONCLUSIVE with what couldn't be checked and
   why (e.g. the standard text itself is ambiguous).

## When to call this

Not on every crate, and not automatically - it costs a full independent
formalization pass per crate. Good times: before trusting a crate you
didn't personally write this session, before a release, after a long gap
away from the project, or any time a proof's result feels too convenient.
