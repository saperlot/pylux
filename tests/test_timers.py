import unittest

from pylux.protocol import NAMES
from pylux.timers import GROUPS, TIMERS, decode, encode, fmt, parse, slot_start


class SlotLayout(unittest.TestCase):
    """The offsets must land on the parameters the controller names for each layout."""

    def name(self, i):
        return NAMES["param"][i]

    def test_heating_layouts(self):
        self.assertTrue(self.name(slot_start(222, 3, False, 0, False)).startswith("ID_Einst_SuHkrW0_zeit_0_0"))
        self.assertTrue(self.name(slot_start(222, 3, False, 1, False)).startswith("ID_Einst_SuHkr25_zeit_0_0"))
        self.assertTrue(self.name(slot_start(222, 3, False, 2, False)).startswith("ID_Einst_SuHkrTG_zeit_0_0"))

    def test_hot_water_layouts(self):
        self.assertTrue(self.name(slot_start(405, 5, False, 0, False)).startswith("ID_Einst_SuBwWO_zeit_0_0"))
        self.assertTrue(self.name(slot_start(405, 5, False, 1, False)).startswith("ID_Einst_SuBw25_zeit_0_0"))
        self.assertTrue(self.name(slot_start(405, 5, False, 2, False)).startswith("ID_Einst_SuBwTG_zeit_0_0"))


class RoundTrip(unittest.TestCase):
    def test_encode_decode(self):
        for title, base, kan, packed, _mode in TIMERS:
            for typ in (0, 1, 2):
                groups = [[(3600 * (g + 1) + 60 * k, 3600 * (g + 2) + 60 * k) for k in range(kan)]
                          for g in range(len(GROUPS[typ]))]
                params = [0] * 1200
                for idx, value in encode(base, kan, packed, typ, False, groups).items():
                    params[idx] = value
                self.assertEqual(decode(params, base, kan, packed, typ, False), groups, (title, typ))

    def test_night_set_is_separate(self):
        a = encode(222, 3, False, 0, False, [[(0, 3600)] * 3])
        b = encode(222, 3, False, 0, True, [[(0, 3600)] * 3])
        self.assertFalse(set(a) & set(b))


class Times(unittest.TestCase):
    def test_parse_and_format(self):
        self.assertEqual(parse("06:30"), 6 * 3600 + 30 * 60)
        self.assertEqual(fmt(23 * 3600 + 59 * 60), "23:59")

    def test_parse_rejects_bad_input(self):
        for bad in ("24:00", "12:60", "abc", "12"):
            with self.assertRaises(ValueError):
                parse(bad)


if __name__ == "__main__":
    unittest.main()
