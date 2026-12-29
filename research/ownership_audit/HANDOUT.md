# Ownership/quarantine synthetic handout

**No MT5, demo, broker, live account or market history used. No strategy changes.** E005 remains owner-parked; this audit neither reopens it nor advances strategy performance. E003 remains rejected/inconclusive; no demo readiness inference.

Entry point from this independent checkout:

    python -m unittest discover -s tests -v

10 tests, standard library only (Python 3.10+), pass. The fixture is intentionally unable to submit, modify or close any external order. SyntheticRace merely appends in-memory records to demonstrate a counterexample.

## Finding: occupancy is not an atomic ownership lock

1. Terminal A reads zero positions/orders.
2. Terminal B reads the same empty state.
3. Both use their previously successful checks; a synthetic receipt appears for each.
4. Two records now coexist. A local magic value and check-before-entry did not establish account-wide exclusivity. Same magic on a second instance can look deceptively owned.
5. With independently established foreign/unattributed evidence, quarantine: no new entry or automatically close/cancel foreign positions/orders. This is detection after a race, not prevention.
6. Latch survives a synthetic restart through an explicitly shared store, not via assumed real persistence. A later empty snapshot never clears it automatically.
7. Manual release requires a strictly newer complete reconciled broker view, verified dedicated demo, exactly one terminal/EA instance, flat account and no pending/unresolved IDs, reviewed prior foreign deal IDs, and an explicit operator confirmation linked to that snapshot. Conflicting deal IDs stay latched even if absent from later history; authoritative resolution must be implemented separately.

## What the test actually covers

- Interleaved check/act race, external record arriving between check and synthetic receipt, same-magic second terminal and missing provenance.
- Foreign position/order/deal evidence (including cross-symbol contamination on a dedicated account), immutable deal-ID replay and conflicting duplicate IDs.
- Wrong account mode, unknown/excess topology, stale or incomplete/unreconciled broker state, pending IDs, no automatic release and no automatic foreign intervention.
- Manual release only after fresh flat reconciled evidence plus explicit review, and quarantine/review state across synthetic restart.

## Gate before any owner-operated demo review

A single dedicated demo account + one terminal + one EA instance remains an operational prerequisite. It is not a proved technical mutex. MQL magic/comment alone are not authenticated terminal identity; independent correlation of order request IDs and received broker records is required and broker-provided fields need review. The fixture's origin_instance, request_id, sequence, terminal_count, instance_count, complete/reconciled flags and operator-confirmation are trusted synthetic facts; the native system must independently establish them or remain fail-closed. Neither MT5 availability of account-wide other-terminal counts nor durable shared quarantine state is verified here. Conflicting historical rows require an authoritative export/reconciliation and explicit safety review; no release function is provided for that unresolved case.

Broker-side atomic admission, duplicate terminals across machines, partial fills and source identity, asynchronous stop/close events, persistence/atomic storage, reconciliation checkpoint and audit integrity, real broker receipt semantics and manual release UI are not tested. Native EA is untouched. No claims of profitable strategy or forward execution readiness.
