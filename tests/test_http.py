import json
import threading
import unittest
import urllib.error
import urllib.request

from gatelen.diagnostics import demo_payload
from gatelen.server import make_server
from tests.support import jitter_payload


class HTTPTestCase(unittest.TestCase):
    def setUp(self):
        self.server = make_server(port=0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def call(self, path, body=None, method=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        verb = method or ("POST" if data is not None else "GET")
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method=verb,
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())


class TestHTTP(HTTPTestCase):
    def test_health(self):
        status, body = self.call("/health")
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])

    def test_demo_endpoint(self):
        status, body = self.call("/demo")
        self.assertEqual(status, 200)
        self.assertEqual(body["door_permit"], {"D1": "open", "D2": "hold"})
        self.assertEqual(body["platform_hold"], ["closed", "closed"])

    def test_upload_then_diagnose(self):
        status, body = self.call("/upload", demo_payload())
        self.assertEqual(status, 200)
        self.assertEqual(body["counts"]["events"], 2)
        self.assertEqual(body["rejected"], [])
        status, diag = self.call("/diagnose", {})
        self.assertEqual(status, 200)
        self.assertEqual(diag["doors"]["D1"]["status"], "falsified")
        self.assertEqual(diag["doors"]["D2"]["status"], "unresolved")

    def test_permit_and_release(self):
        self.call("/upload", jitter_payload())
        status, body = self.call("/permit", {"decision": "door-permit"})
        self.assertEqual(status, 200)
        self.assertEqual(body["doors"], {"D1": "open", "D2": "hold"})
        self.assertTrue(body["permit_valid"])
        self.assertEqual(body["release"]["actions"], {"D1": "open", "D2": "hold"})

    def test_platform_hold_endpoint(self):
        self.call("/upload", jitter_payload())
        status, body = self.call("/permit", {"decision": "platform-hold"})
        self.assertEqual(status, 200)
        self.assertEqual(body["doors"], {"D1": "closed", "D2": "closed"})
        self.assertEqual(body["release"]["actions"], {"D1": "closed", "D2": "closed"})

    def test_permit_then_verify_round_trip(self):
        self.call("/upload", jitter_payload())
        _, body = self.call("/permit", {"decision": "door-permit"})
        status, verified = self.call("/verify", {"permit": body["permit"]})
        self.assertEqual(status, 200)
        self.assertTrue(verified["valid"])

    def test_verify_tampered_permit(self):
        self.call("/upload", jitter_payload())
        _, body = self.call("/permit", {"decision": "door-permit"})
        permit = body["permit"]
        permit["state_digest"] = "0" * 64
        status, verified = self.call("/verify", {"permit": permit})
        self.assertEqual(status, 200)
        self.assertFalse(verified["valid"])

    def test_restart_is_stable(self):
        self.call("/upload", jitter_payload())
        status, body = self.call("/restart", {})
        self.assertEqual(status, 200)
        self.assertTrue(body["same_digest"])
        self.assertTrue(body["same_permit"])
        self.assertEqual(body["doors"]["D1"]["action"], "open")
        self.assertEqual(body["doors"]["D2"]["action"], "hold")

    def test_snapshot(self):
        status, body = self.call("/snapshot")
        self.assertEqual(status, 200)
        self.assertIn("ledger", body)
        self.assertIn("digest", body)

    def test_invalid_json(self):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/upload",
            data=b"{not json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urllib.request.urlopen(request, timeout=10)
            self.fail("expected HTTP error")
        except urllib.error.HTTPError as error:
            self.assertEqual(error.code, 400)
            payload = json.loads(error.read())
            self.assertEqual(payload["error"], "validation")

    def test_unknown_decision_is_rejected(self):
        status, body = self.call("/permit", {"decision": "yolo"})
        self.assertEqual(status, 400)

    def test_unknown_route(self):
        status, _body = self.call("/nope")
        self.assertEqual(status, 404)

    def test_method_not_allowed(self):
        status, _body = self.call("/upload")
        self.assertEqual(status, 405)

    def test_bench_and_fuzz_endpoints(self):
        status, body = self.call("/bench")
        self.assertEqual(status, 200)
        self.assertTrue(body["order_invariant"])
        status, body = self.call("/fuzz")
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])


if __name__ == "__main__":
    unittest.main()
