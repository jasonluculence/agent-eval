import unittest
from semantic import rank


class Routing(unittest.TestCase):
    def test_order_and_ambiguity(self):
        for a,b in [(.8,.7),(.7,.7),(.45,.42),(.3,.12)]:
            self.assertEqual(rank({"x":a,"y":b}),rank({"y":b,"x":a}))
        self.assertEqual(rank({"a":.74,"b":.74})["route"],"review")
        self.assertEqual(rank({"a":.74,"b":.71})["route"],"review")
        self.assertEqual(rank({"a":.34,"b":.01})["route"],"review")
        self.assertEqual(rank({"a":.93,"b":.65})["route"],"a")

    def test_invalid(self):
        for scores in ({"only":1},{"a":.1,"b":float("nan")}):
            with self.assertRaises(ValueError):
                rank(scores)
