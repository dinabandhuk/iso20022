# iso20022

ISO 20022 message types, implemented and formally verified in
[Rattle](https://github.com/anthropics/rattle). Experimental — not for
real-world use (see `README.md`).

## Status

`common/bic` — BIC (ISO 9362) structural validation — is the first proved
crate, with a `demo/` showing it against real and invalid examples. `IBAN`
(with its ISO 7064 MOD 97-10 checksum) is the natural next `common/` crate.
`tests/smoke` still just checks that the Bazel/Rattle wiring resolves (`fn
main() {}`) — it's not a template for real work; `common/bic` is.

## Toolchain

Separate Bazel module depending on a sibling Rattle checkout via
`local_path_override` in `MODULE.bazel` (`../rattle/rattle`). Needs `../rattle`
cloned with its compiler already built (`rattle/build/rattle` present —
building from source takes hours). `.bazelversion` must match Rattle's own
(currently 9.3.1). `.bazelrc` shares a disk cache with the Rattle checkout so
`library/core`/`library/std` proofs built there aren't redone here — but a
cold cache still proves them from scratch on first build: slow (tens of
minutes) and memory-heavy, not a bug. `README.md` pins the exact Rattle commit
and compiler binary hash this repo is built against; re-pin if it changes.

## Writing Rattle/AnTT code

Before touching a `.rt` file or anything under `specs/`, `proofs/` or
`lemmas/`, read `../rattle/skills/rattle/SKILL.md`
(`.../skills/antt/SKILL.md` for `.antt`) — one level above the `../rattle/rattle`
Bazel module itself, which has no `skills/` of its own. Rattle looks like Rust; contracts
and proofs are AnTT, a separate proof assistant — don't improvise either from
memory of Rust/Lean/Agda. Iterate with `bazel run //PACKAGE:NAME.dev`
(incremental, no verdict) before a full `bazel build`.

## Layout, as this grows

One crate per ISO 20022 message, under `messages/<area>/<message-id>/` (e.g.
`messages/pain/pain.001/`) — the standard's own business-area/message-id
naming. Shared types (BIC, IBAN, currency, amounts) belong in a `common/`
crate once more than one message needs them, not copied per-message.

## Reference data

`reference/` (gitignored; see `reference/README.md`) holds the eRepository
business dictionary, Ecore metamodel and the "ISO20022 For Dummies" text,
extracted from the gitignored PDFs/zips in the repo root. Grep it for a field
name or definition rather than guessing; regenerate it from `reference/README.md`
if missing.
