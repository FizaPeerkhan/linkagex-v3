import struct
import tempfile
import unittest
from pathlib import Path

try:
    from colab import linkagex_paper_figures as figures
except ImportError:
    try:
        import linkagex_paper_figures as figures
    except ImportError:
        figures = None


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(figures is None, "Figure dependencies are not installed")
class PaperFigureTests(unittest.TestCase):
    def test_frozen_report_parsing(self):
        results = figures.load_frozen_results(ROOT / "evaluation/EVALUATION_REPORT.md")
        self.assertEqual({key: len(value) for key, value in results.items()}, {
            "retrieval": 7,
            "campaign": 7,
            "paired": 9,
            "clustering": 2,
        })
        identifier = results["retrieval"][0]
        self.assertEqual(identifier["Strategy"], "identifier")
        self.assertEqual(
            figures._mean_interval(identifier["Precision@10 [95% CI]"]),
            (0.1258, 0.114, 0.1383),
        )
        cascade = next(row for row in results["retrieval"] if row["Strategy"] == "cascade_identifier_bm25")
        self.assertEqual(
            figures._mean_interval(cascade["Precision@10 [95% CI]"])[0],
            0.144,
        )
        self.assertEqual(
            figures._mean_interval(results["paired"][0]["Mean delta [query-bootstrap 95% CI]"])[0],
            0.0182,
        )
        self.assertEqual(float(results["clustering"][0]["Pairwise precision"]), 0.079)

    def test_generate_all_creates_valid_pngs(self):
        results = figures.load_frozen_results(ROOT / "evaluation/EVALUATION_REPORT.md")
        with tempfile.TemporaryDirectory() as directory:
            paths = figures.generate_all(results, directory)
            self.assertEqual(len(paths), 6)
            for path in paths.values():
                data = Path(path).read_bytes()
                self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertGreater(len(data), 1000)
                width, height = struct.unpack(">II", data[16:24])
                self.assertGreater(width, 500)
                self.assertGreater(height, 300)


if __name__ == "__main__":
    unittest.main()
