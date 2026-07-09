"""Regression tests for CTN quantity splitting."""
import unittest

from Packing.services.inner_box_calc_utils import (
    split_integer_quantity,
    wo_quantity_for_ctn_chunk,
)


class SplitIntegerQuantityTests(unittest.TestCase):
    def test_splits_with_remainder_on_last_chunk(self):
        parts = split_integer_quantity(71750, [20, 16])
        self.assertEqual(parts, [39861, 31889])
        self.assertEqual(sum(parts), 71750)

    def test_single_chunk_returns_full_total(self):
        self.assertEqual(split_integer_quantity(500, [10]), [500])

    def test_wo_quantity_for_ctn_chunk_last_takes_remainder(self):
        total = 71750
        remaining = total
        first = wo_quantity_for_ctn_chunk(total, 20, 36, remaining, False)
        remaining -= first
        second = wo_quantity_for_ctn_chunk(total, 16, 36, remaining, True)
        self.assertEqual(first + second, total)


if __name__ == '__main__':
    unittest.main()
