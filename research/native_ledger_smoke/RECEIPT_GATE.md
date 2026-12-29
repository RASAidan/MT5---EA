# Native 15-row acceptance receipt gate (synthetic artifact consistency only)

This tool is deliberately separate from the frozen source and Python reference
at f1e3bb98f3a8df059b0c0a0ccf7f100b4d5aac43. It changes neither. No MT5 was
launched; no custom symbol was imported; no broker/account/order access occurred.
Existing native parity is **unverified**. A string match is not an MT5 run.

## Inputs and decision

Use an immutable per-run folder named a canonical lowercase v4 UUID, containing
receipt.json and six explicit artifacts named exactly as below. Supply a separate
trusted prior-run registry JSON, with schema native-ledger-run-registry-v1 and
run_ids equal to a list of previously consumed IDs (empty only for first run).
The verifier is read-only; an external reviewer must maintain that registry
atomically and ensure it covers all attempts. It cannot establish global
uniqueness or defend against a falsified/rolled-back registry.

Receipt schema (illustrative placeholders, **not evidence**):

    {
      "schema": "native-ledger-receipt-v1",
      "run_id": "<folder UUID>",
      "attempt": 1,
      "retry_of": null,
      "status": "COMPLETE_UNVERIFIED",
      "mode": "MATH_CALCULATIONS",
      "fixture_kind": "SYNTHETIC",
      "isolation_status": "NOT_VERIFIED",
      "frozen_commit": "f1e3bb98f3a8df059b0c0a0ccf7f100b4d5aac43",
      "artifacts": {
        "source": {"file": "NativeLedgerSmoke.mq5", "sha256": "<64 lowercase hex>"},
        "include": {"file": "Signal.mqh", "sha256": "<64 lowercase hex>"},
        "binary": {"file": "NativeLedgerSmoke.ex5", "sha256": "<64 lowercase hex>"},
        "config": {"file": "tester.ini", "sha256": "<64 lowercase hex>"},
        "expected_ledger": {"file": "expected_ledger.txt", "sha256": "<64 lowercase hex>"},
        "observed_log": {"file": "tester.log", "sha256": "<64 lowercase hex>"}
      }
    }

All input artifact hashes bind exact captured bytes. Source, include and expected
ledger also bind independently hard-coded frozen LF-normalized digests, allowing
only LF/CRLF checkout differences; rehashing a tampered source/ledger cannot pass.
Missing keys/files, extras in schemas, duplicate JSON keys, invalid hashes,
reused IDs, symlink artifact files, renamed paths, unknown modes/statuses, any
retry_of/attempt other than null/1, boolean or float attempt aliases, and positive
isolation claims fail closed. The current first-attempt-only schema cannot
accept a retry. Preserve failed originals; a later retry must have a separately
reviewed extension and audit chain, not overwrite the old receipt.

Mode MATH_CALCULATIONS means declared Model=3, no quote execution claim. Mode
SYNTHETIC_QUOTE_TEST means declared Model=4 and custom synthetic symbol name;
this gate still verifies only the same **in-memory** 15-row ledger, NOT tick
import/availability/execution. Mode mismatch fails. Strict [Tester] config
allowlist also requires explicit RAS_SYNTH_LEDGER, exact fixture EA name and
period/date window, local-only, no remote/cloud, no optimization/forward/visual
and no extra settings. This is a deliberately narrow *fixture descriptor*,
not a tested launch config. It does not prove terminal behavior, DLL/login
policy, inherited defaults, custom-symbol provenance, or disabled networking.

Exactly 17 prefixed lines (BEGIN + 15 frozen rows + END) must occur in order.
A UTF-8/UTF-8-BOM or BOM-marked UTF-16 raw log is accepted. Duplicate, missing,
extra, changed, reordered prefixed rows fail even if rehashed. Non-ledger log
lines are not evaluated; absence of failure messages/process errors and successful
completion are independent review steps. The gate never asserts receipt origin.

    python -B -m research.native_ledger_smoke.receipt_gate <run-folder> --prior-run-registry <registry.json>
    python -B -m unittest discover -s tests -p test_native_receipt_gate.py -v

On match, output is CONSISTENT_SYNTHETIC_TEXT_ONLY and rows=15, with
runtime_verified, isolation_verified, binary_provenance_verified and
quote_execution_verified all false. Exit 2 indicates rejection. Unit fixtures
copy exact frozen textual inputs and use deliberately fake/non-executable EX5
bytes and a generated mock log to demonstrate that result limitations are real.
No compiled executable is committed.

## Independent gates still required before any runtime parity claim

- Reviewer-authenticated source/build recipe, compiler version/log and actual
  EX5 captured from the same build; manifest integrity alone cannot prove it.
- Credential-free, clean separate data root and independently enforced outbound
  network isolation, no active production terminal/accounts, no copied private
  profiles/history, no broker credentials, no DLL/live/cloud/remote permissions.
- Actual launched executable/path, exact applied config, effective test mode,
  isolated local agent identity, complete genuine per-run terminal and agent log,
  completed status and zero orders, and a trace from capture to manifest. Any
  custom quote test also requires synthetic-only history/import receipt and
  independent data/quote execution verification.
- Retain actual failures, including the separately identified floating-point
  threshold discrepancy risk. Do not change frozen reference to force a pass.

No trading, profitability, broker parity, or demo-forward promotion follows
from this gate. E005 and sealed samples remain untouched.
