import unittest

from pylux.settings_model import SCHEMA, Setting


class SettingModel(unittest.TestCase):
    def numeric(self):
        return Setting({"panel": "t", "param": 1, "name": "x", "label": "x", "access": 2, "visi": "always", "kind": "num",
                        "min": 100, "max": 300, "step": 10, "factor": 10, "unit": "°C"}, [0] * 300)

    def test_numeric_parse(self):
        s = self.numeric()
        self.assertEqual(s.parse("21"), 210)
        self.assertEqual(s.parse("21,0"), 210)

    def test_numeric_range_and_step(self):
        s = self.numeric()
        for bad in ("9.9", "30.1", "abc", "20.5"):
            with self.assertRaises(ValueError, msg=bad):
                s.parse(bad)

    def test_enum_skips_empty_options_but_keeps_indexes(self):
        s = Setting({"panel": "t", "param": 1, "name": "x", "label": "x", "access": 2, "visi": "always", "kind": "enum",
                     "options": ["No", None, "Boiler"]}, [0] * 300)
        self.assertEqual(s.parse("Boiler"), 2)
        self.assertEqual(s.show(0), "No")
        with self.assertRaises(ValueError):
            s.parse("nothing")

    def test_whole_schema_loads(self):
        calc = [0] * 300
        loaded = [Setting(d, calc) for d in SCHEMA if not d.get("ambiguous")]
        self.assertGreater(len(loaded), 100)
        for s in loaded:
            self.assertIsInstance(s.show(0), str)


if __name__ == "__main__":
    unittest.main()
