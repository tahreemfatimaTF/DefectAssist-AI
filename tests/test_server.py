import http.client
import json
import threading
import unittest
from unittest.mock import patch

from defectassist import ollama
from defectassist.server import make_server
from tests.test_core import NOTES, RAW


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(0)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        self.addCleanup(connection.close)
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        return response, response.read()

    def post(self, value):
        return self.request("POST", "/api/report", json.dumps(value), {"Content-Type": "application/json"})

    def test_pages_and_samples(self):
        for path in ("/", "/app.js", "/style.css", "/api/samples"):
            response, body = self.request("GET", path)
            self.assertEqual(response.status, 200)
            self.assertTrue(body)
        self.assertEqual(self.request("GET", "/../README.md")[0].status, 404)

    def test_report(self):
        with patch.object(ollama, "chat_json", return_value=(RAW, {"model": "fake", "seconds": 0})):
            response, body = self.post({"notes": NOTES})
        data = json.loads(body)
        self.assertEqual(response.status, 200)
        self.assertIn("## Steps to reproduce", data["markdown"])

    def test_errors(self):
        self.assertEqual(self.post({"notes": "hi"})[0].status, 400)
        self.assertEqual(self.post([1])[0].status, 400)
        self.assertEqual(self.request("POST", "/api/report", "a=b")[0].status, 415)
        self.assertEqual(self.request("GET", "/", headers={"Host": "attacker.example"})[0].status, 403)
        with patch.object(ollama, "chat_json", side_effect=ollama.ModelError("offline")):
            self.assertEqual(self.post({"notes": NOTES})[0].status, 502)


if __name__ == "__main__":
    unittest.main()
