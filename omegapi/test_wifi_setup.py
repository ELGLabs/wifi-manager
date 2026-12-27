# SPDX-License-Identifier: GPL-3.0-only
import io
import unittest
from unittest.mock import patch

import wifi_setup as setup


class TestSetup(unittest.TestCase):
    def parse(self, *argv):
        return setup.request(setup.parser().parse_args(list(argv)))

    def test_defaults(self):
        self.assertEqual(self.parse("list"), {"action": "list", "role": "station"})
        self.assertEqual(self.parse("-ap", "info"), {"action": "info", "role": "ap"})
        self.assertEqual(
            self.parse("priority", "-ssid", "Desk", "-move", "top")["move"], "top"
        )
        self.assertEqual(self.parse("-ap", "edit", "-channel", "11")["channel"], 11)
        self.assertTrue(self.parse("-ap", "edit", "-hidden", "1")["hidden"])
        self.assertFalse(self.parse("-ap", "edit", "-hidden", "0")["hidden"])
        self.assertEqual(
            self.parse("-ap", "edit", "-ip", "192.168.9.1"),
            {"action": "edit", "role": "ap", "address": "192.168.9.1"},
        )
        with self.assertRaises(ValueError):
            self.parse("edit", "-ssid", "Desk", "-ip", "192.168.9.1")
        for name in ("enable", "disable"):
            self.assertEqual(
                self.parse(name, "-ssid", "Café"),
                {"action": name, "role": "station", "ssid": "Café"},
            )
            with self.assertRaises(ValueError):
                self.parse(name)

    def test_legacy_and_hidden_input(self):
        form = self.parse(
            "add", "-ssid", "Office", "-encr", "psk2", "-password", "sample123"
        )
        with patch("sys.stdin", io.StringIO("sample123\n")):
            self.assertEqual(
                form, self.parse("add", "-ssid", "Office", "--password-stdin")
            )
        self.assertEqual(
            self.parse("-ssid", "Office", "-password", "sample123")["action"], "set"
        )
        self.assertEqual(
            self.parse("-b64", "info", "-ssid", "RGVzaw==")["ssid"], "Desk"
        )

    def test_fail_closed(self):
        with self.assertRaises(ValueError):
            self.parse("add", "-ssid", "Desk", "-encr", "wep")
        with self.assertRaises(ValueError):
            self.parse("remove")
        with self.assertRaises(ValueError):
            self.parse("priority", "-ssid", "Desk")

    def test_bssid_edit_keeps_saved_passphrase(self):
        with patch("getpass.getpass") as prompt:
            args = ("edit", "-ssid", "Office", "-bssid")
            change = self.parse(*args, "02:00:00:00:00:AF")
            self.assertEqual(
                change,
                dict(
                    action="edit",
                    role="station",
                    ssid="Office",
                    bssid="02:00:00:00:00:af",
                ),
            )
            self.assertIsNone(self.parse(*args, "auto")["bssid"])
            self.assertEqual(
                self.parse("-b64", "edit", "-ssid", "RGVzaw==", "-bssid", "YXV0bw==")[
                    "ssid"
                ],
                "Desk",
            )
            for invalid in ("03:00:00:00:00:ab", "00:00:00:00:00:00", "aa", " "):
                with self.assertRaises(ValueError):
                    self.parse(*args, invalid)
            with self.assertRaises(ValueError):
                self.parse("-ap", *args, "auto")
            prompt.assert_not_called()

    def test_prompt_and_no_leak(self):
        with (
            patch("builtins.input", side_effect=["2", "Desk"]),
            patch("getpass.getpass", return_value="sample-secret"),
            patch.object(setup, "manage", return_value={"success": True}) as backend,
            patch.object(setup, "reload_wifi") as reload,
            patch("sys.stdout", new_callable=io.StringIO) as output,
        ):
            self.assertEqual(setup.main([]), 0)
            self.assertIn("Onion Omega Wifi Setup", output.getvalue())
            self.assertNotIn("sample-secret", output.getvalue())
            self.assertEqual(backend.call_args.args[0]["ssid"], "Desk")
            reload.assert_called_once()

    def test_stage_and_json(self):
        with (
            patch.object(
                setup, "manage", return_value={"results": [], "success": True}
            ),
            patch.object(setup, "reload_wifi") as reload,
            patch("sys.stdout", new_callable=io.StringIO) as output,
        ):
            self.assertEqual(
                setup.main(["-j", "remove", "-ssid", "Desk", "--no-reload"]), 0
            )
            reload.assert_not_called()
            self.assertIn('"success": true', output.getvalue())


if __name__ == "__main__":
    unittest.main()
