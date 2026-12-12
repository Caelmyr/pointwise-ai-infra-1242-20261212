# GateLen

Passenger-count invariants and door permits for platform gates.

The scenario of record: a baseline count of 40, both doors reporting an event
of 120, and a manual recount of **D1 = 40** with **D2 not reviewed**. GateLen
offers two decisions:

* **`platform-hold`** — both doors closed. Always safe, never depends on
  adjudication.
* **`door-permit`** — D1 opens (its recount proves the 120 was counter jitter),
  D2 stays closed (no evidence either way). An unresolved door never opens.

## Guarantees

* **Order invariance** — the ledger folds records into a commutative,
  idempotent multiset. Every sample/event/review order produces the same state
  digest, permit id and door commands.
* **Outlier robustness** — evidence uses an upper-median centre with a MAD
  filter, so a wild reading (e.g. 999) cannot flip a door's verdict.
* **Evidence isolation** — each door is adjudicated only against its own
  samples, baseline, events and recount. D1's evidence can never move D2.
* **Permit binding** — a permit is bound to its door scope, each door's
  evidence status and a SHA-256 digest of the ledger state. Reusing it for
  another door or after new samples arrive fails closed.
* **Restart readback** — the ledger snapshots to plain data plus a digest and
  rebuilds from it, reproducing the same state, permit and release.

## Local Python (3.11 standard library only)

    PYTHONPATH=src python3 -m unittest discover -s tests -v
    PYTHONPATH=src python3 -m gatelen demo
    PYTHONPATH=src python3 -m gatelen bench
    PYTHONPATH=src python3 -m gatelen fuzz
    PYTHONPATH=src python3 -m gatelen check
    PYTHONPATH=src python3 -m gatelen serve --port 8080

## HTTP API (JSON)

| Route | Method | Purpose |
| --- | --- | --- |
| `/health` | GET | liveness + built-in invariant checks |
| `/demo` | GET | documented scenario, both decisions |
| `/bench` | GET | timing + order-invariance check |
| `/fuzz` | GET | randomised robustness check |
| `/upload` | POST | validate + persist samples/events/reviews |
| `/diagnose` | POST | per-door evidence reports |
| `/permit` | POST | issue, verify and release a decision |
| `/verify` | POST | re-verify a permit read back from storage |
| `/restart` | POST | rebuild from snapshot, prove the decision is stable |
| `/snapshot` | GET | durable snapshot (ledger + digest) |

## Optional Docker Compose

    docker compose up --build
