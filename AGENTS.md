# Working with this repository

ISO 20022 message types and validation, implemented and formally verified in
[Rattle](https://github.com/anthropics/rattle) — Anthropic's research-preview,
dependently-typed, Rust-like language. This is an experimental repository, not
suitable for any real-world use case (see `README.md`).

## Toolchain

This repo is a separate Bazel module that depends on a sibling checkout of
Rattle via `local_path_override` in `MODULE.bazel` (path `../rattle/rattle`).
It expects `../rattle` to hold a clone of `anthropics/rattle` with the
compiler already built (`rattle/build/rattle` present — building it from
source takes hours; see that repo's `AGENTS.md`). `README.md` pins the exact
Rattle source commit and compiler binary hash this repo is built against.

- `.bazelversion` pins the Bazel version (must match Rattle's own, currently 9.3.1).
- `.bazelrc` sets `--disk_cache` to a path shared with the Rattle checkout's own
  builds, so library/core and library/std proofs built there are reused here
  instead of reproving from scratch.
- A clean `--disk_cache` still proves `library/core` and `library/std` from
  scratch on first build, which is slow (tens of minutes) and memory-heavy
  (AnTT's theorem checker can use several GB per job) — expected, not a bug.
- `bazel build //tests/smoke:smoke` is a trivial sanity check (`fn main() {}`)
  that the module wiring (the `local_path_override`, the Bazel/Rust toolchain
  versions) still resolves; run it first if a build behaves strangely.

## Writing Rattle code, contracts or proofs

Before writing or editing a `.rt` file, or anything under `specs/`, `proofs/`
or `lemmas/`, read `../rattle/rattle/skills/rattle/SKILL.md` first (and
`../rattle/rattle/skills/antt/SKILL.md` for `.antt` files). Rattle looks like
Rust but contracts and proofs are written in AnTT, a separate proof assistant
— neither is Rust, Lean or Agda. `../rattle/rattle/docs/GUIDE.md` is the
fuller reference the skill points to.

A crate's layout (per the skill): `src/` for code and contracts, `specs/` for
the AnTT vocabulary contracts use, `proofs/` for the proofs, `lemmas/` for
proofs other crates import, `BUILD.bazel` for the `rattle_library` /
`rattle_binary` rule. Iterate with `bazel run //PACKAGE:NAME.dev` (incremental,
no verdict) before a full `bazel build` (verifies everything).

## Reference material

`reference/` (gitignored, local-only; see `reference/README.md`) holds
plaintext/XML extracted from the gitignored PDFs and zip archives in the repo
root: the ISO 20022 business model dictionary (eRepository), its Ecore
metamodel, and the "ISO20022 For Dummies" book as text. It's the authoritative
source for ISO 20022 field names and definitions — grep it rather than guess
a field name or definition. If it's missing, regenerate it with the commands
in `reference/README.md`.

## Conventions

- Keep PDFs, zip archives and epubs out of git (`.gitignore` covers them by
  extension) — this repo carries reference material as local files, not
  commits.
- `/bazel-*`, `/MODULE.bazel.lock` and `/reference/` are also gitignored:
  build output, the Bazel lockfile, and extracted reference text respectively.
