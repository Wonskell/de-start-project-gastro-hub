import csv
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from gastrohub.source import generate_source_data


class SourceGenerationTests(unittest.TestCase):
    def test_generation_is_deterministic(self):
        with tempfile.TemporaryDirectory() as first_dir, tempfile.TemporaryDirectory() as second_dir:
            first = Path(first_dir)
            second = Path(second_dir)

            generate_source_data(first, seed=17)
            generate_source_data(second, seed=17)

            for filename in ("restaurants.csv", "products.csv", "order_lines.csv"):
                self.assertEqual(
                    (first / filename).read_bytes(),
                    (second / filename).read_bytes(),
                )

    def test_snapshot_contains_repeatable_quality_cases(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            counts = generate_source_data(output_dir, seed=17)

            with (output_dir / "order_lines.csv").open(
                encoding="utf-8", newline=""
            ) as source_file:
                rows = list(csv.DictReader(source_file))

            key_counts = Counter(row["order_line_id"] for row in rows)
            duplicate_extras = sum(count - 1 for count in key_counts.values() if count > 1)
            invalid_rows = [
                row
                for row in rows
                if int(row["quantity"]) <= 0 or float(row["unit_price"]) < 0
            ]

            self.assertEqual(counts["restaurants"], 3)
            self.assertEqual(counts["products"], 6)
            self.assertEqual(counts["source_order_lines"], 244)
            self.assertEqual(duplicate_extras, 3)
            self.assertEqual(len(invalid_rows), 1)


if __name__ == "__main__":
    unittest.main()
