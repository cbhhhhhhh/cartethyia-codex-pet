"""Art compiler regressions. Run with the Pillow, NumPy and OpenCV authoring environment."""

from pathlib import Path
import sys
import tempfile
import unittest

try:
    import numpy as np
    from PIL import Image

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import painted_cels
except ImportError:
    painted_cels = None


@unittest.skipUnless(painted_cels is not None, "art authoring dependencies")
class PaintedCelTests(unittest.TestCase):
    def test_translucent_paper_is_clear_while_enclosed_white_costume_remains(self):
        pixels = np.zeros((110, 124, 4), dtype=np.uint8)
        pixels[7:96, 6:117] = (235, 234, 230, 123)
        pixels[13:82, 44:80] = (40, 36, 58, 254)
        pixels[40:73, 48:75] = (249, 248, 245, 241)
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "test.png"
            Image.fromarray(pixels).save(path)
            actual = painted_cels.matte(path)
        self.assertEqual(int(actual[21, 24, 3]), 0)
        self.assertEqual(int(actual[75, 63, 3]), 255)
        self.assertGreater(int(actual[53, 60, 3]), 235)
        self.assertEqual(actual[53, 60, :3].tolist(), [249, 248, 245])

    def test_publishing_over_a_legacy_hard_link_keeps_the_old_atlas(self):
        import os
        import runpy

        compiler = runpy.run_path(
            str(Path(__file__).resolve().parents[1] / "scripts/compile-motion031.py")
        )
        with tempfile.TemporaryDirectory() as scratch:
            directory = Path(scratch)
            old = directory / "legacy.webp"
            dest = directory / "shipped.webp"
            painting = directory / "new.webp"
            old.write_bytes(b"old 24-frame atlas")
            os.link(old, dest)
            painting.write_bytes(b"retimed atlas")
            compiler["replace_asset"](painting, dest)
            self.assertEqual(old.read_bytes(), b"old 24-frame atlas")
            self.assertEqual(dest.read_bytes(), painting.read_bytes())
            self.assertFalse(old.samefile(dest))

    def test_tall_detached_prop_stays_with_actor(self):
        band = np.zeros((100, 500), dtype=bool)
        for i in range(5):
            x = i * 100 + 18
            band[17:88, x : x + 39] = True
        band[23:88, 66:86] = True
        cuts = painted_cels.bounds_of_row(band, 5, 4)
        self.assertEqual(len(cuts), 6)
        self.assertGreater(cuts[1], 86)
        self.assertLess(cuts[1], 118)


if __name__ == "__main__":
    unittest.main()
