"""Verifier-only cases from a separate, trusted copy of the grader."""
import unittest

from stats import trailing_mean


class TestAdditionalCases(unittest.TestCase):
    def test_negative_values_and_wider_window(self):
        self.assertEqual(trailing_mean([-6, 0, 3, 9], 3), [-6, -3, -1, 4])

    def test_window_wider_than_input(self):
        self.assertEqual(trailing_mean([2, 8, 5], 8), [2, 5, 5])
