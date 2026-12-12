"""Standard-library HTTP service for GateLen.

Routes (all JSON):

``GET  /health``            liveness plus built-in invariant checks
``GET  /demo``              documented jitter scenario, both decisions
``GET  /bench``             timing and order-invariance check
``GET  /fuzz``              randomised robustness check
``POST /upload``            validate + persist samples/events/reviews
``POST /diagnose``          per-door evidence reports (optionally after upload)
``POST /permit``            issue a permit, verify it, release door commands
``POST /verify``            re-verify a permit read back from storage
``POST /restart``           rebuild the ledger from its snapshot and re-check
``GET  /snapshot``          durable snapshot (ledger + digest)

Only Python 3.11 standard library is used.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from gatelen.baseline.service import resolve_baseline
from gatelen.diagnostics import bench, demo, fuzz, self_check
from gatelen.evidence.service import assess_all
from gatelen.permits.contracts import DECISIONS, DOOR_PERMIT, Permit, DoorAction
from gatelen.permits.service import issue, verify
from gatelen.release.service import release
from gatelen.util import ValidationError
from gatelen.workbench import DEFAULT_DOORS, Workbench

MAX_BODY = 4 * 1024 * 1024


class GateLenService:
    """Thread-safe holder of the single workbench instance."""

    def __init__(self, doors=DEFAULT_DOORS, baseline=None):
        self.lock = threading.RLock()
        self.doors = tuple(doors)
        self.baseline = resolve_baseline(baseline, self.doors)
        self.workbench = Workbench(doors=self.doors, baseline=self.baseline.as_dict())
        self.last_snapshot = None

    def _baseline_spec(self):
        return self.baseline.as_dict()

    def upload(self, payload):
        with self.lock:
            accepted, rejected = self.workbench.ingest(payload)
            state = self.workbench.state()
            return {
                "accepted": {kind: [record.as_record() for record in records]
                             for kind, records in accepted.items()},
                "rejected": rejected,
                "state_digest": Workbench.state_digest(state),
                "counts": state.counts(),
            }

    def diagnose(self, payload):
        with self.lock:
            rejected = []
            if payload:
                _accepted, rejected = self.workbench.ingest(payload)
            state = self.workbench.state()
            reports = assess_all(state, self.baseline, self.doors)
            return {
                "state_digest": Workbench.state_digest(state),
                "doors": {door: reports[door].as_dict() for door in self.doors},
                "rejected": rejected,
            }

    def permit(self, payload):
        payload = payload or {}
        decision = payload.get("decision", DOOR_PERMIT)
        if decision not in DECISIONS:
            raise ValidationError(f"unknown decision {decision!r}")
        with self.lock:
            rejected = []
            if payload.get("samples") or payload.get("events") or payload.get("reviews"):
                _accepted, rejected = self.workbench.ingest(payload)
            state = self.workbench.state()
            reports = assess_all(state, self.baseline, self.doors)
            permit = issue(state, reports, self.doors, decision)
            ok, reason = verify(permit, state, reports, self.doors)
            released = release(permit, state, reports, self.doors)
            return {
                "decision": decision,
                "doors": {door: permit.action_for(door) for door in self.doors},
                "permit": permit.as_dict(),
                "permit_valid": ok,
                "permit_reason": reason,
                "release": released.as_dict(),
                "rejected": rejected,
            }

    def verify(self, payload):
        permit = _permit_from_dict(payload.get("permit"))
        with self.lock:
            state = self.workbench.state()
            reports = assess_all(state, self.baseline, self.doors)
            ok, reason = verify(permit, state, reports, self.doors)
            return {
                "permit_id": permit.permit_id,
                "valid": ok,
                "reason": reason,
                "doors": {door: permit.action_for(door) for door in self.doors},
            }

    def restart(self, payload):
        """Persist, rebuild from the snapshot and prove the decision is stable."""
        with self.lock:
            snapshot = self.workbench.snapshot()
            self.last_snapshot = snapshot
            rebuilt = Workbench.from_snapshot(
                snapshot, doors=self.doors, baseline=self._baseline_spec()
            )
            fresh = rebuilt.execute({}, DOOR_PERMIT)
            current = self.workbench.execute({}, DOOR_PERMIT)
            self.workbench = rebuilt
            return {
                "snapshot": snapshot,
                "state_digest": snapshot["digest"],
                "same_digest": snapshot["digest"] == current["state_digest"],
                "same_permit": (fresh["permit"]["permit_id"]
                                == current["permit"]["permit_id"]),
                "doors": fresh["doors"],
            }

    def snapshot(self):
        with self.lock:
            snapshot = self.workbench.snapshot()
            self.last_snapshot = snapshot
            return snapshot


def _permit_from_dict(data):
    if not isinstance(data, dict):
        raise ValidationError("permit must be an object")
    try:
        actions = tuple(
            DoorAction(door=item["door"], action=item["action"]) for item in data["actions"]
        )
        return Permit(
            permit_id=data["permit_id"],
            decision=data["decision"],
            scope=tuple(data["scope"]),
            actions=actions,
            evidence_status=dict(data["evidence_status"]),
            state_digest=data["state_digest"],
            reviewed=tuple(data.get("reviewed", ())),
        )
    except (KeyError, TypeError) as exc:
        raise ValidationError(f"malformed permit: {exc}") from exc


_ROUTES = {
    "/health": ("GET", lambda svc, body: self_check()),
    "/demo": ("GET", lambda svc, body: demo()),
    "/bench": ("GET", lambda svc, body: bench()),
    "/fuzz": ("GET", lambda svc, body: fuzz()),
    "/snapshot": ("GET", lambda svc, body: svc.snapshot()),
    "/upload": ("POST", lambda svc, body: svc.upload(body)),
    "/diagnose": ("POST", lambda svc, body: svc.diagnose(body)),
    "/permit": ("POST", lambda svc, body: svc.permit(body)),
    "/verify": ("POST", lambda svc, body: svc.verify(body)),
    "/restart": ("POST", lambda svc, body: svc.restart(body)),
}


class Handler(BaseHTTPRequestHandler):
    service = None
    server_version = "GateLen/1.0"

    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        return

    def _send(self, status, payload):
        body = json.dumps(payload, sort_keys=True, indent=1).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0") or "0")
        except ValueError:
            raise ValidationError("invalid Content-Length")
        if length < 0 or length > MAX_BODY:
            raise ValidationError("request body too large")
        if not length:
            return {}
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError(f"invalid JSON body: {exc}") from exc

    def _dispatch(self, method):
        path = urlparse(self.path).path.rstrip("/") or "/"
        route = _ROUTES.get(path)
        if route is None:
            self._send(404, {"error": "not found", "path": path})
            return
        expected, handler = route
        if method != expected:
            self._send(405, {"error": "method not allowed", "allow": expected})
            return
        try:
            body = self._read_body() if method == "POST" else {}
            if body is None:
                body = {}
            self._send(200, handler(self.service, body))
        except ValidationError as exc:
            self._send(400, {"error": "validation", "detail": str(exc)})
        except Exception as exc:  # keep the service alive on unexpected input
            self._send(500, {"error": "internal", "detail": str(exc)})

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")


def make_server(host="127.0.0.1", port=8080, doors=DEFAULT_DOORS, baseline=None):
    service = GateLenService(doors=doors, baseline=baseline)
    handler = type("BoundHandler", (Handler,), {"service": service})
    return ThreadingHTTPServer((host, port), handler)


def serve(host="0.0.0.0", port=8080):
    server = make_server(host=host, port=port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
