# GateLen API

upload / diagnose / permit.

## Pipeline

    intake -> ledger -> evidence -> permit -> release

* **intake** validates shape, type, range and door membership; malformed
  records are rejected individually and never block the rest of a batch.
* **ledger** folds accepted records into a canonical, order-invariant state and
  can snapshot/restore it with a digest.
* **evidence** adjudicates each door's events against that door's own baseline,
  jitter and manual recount. Status is `falsified`, `sustained` or
  `unresolved`; only `falsified` supports opening a door.
* **permits** turn evidence into per-door commands. `platform-hold` closes both
  doors; `door-permit` opens only a `falsified` door.
* **release** emits physical commands only for a permit that verifies against
  the current state, and records the decision as digestible plain data.

## Endpoints

`GET /health`, `GET /demo`, `GET /bench`, `GET /fuzz`, `GET /snapshot`,
`POST /upload`, `POST /diagnose`, `POST /permit`, `POST /verify`,
`POST /restart`.

All bodies and responses are JSON. Validation failures return HTTP 400 with
`{"error": "validation", "detail": ...}`.

## Decision example

Baseline 40, events D1 = D2 = 120, recount D1 = 40, D2 not reviewed:

| decision | D1 | D2 |
| --- | --- | --- |
| `platform-hold` | closed | closed |
| `door-permit` | open | hold |

D2 remains `hold` under `door-permit` because its evidence is `unresolved`.
