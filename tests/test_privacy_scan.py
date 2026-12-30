import unittest

from scripts.privacy_scan import scan_text


class PrivacyScanTests(unittest.TestCase):
    # Unsafe samples are assembled at run time so this file passes its own scan.
    def test_detects_private_data(self):
        samples = {
            "email": "someone" + "@" + "example.com",
            "URL host": "https:" + "//jira.example.com/x",
            "ticket key": "SHOP" + "-123",
            "access token": "ghp_" + "a" * 36,
            "assigned credential": "pass" + "word = 'hunter22'",
            "user folder path": "C:" + "\\Users\\someone",
            "private network address": "192.168" + ".1.20",
            "private key": "-----BEGIN " + "RSA PRIVATE KEY",
        }
        for kind, text in samples.items():
            with self.subTest(kind):
                self.assertIn(kind, [k for k, _ in scan_text(text)])

    def test_allows_safe_text(self):
        self.assertEqual(scan_text("UTF-8 at http://127.0.0.1:8765, noreply@github.com, Firefox 128"), [])


if __name__ == "__main__":
    unittest.main()
