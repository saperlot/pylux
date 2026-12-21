import os
import tempfile
import unittest

from pylux.cli import start_mock
from pylux.protocol import Lux, cname, pname


class AgainstMock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
        cls.tmp.write("2=500\n29=1\n")
        cls.tmp.close()
        cls.srv = start_mock(backup=cls.tmp.name, port=0, background=True)
        cls.port = cls.srv.getsockname()[1]

    @classmethod
    def tearDownClass(cls):
        cls.srv.close()
        os.unlink(cls.tmp.name)

    def test_read_parameters_replays_the_backup(self):
        lux = Lux("127.0.0.1", self.port)
        params = lux.parameters()
        lux.close()
        self.assertEqual((params[2], params[29]), (500, 1))
        self.assertEqual(len(params), 1123)

    def test_store_is_visible_to_the_next_connection(self):
        lux = Lux("127.0.0.1", self.port)
        lux.store(48, 10)
        lux.close()
        lux = Lux("127.0.0.1", self.port)
        self.assertEqual(lux.parameters()[48], 10)
        lux.close()

    def test_calculated_and_visibility(self):
        lux = Lux("127.0.0.1", self.port)
        status, calc = lux.calculated()
        visi = lux.visibility()
        lux.close()
        self.assertEqual(status, 0)
        self.assertGreater(len(calc), 200)
        self.assertGreater(len(visi), 300)


class Names(unittest.TestCase):
    def test_known_indexes(self):
        self.assertEqual(pname(29), "ID_Einst_Sprache_akt")
        self.assertEqual(cname(10), "ID_WEB_Temperatur_TVL")           # calculated values start at index 10
        self.assertEqual(pname(100000), "?")


if __name__ == "__main__":
    unittest.main()
