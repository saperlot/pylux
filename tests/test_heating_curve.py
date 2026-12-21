import unittest

from pylux.heating_curve import ALL_CIRCUITS, curve
from pylux.protocol import NAMES


class Curve(unittest.TestCase):
    def test_foot_point(self):
        self.assertAlmostEqual(curve(20.5, 20.5, 31.0), 20.5)      # setpoint equals outdoor temperature at the foot point

    def test_end_point_is_exact_for_foot_point_20(self):
        self.assertAlmostEqual(curve(-20, 20.0, 31.0), 31.0)

    def test_end_point_differs_slightly_for_other_foot_points(self):
        self.assertAlmostEqual(curve(-20, 20.5, 31.0), 31.57, places=2)

    def test_matches_a_value_reported_by_a_real_controller(self):
        # end 31.0, foot 20.5, outdoor 2.5 degrees: the controller reported a return setpoint of 27.3
        self.assertAlmostEqual(curve(2.5, 20.5, 31.0), 27.33, places=2)

    def test_monotonic(self):
        values = [curve(ta, 20.5, 31.0) for ta in range(-20, 21)]
        self.assertEqual(values, sorted(values, reverse=True))


class Parameters(unittest.TestCase):
    def test_parameter_roles(self):
        for name, _mode, end, foot, low, fixed, *_ in ALL_CIRCUITS:
            names = [NAMES["param"][i] for i in (end, foot, low, fixed)]
            self.assertTrue(names[0].endswith(("HKE_akt", "E_akt")), (name, names))
            self.assertTrue("ANH" in names[1], (name, names))
            self.assertTrue("ABS" in names[2], (name, names))
            self.assertTrue(names[3].startswith("ID_Einst_HzFt"), (name, names))


if __name__ == "__main__":
    unittest.main()
