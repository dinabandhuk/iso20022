# iso20022

ISO 20022 message types, implemented and formally verified in
[Rattle](https://github.com/anthropics/rattle). Experimental — not for
real-world use (see `README.md`).

## Status

### Shared types (`common/`)

Each has proved `#[test]` vectors from the dictionary's bounds or real-world
examples. A length counts characters, as in XML Schema, and text must be
well-formed UTF-8 (`text::is_bounded`). That spec is a fold transcribing
table 3-7 of the Unicode Standard, proved to accept exactly `core`'s UTF-8
encodings of 1 to N scalar values (`common/text/proofs/Utf8.antt`). External codes are checked for length, not list membership.

- `bic`: ISO 9362 structure. `iban`: ISO 13616 with the MOD 97-10 checksum,
  proved as an equivalence between an incremental fold and a textbook
  definition.
- `currency`: `[A-Z]{3,3}` only. Membership in ISO 4217's list isn't checked;
  the dictionary doesn't embed it either.
- `decimal`: XML Schema's `decimal` with `totalDigits`/`fractionDigits`. `+5`,
  `.5` and `5.` are accepted; leading zeros and trailing fraction zeros don't
  count.
- `amount`: at most 18 digits, 5 after the point, not below zero.
- `date`: `ISODate`, real Gregorian bounds. `datetime`: `ISODateTime`, XML
  Schema's `dateTime` with a four-digit year: optional fraction, `Z` or an
  offset within ±14:00, and `24:00:00` as the end of the day.
- `text`: `Max35Text` and friends, and `are_bounded` for repeated text.
- `identifiers`: `Max15NumericText`, `UUIDv4Identifier` and `UTIIdentifier`.
- `interbank`: what the interbank messages share (payment identification and
  type, settlement timing, agreed rate, signature, agent chains, and counting
  and decimal totals with their overflow lemmas); `status`: what the status
  reports share. Their tests are in `pacs.008` and `pain.002`.
- `address`: `PostalAddress27`, at most seven `AddressLine`s.
- `agent`: `BranchAndFinancialInstitutionIdentification8`, every
  identification optional including `BICFI`. `LEI` is a pattern check only.
- `party`: `PartyIdentification272`.
- `account`: `CashAccount40` with `IdentificationOrProxyPresenceRule`.
- `tax`: `TaxData1`. `ISOYear` is taken as four digits, and `SequenceNumber`
  as non-negative (its facets alone would admit a `-`).
- `remittance`: `StructuredRemittanceInformation22`.
- `reporting`: `InstructionForCreditorAgent3`, `RemittanceLocation8` and
  `RegulatoryReporting10`.
- `settlement`: `SettlementInstruction15` and its nine rules.

A code set restricted from a parent takes only its own codes, so list them
from the restricted set's entries. The wire values are in the parent set,
named by the set's `trace` attribute.

- `xml`: a reader for the part of XML 1.0 that the messages use (no `DOCTYPE`,
  `CDATA`, processing instructions or mixed content; ASCII names). Proved not to
  panic and to terminate, and to accept only well-formed input: UTF-8, then tags
  that close by name, with no repeated attribute, around exactly one root
  (`well_formed`, a token grammar transcribing XML 1.0's productions, stated on
  the input alone). Also proved: the tree's elements are exactly the input's
  opening and empty tags, in order, under the names as written, and each
  node's `end` closes exactly the elements nested inside it
  (`well_formed_tree` and `tree_shaped`, over each tag's depth), and every leaf
  element's text is its character data with references replaced
  (`leaf_texts`), and the tree's attributes are exactly the input's, each with
  its element, name and value. Not proved: that every good document is
  accepted; its tests run
  (`bazel test //common/xml:xml_test`) for those. The
  structure check is proved: when `conforms` accepts, every element has a type
  from the table (the root, type 0) and either is a leaf with no elements or has
  direct children that are each field's tag in turn, within
  `minOccurs`/`maxOccurs`, or all one field's tag for a choice, each child
  having the type that the field with its name gives.

- `elements`: from a checked tree to the shared types (parties, agents,
  accounts, mandates, tax, remittance), and `document`, which parses a whole
  file and checks it against a message's element table. Both readers use it. What it
  returns is proved in one statement (`read_as`): the tree is the input's, and
  satisfies the table.

### `messages/pain/pain.001`: `CustomerCreditTransferInitiationV13`

One struct per dictionary component: `Message` holds a `GroupHeader` and at
least one `PaymentInstruction`, each with at least one `CreditTransfer`. Every
item of every repeated field is checked, in a proved loop, with the
dictionary's maximum where it has one. `is_valid_message`,
`is_valid_group_header`, `is_valid_payment_instruction` and
`is_valid_credit_transfer` check each level on its own; `is_fitting` adds the
rules between a transaction and its instruction. The constructors
(`header_of`, `instruction_of`, `transfer_of`, `no_mandate`, `no_cheque`,
`no_exchange_rate`) set the mandatory fields and leave the rest absent.

Rules checked: `ChargeBearerRule`, `PaymentTypeInformationRule`,
`UltimateDebtorRule`, `InstructionForDebtorAgentRule`,
`InstructionForCreditorAgentRule`, `ChargesAccountRule`, the
`IntermediaryAgent` and intermediary account rules, `ChequeMaturityDateRule`,
`ChequeInstructionRule`, the cheque and non-cheque payment method rules, the
delivery method's `CreditorAgent` rules, and `ReportingCodeAndInformationRule`.

Not checked:

- `ChargesAccountAgentRule` (the charges agent is a branch of the debtor
  agent): what counts as the same agent needs a decision.
- The guidelines (`UltimateDebtor`, `UltimateCreditor`, `ChequeFrom`,
  `DeliverTo`, `RemittanceAmountAndType`): advice, not rules.
- `SupplementaryData` (open content).
- `NumberOfTransactions` and `ControlSum` against the transactions: the
  dictionary states no rule tying them.
- Registration of currency, country and BIC codes.

### `messages/pain/pain.001/reader`

`is_valid` takes the bytes of a `pain.001.001.13` XML file: it reads them with
`common/xml`, refuses any element, order, count or attribute the dictionary
doesn't have (`SupplementaryData` included), builds the structs above
(`src/bind.rt`) and runs `is_valid_message`. `messages/pain/pain.001/check` is
a command line for it (`check < message.xml`).

The element table, `src/schema.rt`, is generated by `tools/gen_schema.py`;
element order is taken to be the dictionary's (there is no XSD to check it
against), and the namespace must be the default one, unprefixed.

Proved: no panic, termination, and that every element of an accepted document
satisfies the content model of its type, the type its parent's field gives it,
and that the only attributes are the required `Ccy`s and the root's namespace
declarations, and that the input is well formed (see `xml` above). Not proved:
that every valid file is accepted, that the table matches the dictionary, or
that each element reaches the field it names.
`tools/check_binding.py` compares each name in `bind.rt` with the dictionary's
name for the tag it reads (it reads the text, and doesn't follow variables).
`tools/sweep_reader.py` builds documents with every element and empties one
value at a time, which shows every value is looked at, not which field it
reaches: swapping two fields of one type passes it. Run both after changing the
binder or the table.
`tools/check_limits.py` puts values just inside and outside each element's
dictionary facets through the same checker; its differences should only be
cross-field rules and `SeqNb`'s sign.
`tools/fuzz_reader.py` compares each reader with Python's expat: rewrites that
change nothing in XML must still be accepted (that every good document is
accepted isn't proved), and a damaged document that is accepted must be well
formed to expat.

### `messages/pain/pain.002`: `CustomerPaymentStatusReportV15`

Every field but `SupplementaryData`, as structs: the group
header, the original group's status, and each original payment instruction's
and transaction's status with reasons, counts, charges, tracker data and the
original transaction reference. Rules checked: the four `GroupStatus` rules,
the same four between payment information and transaction status,
`StatusReasonRule` (`NARR` needs additional information),
`StatusReasonInformationRule` (with a group status other than `RJCT` or `PDNG`,
no additional information), the nine `SettlementInstruction15` rules and the
two amendment indicator rules. `NumberOfTransactionPerStatusGuideline` is
advice and isn't checked. External codes are checked for length only.
Mandate types shared with `pain.001` are in `common/mandate`.

`reader` and `check` are as `pain.001`'s, with the same proofs and the same
limits on what is proved. `MESSAGE=pain.002 python3 -I tools/sweep_reader.py`
is the sweep, and `tools/check_binding.py` covers all the readers.

### `messages/pacs/pacs.008`: `FIToFICustomerCreditTransferV14`

Every field but `SupplementaryData`: a `GroupHeader` and at least one
`CreditTransfer`. `is_valid_header`, `is_valid_transfer` and `is_fitting` (the
rules between a transaction and the header) are proved equal to their specs.

Rules checked: the instructing and instructed agent, settlement date, payment
type and expiry date-time level rules, `TotalInterbankSettlementAmountRule`,
`...AndSumRule` and `...AndDateRule`,
`NumberOfTransactionsAndCreditTransfersRule`, the three exchange rate rules,
the two charges rules, `InstructionForCreditorAgentRule` (`CHQB`), the
intermediary and previous instructing agent rules,
`TransactionIdentificationPresenceRule`, `AdditionalDateTimePresenceRule` and
the settlement method rules.

The count and sum rules (`counted`, `summed`) are proved both ways: an accepted
message's count and total are right, and a message that passes everything else
with a right count and total is accepted. A valid amount's total is proved to
fit the `u128` it is added up in (`amount-fits`).

Not checked: the guidelines, `SupplementaryData`, external code list
membership.

`reader` and `check` are as `pain.001`'s, with the same proofs and limits.
`MESSAGE=pacs.008 python3 -I tools/sweep_reader.py` is the sweep, and
`tools/check_limits.py` takes the same option.

### Generated binders

The `bind.rt` of `pacs.002` and `pacs.008` is written by
`tools/gen_message.py bind <message>` from the structs' doc comments and field
names; change the structs or the generator, not the file. `pain.001` and
`pain.002`'s are handwritten. `common/status` holds what `pain.002` shares with
`pacs.002`.

### `messages/pacs/pacs.002`: `FIToFIPaymentStatusReportV16`

Every field but `SupplementaryData`: the group header, any number of original
groups' statuses, and each transaction's status. Rules checked: the four
`GroupStatus` rules (every group status given constrains every transaction,
whichever group it names: the text ties none to a group), the three
`OriginalGroupInformation` presence rules, and the rules on the parts in
`common/status`. `reader` and `check` are as `pain.001`'s, with a generated
`bind.rt`.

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

## Delegating to subagents

Default to doing the work directly. Only hand a chunk to a subagent (a
fresh, zero-context agent especially) when it's large, mechanical,
well-templated and self-contained enough that paying the fixed cost of
restating context once is worth it — e.g. "write and prove this whole
sibling crate, following this exact worked crate as a template." Never
delegate something small (a demo file, a one-line fix) — restating context
costs more than it saves. Never fan out several agents in parallel for
sequential/dependent work, such as an iterative proof loop where each step
needs the previous step's actual compiler error — there's no parallelism to
gain, only duplicated context cost. When delegation is the right call, give
a complete brief (objective, exact scope boundaries, what not to touch, the
verification loop, concrete templates) rather than a terse one; a vague
brief causes duplicate work or missed scope.

## Trusting a proof, not just getting one

A Rattle proof only checks code against its contract - nothing checks the
contract against the real standard it claims to formalize. Three things
guard against a contract that's wrong, vacuous, or gamed:

- **External test vectors, proved not printed.** Every crate needs a few
  `#[test]` functions (checked by the same kernel as the crate itself, per
  `../rattle/rattle/tests/runner/README.md` — "Tests and their helpers are
  proved like any function"; mark them `#[total]` so a false `assert!` is a
  build failure, not just a run someone might not check) asserting
  known-correct and known-bad values from an authoritative external source
  (a standard's own worked examples, well-known real-world values) — never
  a value computed or invented by whoever wrote the crate. These proved
  vectors are the trust mechanism; don't also write an unproved `demo/`
  binary alongside them — it adds nothing a proved test doesn't already
  cover (earlier crates in this repo have one anyway, from before this was
  settled; no need to go back and remove them).
- **Mutate it before calling it done.** Flip a comparison, change a
  constant, swap two similar branches, confirm `bazel build` refuses both
  the crate and its `.tests` target, then revert. A contract (or test)
  that still passes after a real mutation is vacuous or has a gap, whatever
  its proof looks like.
- **Periodic independent review.** The `formalization-audit` skill
  (`.claude/skills/formalization-audit/`) re-derives a crate's spec from
  the cited standard text with a fresh, full-strength agent that never
  sees the existing spec, then diffs the two. Not routine — call it before
  trusting a crate you didn't write this session, before a release, or
  whenever a result feels too convenient.

## Reference data

`reference/` (gitignored; see `reference/README.md`) holds the eRepository
business dictionary, Ecore metamodel and the "ISO20022 For Dummies" text,
extracted from the gitignored PDFs/zips in the repo root. Grep it for a field
name or definition rather than guessing; regenerate it from `reference/README.md`
if missing.

<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:cdcea925 -->
## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for durable project facts — not per-tool memory files, which fragment across accounts; keep per-operator preferences in your harness's own memory

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md for details and anti-patterns.

## Agent Context Profiles

The managed Beads block is task-tracking guidance, not permission to override repository, user, or orchestrator instructions.

- **Conservative (default)**: Use `bd` for task tracking. Do not run git commits, git pushes, or Dolt remote sync unless explicitly asked. At handoff, report changed files, validation, and suggested next commands.
- **Minimal**: Keep tool instruction files as pointers to `bd prime`; use the same conservative git policy unless active instructions say otherwise.
- **Team-maintainer**: Only when the repository explicitly opts in, agents may close beads, run quality gates, commit, and push as part of session close. A current "do not commit" or "do not push" instruction still wins.

## Session Completion

This protocol applies when ending a Beads implementation workflow. It is subordinate to explicit user, repository, and orchestrator instructions.

1. **File issues for remaining work** - Create beads for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **Handle git/sync by active profile**:
   ```bash
   # Conservative/minimal/default: report status and proposed commands; wait for approval.
   git status

   # Team-maintainer opt-in only, unless current instructions forbid it:
   git pull --rebase
   git push
   git status
   ```
5. **Hand off** - Summarize changes, validation, issue status, and any blocked sync/commit/push step

**Critical rules:**
- Explicit user or orchestrator instructions override this Beads block.
- Do not commit or push without clear authority from the active profile or the current user request.
- If a required sync or push is blocked, stop and report the exact command and error.
<!-- END BEADS INTEGRATION -->

<!-- BEGIN BEADS CODEX SETUP: generated by bd setup codex -->
## Beads Issue Tracker

Use Beads (`bd`) for durable task tracking in repositories that include it. Use the `beads` skill at `.agents/skills/beads/SKILL.md` (project install) or `~/.agents/skills/beads/SKILL.md` (global install) for Beads workflow guidance, then use the `bd` CLI for issue operations.

### Quick Reference

```bash
bd ready                # Find available work
bd show <id>            # View issue details
bd update <id> --claim  # Claim work
bd close <id>           # Complete work
bd prime                # Refresh Beads context
```

### Rules

- Use `bd` for all task tracking; do not create markdown TODO lists.
- Run `bd prime` when Beads context is missing or stale. Codex 0.129.0+ can load Beads context automatically through native hooks; use `/hooks` to inspect or toggle them.
- Keep durable project facts in Beads via `bd remember` rather than in per-tool memory files, which fragment across accounts; per-operator preferences belong in your harness's own memory.

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md for details and anti-patterns.
<!-- END BEADS CODEX SETUP -->
