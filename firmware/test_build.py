"""Offline regression checks for the M45PE16 application."""

import unittest

from build import BODY, DOCS, NAME, build, transform


class ReleaseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = (DOCS / "Autel-MS509-M45PE16-Stock.bin").read_bytes()
        cls.image = build(cls.stock)

    def test_release(self):
        self.assertEqual(len(self.image), 954 * 64)
        self.assertEqual(self.image[BODY:], self.stock[BODY:])
        self.assertEqual(self.image, (DOCS / NAME).read_bytes())

    def test_updater(self):
        stock = transform(self.stock[:BODY])
        app = transform(self.image[:BODY])
        self.assertEqual(app[0x970C:0x9908], stock[0x970C:0x9908])
        self.assertEqual(transform(app, True), self.image[:BODY])

    def test_unknown_base(self):
        with self.assertRaisesRegex(ValueError, "Unknown stock"):
            build(self.stock[:-1])


if __name__ == "__main__":
    unittest.main()
