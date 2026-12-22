# iso20022

ISO 20022 message types, implemented and formally verified in
[Rattle](https://github.com/anthropics/rattle). Experimental — not for
real-world use (see `README.md`).

## Status

`common/bic` (BIC/ISO 9362 structural validation), `common/iban` (IBAN,
including its ISO 7064 MOD 97-10 checksum, proved as an equivalence between
an incremental fold and an independently-stated textbook definition),
`common/currency` (ISO 4217 currency code structure, per the eRepository's
own `[A-Z]{3,3}` `CodeSet` pattern — not membership in the externally
maintained, time-varying list of currently valid codes, which ISO 20022's
own dictionary doesn't embed either), `common/decimal`
(XML Schema's `decimal` with the `totalDigits`/`fractionDigits` facets:
an optional sign, at most one point, at least one digit, so `+5`, `.5` and
`5.` are accepted; leading zeros and trailing fraction zeros don't count),
`common/amount` (`ActiveOrHistoricCurrencyAndAmount`'s number: a
`common/decimal` of at most 18 digits, 5 of them after the point, not below
zero),
`common/date` (the
eRepository's `ISODate`: `YYYY-MM-DD` with real Gregorian calendar bounds,
leap years included), and `common/datetime` (`ISODateTime`'s local-time
form only, `YYYY-MM-DDThh:mm:ss` — reuses `common/date` for the date part;
the UTC `Z` suffix, explicit `+/-hh:mm` offsets, fractional seconds and the
`24:00:00` end-of-day sentinel are all out of scope), and `common/text`
(the eRepository's `Max35Text`: a character string of 1 to 35 characters,
no further pattern — reused across many ISO 20022 fields, not just
`EndToEndIdentification`; a length counts characters, as in XML Schema,
so `text::is_bounded` also requires well-formed UTF-8, read as table 3-7
of the Unicode Standard lists it. Its spec is a fold transcribing that
table; that it agrees with `core`'s `IsUtf8` isn't proved) are
the first proved crates (`common/account`, below, came later), each with
proved `#[test]` vectors against real-world examples (the first four also
have a `demo/`, from before demos were dropped as redundant — see
"Trusting a proof" below). `messages/pain/pain.001/` is the first message
crate, scoped to a first slice of `CustomerCreditTransferInitiationV13`.
`GroupHeader114`: all eight fields (`Authorisation`, at most two, in
`HeaderDetails`) — `MessageIdentification` (via
`common/text`), `CreationDateTime` (via `common/datetime`, so inheriting
its local-time-only scope limit), `NumberOfTransactions`
(`Max15NumericText`, `[0-9]{1,15}` — a digit-only pattern inlined in
`pain.001` itself rather than extracted to `common/`, since no second
message needs it yet), `ControlSum` (optional — `minOccurs="0"`, modeled
as a presence flag plus the byte string it selects; its type is
`DecimalNumber`, which may be negative and has up to 17 fraction
digits, by `common/decimal`), and `InitiatingParty`, only partially: its
`Name` field (`Max140Text`, via `common/text`'s `is_bounded`) and its
`CountryOfResidence` field (`CountryCode`, the eRepository's `[A-Z]{2,2}`
`CodeSet` — the same fixed-width uppercase shape `common/bic`'s own
country-code segment already checks inline, likewise inlined here rather
than extracted, since it's a different `CodeSet` pattern from
`common/currency`'s). `PartyIdentification272`'s other three fields
(`PostalAddress`, `Identification`, `ContactDetails`) are all themselves
optional, so a party with none of them present is already fully valid by
the standard's own rules; they just aren't checked here when present.
`PaymentInformation` (`PaymentInstruction51`): `PaymentInformationIdentification`
(`Max35Text`, via `common/text`), its own `NumberOfTransactions`/`ControlSum`
(same types, and so the same `is_valid_number_of_transactions`/
`is_valid_control_sum` functions, as `GroupHeader114`'s own — reused
directly, no new predicate logic), `PoolingAdjustmentDate` (a plain
`ISODate`, via `common/date`), `InstructionForDebtorAgent` (a
`Max140Text` — the same eRepository type, not just shape, as
`PartyIdentification272`'s `Name`, so reused via `is_valid_name`
directly), `Debtor` and `UltimateDebtor` (both the same
`PartyIdentification272` type as `InitiatingParty`, each reusing
`is_valid_initiating_party` directly for their own `Name`/
`CountryOfResidence` — same type, three different field names), and
`DebtorAgent` (a `BranchAndFinancialInstitutionIdentification8`, only its
required `BICFI` sub-field modeled, matching the precedent
`CreditorAgent`'s own BICFI-only slice already set for the exact same
complex type), `ChargesAccountAgent` (the exact same complex type as
`DebtorAgent`, just optional — same `bic` reuse, gated by a presence
flag), and `RequestedExecutionDate` (a
`DateAndDateTime2Choice` — either form, via `common/date` or
`common/datetime`, modeled as a boolean discriminant plus the one string
it selects); not yet covered: `BatchBooking` (a plain indicator — no
shape to formalize),
`RequestedAdviceType`, and
`PaymentMethod` (its `PaymentMethod3Code` enumeration's wire-format
values aren't in the eRepository export this project uses, only the
long-form code names, so not modeled without an authoritative source for
the actual codes). `CreditTransferTransactionInformation`
(`CreditTransferTransaction76`, per transaction, repeatable —
repetition/grouping itself out of scope, one transaction modeled as a
flat bag of fields): `EndToEndIdentification` (via `common/text`) +
amount + currency + `CreditorAccount` + creditor BIC, plus `IntermediaryAgent1`/`2`/`3` (each the exact
same `BranchAndFinancialInstitutionIdentification8` type as
`CreditorAgent`, a separate optional BICFI-only slice per agent, now also
cross-checked against each other: `IntermediaryAgent2Rule`/
`IntermediaryAgent3Rule` require `IntermediaryAgent2` only if
`IntermediaryAgent1` is present, and `IntermediaryAgent3` only if
`IntermediaryAgent2` is present — a formalization gap caught after these
three fields had already been modeled independently in an earlier
increment, fixed by adding the two ordering checks directly to
`is_valid_credit_transfer`'s own conjunction, no new parameters needed
since the three presence flags already existed) and `Creditor`/`UltimateCreditor` (both the same `PartyIdentification272`
type as `Debtor`/`UltimateDebtor`, reusing `is_valid_initiating_party`
directly), and `InstructionForCreditorAgent` (`InstructionForCreditorAgent3`
— only its `InstructionInformation` sub-field, the exact same `Max140Text`
type as `PaymentInstruction51`-level `InstructionForDebtorAgent`, reused
via `is_valid_name`; its `Code` sub-field is an unconfirmed external
codelist, skipped, and unlike `InstructionForDebtorAgent` no eRepository
rule entangles this field with anything else), and `ExchangeRateInformation`
(`ExchangeRate1`'s `UnitCurrency`, `ExchangeRate` and `ContractIdentification`
sub-fields: `UnitCurrency`/`ContractIdentification` via the same
`ActiveOrHistoricCurrencyCode`/`Max35Text` types `common/currency`/
`common/text` already check, and `ExchangeRate` (a `BaseOneRate` —
`totalDigits="11" fractionDigits="10"`, no `minInclusive`, so unlike
`common/amount`'s amount type it may be negative), by
`common/decimal` with those bounds. `RateType` (an unconfirmed
external codelist) is the only sub-field still left out), and
`MandateRelatedInformation`
(`CreditTransferMandateData1`'s sub-fields; six as flat parameters: `MandateIdentification`
(`common/text`'s `Max35Text`), `DateOfSignature`/`FirstPaymentDate`/
`FinalPaymentDate` (`common/date`'s `ISODate`), `DateOfVerification`
(`common/datetime`'s `ISODateTime`), and `ElectronicSignature` (a new
`Max10KBinary` — 1 to 10240 bytes, inlined as
`is_valid_electronic_signature`); `Type`/`Frequency`/`Reason` are in
`TransactionDetails`, with their code lists. Grouped into its own
`is_valid_mandate_related_information` function, the same pattern
`is_valid_initiating_party` already uses — not just for symmetry, but
because folding all 6 checks directly into `is_valid_credit_transfer`'s
own flat conjunction (16 optional fields at that point) made its return
goal too large for the default proof tactic to resolve automatically),
and `Tax` (`TaxData1`'s 9 of 11 sub-fields: `Creditor` (`TaxParty1`) and
`Debtor`/`UltimateDebtor` (`TaxParty2` — a distinct but identically-shaped
eRepository type, confirmed by direct lookup rather than assumed to be
`PartyIdentification272`), each checked via a new shared
`is_valid_tax_party` function covering their own `TaxIdentification`/
`RegistrationIdentification`/`TaxType` (all `Max35Text`), plus
`AdministrationZone`/`Method` (`common/text`'s `Max35Text`),
`ReferenceNumber` (`common/text`'s `Max140Text`, via `is_valid_name` —
correcting an initial assumption of `Max35Text`, caught by direct
eRepository lookup before coding), `TotalTaxableBaseAmount`/
`TotalTaxAmount` (`common/amount`'s `ActiveOrHistoricCurrencyAndAmount`),
and `Date` (`common/date`'s `ISODate`); `SequenceNumber` (a plain
`Number` — `totalDigits="18" fractionDigits="0"`, checked by
`is_valid_sequence_number`: digits-only, 1 to 18 characters, no sign or
fraction, per the project's non-negative reading — the facets alone would
also admit a leading `-`) and `Record` (`TaxRecord3`, a single optional
composite, not repeated) are left out: its four nested composites plus a
required `Reference` are a composite-tree design call for deliberate review.
Grouped into its own `is_valid_tax`/`is_valid_tax_party` pair from the
start — the same pattern as `is_valid_mandate_related_information`,
applied proactively this time to avoid repeating that proof-tactic
scaling failure rather than discovering it again), and `ChequeInstruction`
(`Cheque19`'s 5 of 12 sub-fields that both have `maxOccurs="1"` and reuse
an existing predicate directly: `ChequeNumber`/`FormsCode`/
`RegionalClearingZone`/`PrintLocation` (all `Max35Text`, via
`common/text`) and `ChequeMaturityDate` (`common/date`'s `ISODate`).
`MemoField` (`maxOccurs="2"`) and `Signature` (`maxOccurs="5"`) are
genuinely repeated fields, not single optional ones as the originating
`/loop` plan assumed — caught by direct eRepository lookup before coding
— and are left out along with the rest of this crate's repetition/
multiplicity scope limit, rather than modeling only their first
occurrence. `ChequeType`/`InstructionPriority` (unconfirmed external
codelists) and `ChequeFrom`/`DeliverTo`/`DeliveryMethod` (composites,
the first two gated by a mandatory postal address, itself out of scope)
are also left out. Grouped into its own `is_valid_cheque_instruction`
function from the start, the same proactive pattern as `is_valid_tax`),
and `RemittanceInformation` (`RemittanceInformation26` — only its
`Unstructured` sub-field, `common/text`'s `Max140Text`, reused via
`is_valid_name`; its `Structured` sub-field is a composite, left out).
Not yet covered at this
level: `UltimateDebtor` and
`InstructionForDebtorAgent` (both have their own eRepository cross-field
mutual-exclusion rule against the `PaymentInstruction51`-level field of
the same name, and `InstructionForDebtorAgent` here is a composite, not
the plain `Max140Text` the `PaymentInstruction51`-level field is),
`ExchangeRateInformation`'s own `RateType` sub-field (see
above), `Tax`'s own `SequenceNumber`/`Record` sub-fields
(see above), `ChequeInstruction`'s own `ChequeType`/`InstructionPriority`/
`ChequeFrom`/`DeliverTo`/`DeliveryMethod`/`MemoField`/`Signature`
sub-fields (see above), `RemittanceInformation`'s own `Structured`
sub-field (see above).

Every `PartyIdentification272` in `pain.001` (`InitiatingParty`, `Debtor`,
`UltimateDebtor`, `Creditor`, `UltimateCreditor`) is `common/party`'s `Party`,
checked in full. Where the text above names `is_valid_initiating_party`, that
is `party::is_valid`.

Fields added after the first pass sit in one struct per level
(`HeaderDetails`, `PaymentDetails`, `TransactionDetails`), so a new one
doesn't change every call: `ForwardingAgent`, `InitiationSource`,
`ChargeBearer` at both levels (`ChargeBearerRule`: one level only),
`InstructionIdentification`, `UETR` and both `TaxParty2` `Authorisation`s.
`Amount` is the whole `AmountType4Choice`, instructed or equivalent. A code
list's wire values are in its parent code set, named by its `trace`
attribute. Still not modeled: `SupplementaryData` (open content).

Repeated fields are borrowed slices, each item checked in a proved loop,
with the dictionary's maximum where it has one: `Authorisation` (2),
`MemoField` (2), `Signature` (5), and without a maximum `ServiceLevel`,
`InstructionForCreditorAgent` (with its rule: no `CreditorAccount` when a
code is `CHQB`) and `Unstructured`. `common/text`'s `are_bounded` is the
shared check for repeated text. Where the text below says a field is left
out for being repeated, this paragraph replaces it. The two composite
repeats are modeled too: `RelatedRemittanceInformation` (10, without its
postal address yet) and `RegulatoryReporting` (10, with
`ReportingCodeAndInformationRule`).

`PaymentTypeInformation` is checked at both levels for `LocalInstrument`
and `CategoryPurpose` (code of at most 35 and 4 characters, or
`Max35Text`), with `PaymentTypeInformationRule` (at one level only).
`InstructionPriority` (`HIGH`/`NORM`) and `ServiceLevel` are checked too,
as are `Purpose` and the cheque's type, priority and delivery method.

`common/address` is `PostalAddress27`: every field optional, each within its
length, at most seven `AddressLine`s, and `AddressType` as a code or a
`GenericIdentification30`.

`common/agent` is `BranchAndFinancialInstitutionIdentification8`, every
identification optional including `BICFI`: clearing system member, `LEI`
(`[A-Z0-9]{18}[0-9]{2}`, pattern only), name, postal address, other
identification and branch. In `pain.001` every agent is this `Agent`:
`ForwardingAgent`, `DebtorAgent` (mandatory), `ChargesAccountAgent`,
`CreditorAgent` (optional, as the standard has it) and the intermediaries.
Where the text below speaks of an agent's `BICFI` slice, this replaces it.
`ChargesAccountAgentRule` (the charges agent is a branch of the debtor
agent) isn't checked: what counts as the same agent needs a decision.

`PaymentMethod` (`CHK`, `TRF`, `TRA`; in `PaymentDetails`, and
`no_payment_details` is a transfer) carries the cheque rules, checked at
payment-instruction level: a cheque has no `CreditorAccount`, only a cheque
has a `ChequeInstruction`, a transfer needs a `Creditor` or a
`CreditorAccount`, and the delivery code decides whether a `CreditorAgent`
must or must not be there. `ChequeFromGuideline` is guidance and isn't
checked. `ChequeFrom`, `DeliverTo` and the remittance location's address are
`common/address`'s `NameAndAddress`. This replaces what the text here says
about `PaymentMethod` and the cheque rules being left out.

`common/party` is `PartyIdentification272` in full: `Name`, `PostalAddress`,
`Identification` (organisation or private), `CountryOfResidence` and
`ContactDetails` (`PhoneNumber` is `\+[0-9]{1,3}-[0-9()+\-]{1,30}`). A code
set restricted from a parent takes only its own codes, so list them from
the restricted set's entries, not the parent's.

`common/tax` is `TaxData1` in full, records and their amounts included, each
amount with its currency. `ISOYear` is taken as four digits.

In `pain.001`, `Tax` is one `Option<tax::Tax>`. That replaces what the text
here says about `is_valid_tax`, `is_valid_tax_party`, the flat tax fields,
`Record` being left out and `TaxAuthorisation` in `TransactionDetails`.

`common/remittance` is `StructuredRemittanceInformation22` in full, over
`common/party` and `common/tax`. `RemittanceAmountAndTypeGuideline` is
guidance and isn't checked.

`RemittanceInformation`'s `Structured` is a slice of
`remittance::Structured` in `TransactionDetails`, which replaces what the
text here says about it being left out.

`common/account` is the eRepository's `CashAccount40`, the type of every
account in `pain.001`: an optional identification (IBAN, checked by
`common/iban`, or `Other`: 1 to 34 characters with optional scheme name and
issuer), type, currency, name (`Max70Text`) and proxy, with
`IdentificationOrProxyPresenceRule` (identification or proxy present).
External codes are checked for 1 to 4 characters, not list membership;
all lengths count characters, via `common/text`. It
is this project's first crate over structs and enums, and it lives in
`common/` although only `pain.001` uses it so far, to prove the type on its
own. `pain.001` uses it for `DebtorAccount` (mandatory),
`DebtorAgentAccount`, `ChargesAccount`, `CreditorAccount`,
`CreditorAgentAccount` and the three `IntermediaryAgent` accounts, and
checks that an intermediary agent's account comes only with its agent and
that `ChargesAccountAgent` comes only with a `ChargesAccount`. The cheque
rules on `CreditorAccount` depend on `PaymentMethod`, so they aren't checked.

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
