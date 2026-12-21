import struct
import unittest

from pylux.live_data import ENTRIES, fmt, is_visible, reported


def entry(**kw):
    base = {"section": "t", "label": "x", "calc": 0, "id": "X", "visi": "always"}
    base.update(kw)
    return base


class Formatting(unittest.TestCase):
    def test_temperature(self):
        self.assertEqual(fmt(entry(kind="num", factor=10, unit="°C"), [267]), "26.7 °C")

    def test_hours_with_precision(self):
        self.assertEqual(fmt(entry(kind="num", factor=3600, unit="h", prec=0), [30672667]), "8520 h")

    def test_on_off(self):
        self.assertEqual(fmt(entry(kind="onoff"), [1]), "On")
        self.assertEqual(fmt(entry(kind="onoff"), [0]), "Off")

    def test_duration(self):
        self.assertEqual(fmt(entry(kind="duration"), [3661]), "01:01:01")
        self.assertEqual(fmt(entry(kind="duration"), [-60]), "-00:01:00")

    def test_ip_is_signed_in_the_protocol(self):
        raw = struct.unpack(">i", bytes([192, 168, 1, 5]))[0]
        self.assertLess(raw, 0)
        self.assertEqual(fmt(entry(kind="ip"), [raw]), "192.168.1.5")

    def test_software_version_is_a_string_of_characters(self):
        calc = [ord(c) for c in "V1.86.0"] + [0]
        self.assertEqual(fmt(entry(kind="software"), calc), "V1.86.0")

    def test_average_run_per_start(self):
        self.assertEqual(fmt(entry(kind="average", pulses=1), [3600 * 10, 10]), "1:00 h")
        self.assertEqual(fmt(entry(kind="average", pulses=1), [100, 0]), "-")

    def test_values_beyond_the_reply_do_not_crash(self):
        self.assertEqual(fmt(entry(kind="num", factor=10, unit="°C", calc=500), [1, 2]), "0.0 °C")


class Visibility(unittest.TestCase):
    def test_rules(self):
        self.assertTrue(is_visible(entry(visi="always"), []))
        self.assertFalse(is_visible(entry(visi="never"), [], include_hidden=True))
        self.assertTrue(is_visible(entry(visi=1), [0, 1]))
        self.assertFalse(is_visible(entry(visi=0), [0, 1]))
        self.assertTrue(is_visible(entry(visi=0), [0, 1], include_hidden=True))
        self.assertFalse(is_visible(entry(visi=5), [0, 1]))

    def test_reported(self):
        self.assertTrue(reported(entry(calc=1), [0, 0]))
        self.assertFalse(reported(entry(calc=2), [0, 0]))


class Data(unittest.TestCase):
    def test_every_entry_has_a_known_kind(self):
        kinds = {"num", "onoff", "duration", "raw", "code", "software", "state", "hex", "ip", "average"}
        for e in ENTRIES:
            self.assertIn(e["kind"], kinds, e)


if __name__ == "__main__":
    unittest.main()
