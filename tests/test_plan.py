# -*- coding: utf-8 -*-
"""Unit tests for plan.py pure functions (no API, no Pillow needed)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import plan  # noqa: E402


class ClipTest(unittest.TestCase):
    def test_short_unchanged(self):
        self.assertEqual(plan.clip("kısa metin"), "kısa metin")

    def test_long_clipped_at_word_boundary(self):
        s = "bir iki üç dört beş altı yedi sekiz dokuz on"
        out = plan.clip(s, "t")
        self.assertLessEqual(len(out.rstrip("…")), plan.LIMITS["t"])
        self.assertTrue(out.endswith("…"))


class SpokenTest(unittest.TestCase):
    def test_first_sentence_kept(self):
        self.assertEqual(
            plan.spoken("Bu ilk cümle biraz daha uzun. İkinci cümle de var."),
            "Bu ilk cümle biraz daha uzun.")

    def test_no_sentence_gets_period(self):
        out = plan.spoken("noktasız uzun bir metin " * 5)
        self.assertTrue(out.endswith("."))
        self.assertLessEqual(len(out), plan.LIMITS["n"] + 1)


class ParsePlanTest(unittest.TestCase):
    def test_plain_json(self):
        data = plan.parse_plan('{"k": "KONU"}')
        self.assertEqual(data["k"], "KONU")

    def test_markdown_fence_and_trailing_text(self):
        raw = '```json\n{"k": "X"}\n```\nBundan sonra açıklama gelir.'
        self.assertEqual(plan.parse_plan(raw)["k"], "X")

    def test_missing_colon_repaired(self):
        raw = '{"k", "DEGER", "f", []}'
        data = plan.parse_plan(raw)
        self.assertEqual(data["k"], "DEGER")

    def test_no_json_raises(self):
        with self.assertRaises(ValueError):
            plan.parse_plan("json yok burada")


class KaliteTest(unittest.TestCase):
    def _idea(self, **kw):
        base = {"t": "1 · Başlık", "h": "Başlık", "b1": "bir",
                "b2": "iki", "c": "etiket", "g": "1 / 7",
                "n": "kısa anlatım cümlesi burada"}
        base.update(kw)
        return base

    def test_valid_plan_passes(self):
        data = {"f": [self._idea() for _ in range(7)]}
        ok, why = plan.kalite(data)
        self.assertTrue(ok, why)

    def test_too_few_ideas_fails(self):
        ok, _ = plan.kalite({"f": [self._idea()]})
        self.assertFalse(ok)

    def test_ascii_only_fails(self):
        data = {"f": [self._idea(h="Baslik", b1="abc", b2="def",
                                 n="kisa anlatim cumlesi")
                      for _ in range(7)]}
        # b1/b2 ascii ama h'lerde Türkçe yok; n'de de yok -> reddedilmeli
        ok, why = plan.kalite(data)
        self.assertFalse(ok)


class FallbackTest(unittest.TestCase):
    def test_fallback_returns_complete_plan(self):
        data = plan.fallback("hızlı kilo verme", sure=60)
        self.assertTrue(data["k"])
        scenes = data["s"]
        # intro + en az 7 fikir sahnesi + tempo + recap
        self.assertGreaterEqual(len(scenes), 9)
        for scene in scenes:
            self.assertIn(scene["v"], plan.LAYOUTS + ("intro", "tempo", "recap"))
            self.assertTrue(scene["m"])


if __name__ == "__main__":
    unittest.main()
