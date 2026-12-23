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

    def test_paper_width_and_minimum_font_size(self):
        results = figures.load_frozen_results(ROOT / "evaluation/EVALUATION_REPORT.md")
        captured = {}
        original_save = figures._save

        def capture(fig, output_path):
            captured[Path(output_path).name] = fig
            return Path(output_path)

        figures._save = capture
        try:
            with tempfile.TemporaryDirectory() as directory:
                figures.generate_all(results, directory)
        finally:
            figures._save = original_save

        self.assertEqual(len(captured), 6)
        for name, fig in captured.items():
            self.assertEqual(fig.get_size_inches()[0], figures.PAPER_WIDTH_IN, name)
            for text in fig.findobj(match=lambda artist: artist.__class__.__name__ == "Text"):
                if text.get_visible() and text.get_text().strip():
                    self.assertGreaterEqual(
                        text.get_fontsize(),
                        figures.BODY_FONT_SIZE,
                        (name, text.get_text()),
                    )
            figures.plt.close(fig)

    def test_main_and_supplementary_captions(self):
        readme = (ROOT / "figures/README.md").read_text(encoding="utf-8")
        notebook = (ROOT / "colab/LinkageX_Paper_Diagrams.ipynb").read_text(encoding="utf-8")
        self.assertIn("## Main paper", readme)
        self.assertIn("## Supplementary", readme)
        self.assertIn("highest mean Precision@10", readme)
        self.assertIn("confidence intervals excluding zero under both", readme)
        for filename in ("figure_05_clustering.png", "figure_06_unjudged.png"):
            line = next(line for line in readme.splitlines() if filename in line)
            self.assertIn("Supplementary", line)
        self.assertIn("Supplementary Figure 5", notebook)
        self.assertIn("Supplementary Figure 6", notebook)
        self.assertIn("highest mean Precision@10", notebook)
        self.assertIn("confidence intervals excluding zero under both", notebook)


if __name__ == "__main__":
    unittest.main()
