# GateLen design

## Invariants

1. **Order invariance** — ledger state is a function of the multiset of
   accepted records only. Identified records collapse to `(door, id)` keeping
   the max value (idempotent retries); anonymous records keep a multiplicity
   keyed by `(door, value)`.
2. **Outlier robustness** — the jitter estimator is an upper median with an
   iterative MAD trim. It never averages a wild reading into the baseline.
3. **Evidence isolation** — `assess_door` receives one door's slice of the
   ledger and that door's baseline. There is no cross-door argument.
4. **Permit binding** — `permit_id = SHA256(canonical(decision, scope, actions,
   evidence_status, state_digest, reviewed))`. `verify` recomputes the expected
   actions and rejects any mismatch.
5. **Restart readback** — `snapshot = {ledger: plain data, digest: SHA256}`.
   `from_snapshot` re-verifies the digest before rebuilding.

## Evidence status

| condition | status |
| --- | --- |
| recount near baseline, event abnormal | `falsified` |
| recount near event | `sustained` |
| door's noise centre elevated above baseline, event abnormal | `sustained` |
| door's noise explains every event (>= 3 samples) | `falsified` |
| otherwise (including no samples / no recount) | `unresolved` |

`platform-hold` ignores status. `door-permit` opens a door only if its status
is `falsified`; everything else holds. `sustained` means a real surge, so it
never opens.

## Determinism notes

* All JSON is canonicalised with sorted keys and no whitespace.
* Booleans are rejected where integers are required (`bool` is an `int`).
* Reports and permits are emitted in sorted door order.
* No wall-clock, randomness or process identity enters any persisted value.
