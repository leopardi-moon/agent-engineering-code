import unittest

from stats import trailing_mean


class TestTrailingMean(unittest.TestCase):
    def test_example(self):
        self.assertEqual(trailing_mean([10, 20, 30, 40], 2),
                         [10, 15, 25, 35])

    def test_window_one_is_identity(self):
        self.assertEqual(trailing_mean([3, 1, 4], 1), [3, 1, 4])


if __name__ == "__main__":
    unittest.main()
