import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from PIL import Image

from src import quality_review, visual_generator
from src.caption_generator import group_words_into_chunks
from src.config import AppConfig
from src.models import Scene, SceneAsset, WordTiming
from src.tts_generator import _restore_punctuation

CONFIG = SimpleNamespace(gemini_api_key="chave-de-teste", gemini_model="modelo")


class CaptionBreakTest(unittest.TestCase):
    def test_chunks_do_not_cross_sentences(self):
        words = [WordTiming(w, i, i + 0.5) for i, w in enumerate("queria ouvir Desceu apressado".split())]
        _restore_punctuation(words, "Queria ouvir. Desceu apressado.")
        chunks = group_words_into_chunks(words)
        self.assertEqual([w.word for w in chunks[0].words], ["queria", "ouvir."])


class RegenerationTest(unittest.TestCase):
    def test_rejected_image_is_generated_again(self):
        config = AppConfig.from_env(Path("nao-existe.env"))
        config.character_consistency = False
        config.image_review = True
        config.visual_shots_per_scene = 1
        seeds = []

        def fake_download(scene, path, config, **kwargs):
            seeds.append(kwargs["base_seed"])
            Image.new("RGB", (1080, 1920), "red").save(path)
            return SceneAsset(scene.index, path, "image", "pollinations")

        scene = Scene(1, "Zaqueu subiu.", "man in tree", "tree")
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(AppConfig, "resolve_visual_cascade", return_value=["pollinations"]), \
                mock.patch.object(visual_generator, "_download_pollinations_image", fake_download), \
                mock.patch.object(visual_generator, "review_image", side_effect=[(False, "duplicado"), (True, "")]):
            assets = visual_generator.generate_visuals([scene], Path(tmp), config)
        self.assertEqual(len(assets), 1)
        self.assertEqual(len(set(seeds)), 2)


class ReviewTest(unittest.TestCase):
    def check(self, **mocked):
        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "a.jpg"
            img.write_bytes(b"x")
            with mock.patch.object(quality_review, "_ask_gemini_json", **mocked):
                return quality_review.review_image(img, "cena", CONFIG)

    def test_rejected_approved_and_unavailable(self):
        self.assertEqual(self.check(return_value={"ok": False, "motivo": "duas cabeças"}), (False, "duas cabeças"))
        self.assertEqual(self.check(return_value={"ok": True}), (True, ""))
        self.assertIsNone(self.check(side_effect=RuntimeError("cota"))[0])

    def test_bad_narration_review_keeps_original(self):
        with mock.patch.object(quality_review, "_ask_gemini_json", return_value={"narrations": ["só uma"]}):
            self.assertEqual(quality_review.review_narrations(["a", "b"], "Lucas 19", "pt-BR", CONFIG), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
