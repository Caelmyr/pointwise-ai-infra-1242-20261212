"""Deterministic, order-invariant ledger.

Records are folded so that the resulting state depends only on the *multiset*
of accepted records, never on arrival order:

* **identified** records (``sample_id`` / ``event_id`` / ``review_id``) collapse
  to one entry per ``(door, id)`` keeping the largest value, so a retried upload
  is idempotent;
* **anonymous** records are kept as a multiset keyed by ``(door, value)`` with a
  multiplicity, so genuine repeated readings survive and a replayed snapshot
  reproduces exactly the same counts.

The fold is commutative, associative and idempotent.  Emission is always sorted,
so the ledger state, its digest and any permit derived from it are identical
under every upload order and after a restart.
"""

from gatelen.ledger.contracts import LedgerState
from gatelen.util import digest

_KINDS = ("samples", "events", "reviews")
_FIELDS = {"samples": "sample_id", "events": "event_id", "reviews": "review_id"}


class _Kind:
    """Per-kind fold state: identified values plus an anonymous multiset."""

    __slots__ = ("identified", "anonymous")

    def __init__(self):
        self.identified = {}  # (door, id) -> value
        self.anonymous = {}   # (door, value) -> count

    def add(self, door, ident, value):
        if ident:
            current = self.identified.get((door, ident))
            if current is None or value > current:
                self.identified[(door, ident)] = value
        else:
            key = (door, value)
            self.anonymous[key] = self.anonymous.get(key, 0) + 1

    def triples(self):
        out = [(door, ident, value) for (door, ident), value in self.identified.items()]
        for (door, value), count in self.anonymous.items():
            out.extend((door, "", value) for _ in range(count))
        out.sort()
        return tuple(out)


class Ledger:
    """Mutable accumulator that can be rebuilt from its own snapshot."""

    def __init__(self, doors):
        self.doors = tuple(doors)
        self._kinds = {kind: _Kind() for kind in _KINDS}

    def apply(self, accepted):
        """Apply an ``intake.normalize`` result to the ledger."""
        for kind in _KINDS:
            field = _FIELDS[kind]
            state = self._kinds[kind]
            for record in accepted.get(kind, ()):
                state.add(record.door, getattr(record, field), record.value)
        return self

    def state(self):
        return LedgerState(
            samples=self._kinds["samples"].triples(),
            events=self._kinds["events"].triples(),
            reviews=self._kinds["reviews"].triples(),
        )

    def snapshot(self):
        """Persistable snapshot: plain data plus a digest of that data."""
        data = self.state().as_dict()
        return {"ledger": data, "digest": digest(data)}

    @classmethod
    def from_snapshot(cls, snapshot, doors):
        """Rebuild a ledger from a snapshot, verifying its digest first."""
        if not isinstance(snapshot, dict) or "ledger" not in snapshot:
            raise ValueError("snapshot must be an object with a 'ledger' field")
        data = snapshot["ledger"]
        if digest(data) != snapshot.get("digest"):
            raise ValueError("snapshot digest mismatch")
        ledger = cls(doors)
        for kind in _KINDS:
            field = _FIELDS[kind]
            state = ledger._kinds[kind]
            for record in data.get(kind, ()):
                if not isinstance(record, dict) or "door" not in record or "value" not in record:
                    raise ValueError(f"malformed {kind} record in snapshot")
                state.add(record["door"], record.get(field, "") or "", record["value"])
        return ledger
