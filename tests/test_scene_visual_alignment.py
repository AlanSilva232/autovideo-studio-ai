"""Testes sem rede para fidelidade visual entre narração e imagem (scene_subjects, scene_action, must_not_show, 2 personagens)."""
from __future__ import annotations

import base64
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from typing import Any
from unittest import mock

from PIL import Image

import src.script_generator as sg
from src.config import AppConfig
from src.models import Scene, VideoScript
from src.pipeline import load_script_json, script_to_dict
from src.script_generator import (
    SceneValidationError,
    _parse_script,
    generate_demo_script,
    generate_script,
    validate_scene_visuals,
)
from src.styles import get_visual_style
from src.video_adapter import _parse_translated_script, translate_script_for_language
from src.visual_generator import _build_fooocus_image_prompts, generate_visuals
from src.visual_shots import expand_scene_to_shots


def _make_fake_jpeg_b64(color: tuple[int, int, int] = (140, 100, 60)) -> str:
    buf = BytesIO()
    Image.new("RGB", (180, 320), color=color).save(buf, format="JPEG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _write_jpg(path: Path, color: tuple[int, int, int] = (140, 100, 60)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (180, 320), color=color).save(path, format="JPEG")


class SceneVisualValidationTest(unittest.TestCase):
    def test_rejects_scene_when_narration_mentions_king_missing_from_scene_subjects(self) -> None:
        scene = Scene(
            index=3,
            narration="No silêncio do salão, o rei estendeu o cetro de ouro em direção a Ester.",
            image_prompt="Esther standing alone in palace",
            stock_query="palace",
            has_protagonist=True,
            key_visual="golden scepter extended toward Esther",
            scene_subjects=["Queen Esther kneeling in cream silk gown"],  # FALTOU O REI!
            scene_action="Extending the golden scepter toward kneeling Queen Esther",
            scene_setting="grand Persian throne hall, marble columns",
            must_not_show=["Esther alone staring at camera"],
        )
        with self.assertRaises(SceneValidationError) as ctx:
            validate_scene_visuals(scene)
        self.assertIn("rei", str(ctx.exception).lower())

        # Com o rei presente em scene_subjects (em inglês: King Ahasuerus), passa!
        scene_ok = Scene(
            index=3,
            narration=scene.narration,
            image_prompt="King Ahasuerus extending golden scepter toward kneeling Queen Esther",
            stock_query="palace",
            has_protagonist=True,
            key_visual="golden scepter extended toward Esther",
            scene_subjects=[
                "King Ahasuerus seated on golden Persian throne in purple royal robes",
                "Queen Esther kneeling before him in cream embroidered silk gown",
            ],
            scene_action="King Ahasuerus extending his golden scepter forward toward kneeling Queen Esther",
            scene_setting="grand Persian throne hall, tall marble columns, warm golden light",
            must_not_show=["Esther holding a torch", "Esther alone staring at camera"],
        )
        validate_scene_visuals(scene_ok)

    def test_rejects_empty_generic_or_verbless_scene_action(self) -> None:
        base_kwargs = dict(
            index=2,
            narration="Ester entrou no salão diante do trono.",
            image_prompt="Esther entering hall",
            stock_query="throne hall",
            has_protagonist=True,
            key_visual="golden Persian throne",
            scene_subjects=["Queen Esther walking toward golden Persian throne"],
        )
        for bad_action in (
            "",
            "cena emocionante",
            "momento de tensão",
            "dramatic moment in the palace",
            "Esther looking at camera in the palace",
            "Queen Esther and the golden Persian throne",  # sem verbo de ação!
        ):
            with self.assertRaises(SceneValidationError, msg=f"Deveria rejeitar scene_action={bad_action!r}"):
                validate_scene_visuals(Scene(scene_action=bad_action, **base_kwargs))

    def test_rejects_when_key_visual_absent_from_action_and_subjects(self) -> None:
        scene = Scene(
            index=2,
            narration="Noé ergueu as vigas da arca sob o sol quente.",
            image_prompt="Noah hammering wood",
            stock_query="carpenter",
            has_protagonist=True,
            key_visual="colossal wooden ark towering in dry valley",
            scene_subjects=["60-year-old bearded Noah in coarse linen tunic"],
            scene_action="Noah hammering a small wooden board on the ground",
            scene_setting="ancient rocky hillside",
        )
        with self.assertRaises(SceneValidationError):
            validate_scene_visuals(scene)

    def test_generate_script_retries_once_on_same_provider_on_scene_validation_error(self) -> None:
        cfg = AppConfig.from_env(env_path=Path("/nonexistent/.env"))
        cfg.llm_provider = "auto"
        cfg.gemini_api_key = "fake-gemini"
        cfg.cloudflare_api_token = "fake-cf"
        cfg.groq_api_key = ""

        valid_script = generate_demo_script("Benaia", style_key="3d")
        gemini_calls = {"n": 0}
        cf_calls = {"n": 0}
        captured_feedback: list[str] = []

        def fake_gemini(*args, **kwargs):
            gemini_calls["n"] += 1
            captured_feedback.append(str(kwargs.get("retry_feedback", "")))
            if gemini_calls["n"] == 1:
                raise SceneValidationError("Cena 3: falta o rei em scene_subjects")
            return valid_script, "gemini (retry-ok)"

        def fake_cf(*args, **kwargs):
            cf_calls["n"] += 1
            return valid_script, "cloudflare"

        with (
            mock.patch.object(sg, "_generate_with_gemini", side_effect=fake_gemini),
            mock.patch.object(sg, "_generate_with_cloudflare_llm", side_effect=fake_cf),
        ):
            _out, provider = generate_script("Ester", cfg)
        self.assertEqual(provider, "gemini (retry-ok)")
        self.assertEqual(gemini_calls["n"], 2)
        self.assertEqual(cf_calls["n"], 0)
        self.assertEqual(captured_feedback[0], "")
        self.assertIn("falta o rei", captured_feedback[1])

    def test_accepts_portuguese_to_english_name_and_protagonist_anchor_description(self) -> None:
        anchor = (
            "50-year-old ancient Christian bishop with kind wrinkled face and short graying "
            "white beard in crimson wool bishop robes"
        )
        protag_names = sg._extract_protagonist_names("Sao nicolau", "A História de São Nicolau", anchor)

        # Caso 1: narração PT cita 'Nicolau', scene_subjects EN usa 'Bishop Nicholas'
        scene_en_name = Scene(
            index=1,
            narration="Nicolau caminhava escondido na madrugada levando sacos de ouro.",
            image_prompt="Bishop Nicholas carrying gold pouches at night",
            stock_query="ancient night street",
            has_protagonist=True,
            key_visual="small leather pouches of gold coins",
            scene_subjects=[
                "40-year-old Bishop Nicholas with long white beard, worn brown woolen cloak, carrying leather pouches of gold coins",
                "poor family inside humble house",
            ],
            scene_action="Bishop Nicholas carrying small leather pouches of gold coins along a dark alley toward a humble house",
            scene_setting="quiet ancient Myra street at night",
        )
        validate_scene_visuals(scene_en_name, known_characters={"nicolau"}, character_anchor=anchor, protagonist_names=protag_names)

        # Caso 2: narração PT cita 'Nicolau', scene_subjects usa a descrição visual do character_anchor
        scene_anchor_only = Scene(
            index=3,
            narration="Em silêncio, Nicolau deixou o saco de ouro cair pela janela.",
            image_prompt="Ancient bishop dropping gold pouch through wooden window",
            stock_query="wooden window night",
            has_protagonist=True,
            key_visual="pouch of gold coins falling through wooden window",
            scene_subjects=[
                anchor,
                "small wooden window frame of a humble ancient house with a pouch of gold coins",
            ],
            scene_action="The ancient Christian bishop gently dropping a pouch of gold coins through the small wooden window",
            scene_setting="humble ancient Myra house at midnight",
        )
        validate_scene_visuals(scene_anchor_only, known_characters={"nicolau"}, character_anchor=anchor, protagonist_names=protag_names)

        # Caso 3: se um SEGUNDO personagem (ex.: 'rei') é citado e falta em scene_subjects, ainda rejeita!
        scene_missing_king = Scene(
            index=4,
            narration="O rei ordenou a prisão de Nicolau naquela mesma noite.",
            image_prompt="Ancient bishop walking in hall",
            stock_query="palace hall",
            has_protagonist=True,
            key_visual="iron chains on wooden table",
            scene_subjects=[anchor, "iron chains on wooden table"],
            scene_action="The ancient Christian bishop gripping iron chains on the table",
            scene_setting="dim ancient hall",
        )
        with self.assertRaises(SceneValidationError):
            validate_scene_visuals(scene_missing_king, known_characters={"nicolau"}, character_anchor=anchor, protagonist_names=protag_names)

    def test_translation_validates_scenes_but_demo_mode_is_not_blocked(self) -> None:
        src = VideoScript(
            topic="Rainha Ester diante do rei Assuero",
            title="A Coragem de Ester",
            description="Ester entra no salão do trono.",
            hashtags=["#biblia"],
            visual_style="3d",
            hook_formula="Decisão Impensável",
            opening_hook="Ela entrou no salão sem ser chamada.",
            scenes=[
                Scene(
                    index=1,
                    narration="Ela entrou no salão sem ser chamada. O rei estendeu o cetro de ouro.",
                    image_prompt="Esther before throne",
                    stock_query="throne",
                    has_protagonist=True,
                    key_visual="golden royal scepter extended toward Esther",
                    scene_subjects=["Queen Esther kneeling in cream gown"],  # falta o rei!
                    scene_action="Extending the golden scepter toward kneeling Queen Esther",
                    scene_setting="Persian throne hall",
                )
            ],
        )
        cfg = AppConfig.from_env(env_path=Path("/nonexistent/.env"))
        cfg.language = "en-US"

        bad_trans = {
            "title": "Esther's Courage",
            "scenes": [
                {
                    "index": 1,
                    "narration": "She entered the hall without being summoned. The king extended his golden scepter toward Esther.",
                }
            ],
        }
        with self.assertRaises(SceneValidationError):
            _parse_translated_script(src, bad_trans, cfg)

        # Modo demo/offline não é bloqueado
        demo_out, llm = translate_script_for_language(src, cfg, demo=True)
        self.assertEqual(llm, "demo-translate")
        self.assertEqual(len(demo_out.scenes), 1)

    def test_demo_script_passes_scene_validation_and_roundtrips_script_json(self) -> None:
        demo = generate_demo_script("Benaia", style_key="3d")
        for idx, sc in enumerate(demo.scenes, start=1):
            is_closing = idx == len(demo.scenes) and not sc.has_protagonist
            validate_scene_visuals(sc, is_closing_scene=is_closing)

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "script.json"
            p.write_text(json.dumps(script_to_dict(demo, "3d"), ensure_ascii=False), encoding="utf-8")
            loaded = load_script_json(p)
            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertEqual(loaded.scenes[0].scene_subjects, demo.scenes[0].scene_subjects)
            self.assertEqual(loaded.scenes[0].scene_action, demo.scenes[0].scene_action)
            self.assertEqual(loaded.scenes[0].scene_setting, demo.scenes[0].scene_setting)
            self.assertEqual(loaded.scenes[0].must_not_show, demo.scenes[0].must_not_show)


class TwoCharacterPromptAndShotsTest(unittest.TestCase):
    def _make_esther_scene(self) -> Scene:
        return Scene(
            index=4,
            narration="No silêncio do salão, o rei estendeu o cetro de ouro em direção a Ester.",
            image_prompt="King Ahasuerus extending golden scepter toward Queen Esther",
            stock_query="persian throne hall",
            has_protagonist=True,
            key_visual="golden royal scepter extended toward Esther",
            scene_subjects=[
                "King Ahasuerus seated on golden Persian throne wearing purple royal robes and crown",
                "Queen Esther kneeling before him wearing embroidered cream silk gown",
            ],
            scene_action="King Ahasuerus extending his golden scepter forward toward kneeling Queen Esther",
            scene_setting="grand Persian throne hall, tall marble columns, warm golden sunbeams",
            must_not_show=["Esther holding a torch", "Esther alone staring at camera", "modern clothes"],
        )

    def test_two_character_prompt_has_clip_order_both_subjects_and_must_not_show_in_negative(self) -> None:
        anchor = "25-year-old Queen Esther with long dark wavy hair wearing embroidered cream silk gown"
        scene = self._make_esther_scene()
        shots = expand_scene_to_shots(scene, shots_per_scene=2, character_anchor=anchor)
        self.assertEqual(len(shots), 2)

        for shot in shots:
            # 1) scene_action primeiro no prompt (posição 0!)
            self.assertTrue(shot.image_prompt.startswith(scene.scene_action))
            # 2) Os dois personagens no mesmo quadro
            self.assertIn("King Ahasuerus", shot.image_prompt)
            self.assertIn("Queen Esther", shot.image_prompt)
            self.assertIn("same frame", shot.image_prompt.lower())
            # 3) Cenário presente
            self.assertIn("grand Persian throne hall", shot.image_prompt)
            # Ordem CLIP: scene_action antes de scene_subjects, que vem antes de scene_setting
            self.assertLess(
                shot.image_prompt.index("extending his golden scepter"),
                shot.image_prompt.index("both subjects clearly visible"),
            )
            self.assertLess(
                shot.image_prompt.index("both subjects clearly visible"),
                shot.image_prompt.index("grand Persian throne hall"),
            )
            # must_not_show + anti-olhar-para-câmera no negative_prompt do shot
            self.assertIn("Esther holding a torch", shot.negative_prompt)
            self.assertIn("Esther alone staring at camera", shot.negative_prompt)
            self.assertIn("looking at camera", shot.negative_prompt)

        # Shot 1 e Shot 2 compartilham ação e personagens, mudando só o enquadramento!
        self.assertIn("Wide establishing shot", shots[0].image_prompt)
        self.assertIn("medium close-up", shots[1].image_prompt)
        self.assertIn("hands and facial expression of whoever executes the action", shots[1].image_prompt)
        self.assertEqual(shots[0].scene_action, shots[1].scene_action)
        self.assertEqual(shots[0].scene_subjects, shots[1].scene_subjects)

    def test_has_protagonist_false_never_forces_protagonist_in_prompt(self) -> None:
        anchor = "25-year-old Queen Esther in embroidered cream silk gown"
        scene = Scene(
            index=2,
            narration="O rei Assuero ergueu o decreto real diante dos nobres persas.",
            image_prompt="King Ahasuerus raising royal decree",
            stock_query="persian palace",
            has_protagonist=False,
            key_visual="sealed royal parchment decree in king's hand",
            scene_subjects=["King Ahasuerus on golden throne raising a sealed royal parchment decree"],
            scene_action="King Ahasuerus raising a sealed royal parchment decree before Persian nobles",
            scene_setting="dimly lit ancient Persian council chamber",
            must_not_show=["Queen Esther", "modern paper"],
        )
        shots = expand_scene_to_shots(scene, shots_per_scene=2, character_anchor=anchor)
        for shot in shots:
            self.assertNotIn("25-year-old Queen Esther", shot.image_prompt)
            self.assertNotIn("cream silk gown", shot.image_prompt)
            self.assertIn("King Ahasuerus raising a sealed royal parchment decree", shot.image_prompt)
            self.assertIn("Queen Esther", shot.negative_prompt)

    def test_fooocus_reduces_ip_weight_for_two_characters_and_sends_must_not_show_in_negative(self) -> None:
        fake_b64 = _make_fake_jpeg_b64()
        captured: list[dict[str, Any]] = []

        def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: int):
            captured.append(json)
            resp = mock.MagicMock()
            resp.status_code = 200
            resp.text = ""
            resp.json.return_value = [{"base64": fake_b64}]
            resp.raise_for_status.return_value = None
            return resp

        with tempfile.TemporaryDirectory() as tmp:
            work_dir = Path(tmp) / "video"
            ref_path = work_dir / "visuals" / "character_ref.jpg"
            _write_jpg(ref_path)

            cfg = AppConfig.from_env(env_path=Path("/nonexistent/.env"))
            cfg.output_dir = Path(tmp)
            cfg.visual_style = "3d"
            cfg.visual_shots_per_scene = 2
            cfg.visual_provider = "fooocus"
            cfg.visual_provider_order = ["fooocus"]
            cfg.fooocus_api_url = "https://mock-fooocus.example"
            cfg.character_consistency = True
            cfg.fooocus_character_mode = "faceswap_ip"

            # Comparação direta de pesos: 1 sujeito vs 2 sujeitos
            ip_1, _ = _build_fooocus_image_prompts(
                style_key="3d",
                config=cfg,
                has_protagonist=True,
                character_ref_path=ref_path,
                prev_shot_path=None,
                subject_count=1,
            )
            ip_2, _ = _build_fooocus_image_prompts(
                style_key="3d",
                config=cfg,
                has_protagonist=True,
                character_ref_path=ref_path,
                prev_shot_path=None,
                subject_count=2,
            )
            char_ip_1 = [p for p in ip_1 if p["cn_type"] == "ImagePrompt"][0]
            char_ip_2 = [p for p in ip_2 if p["cn_type"] == "ImagePrompt"][0]
            self.assertLess(char_ip_2["cn_weight"], char_ip_1["cn_weight"])
            self.assertLess(char_ip_2["cn_stop"], char_ip_1["cn_stop"])

            # Execução completa via generate_visuals verifica negative_prompt e 2 sujeitos no payload
            scene = self._make_esther_scene()
            anchor = "25-year-old Queen Esther in embroidered cream silk gown"
            with mock.patch("src.visual_generator.requests.post", side_effect=fake_post):
                assets = generate_visuals([scene], work_dir, cfg, character_anchor=anchor)

            self.assertEqual(len(assets), 2)
            self.assertEqual(len(captured), 2)
            for payload in captured:
                self.assertIn("Esther holding a torch", payload["negative_prompt"])
                self.assertIn("Esther alone staring at camera", payload["negative_prompt"])
                self.assertIn("looking at camera", payload["negative_prompt"])
                self.assertIn("King Ahasuerus", payload["prompt"])
                self.assertIn("Queen Esther", payload["prompt"])


if __name__ == "__main__":
    unittest.main()
