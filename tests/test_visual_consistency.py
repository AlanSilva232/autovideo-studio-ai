"""Testes sem rede para consistência visual de personagens, limpeza de prompts e Fooocus FaceSwap/IP."""
from __future__ import annotations

import base64
import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from typing import Any
from unittest import mock

import requests
from PIL import Image

from src.config import AppConfig
from src.models import Scene
from src.script_generator import (
    HOOK_FORMULAS,
    _build_system_prompt,
    _parse_script,
    generate_demo_script,
    sanitize_anchor_placeholder,
)
from src.styles import get_visual_style
from src.visual_generator import (
    CHARACTER_REF_FILENAME,
    _strip_duplicate_style_suffix,
    generate_visuals,
)
from src.visual_shots import expand_scene_to_shots


def _make_fake_jpeg_b64(color: tuple[int, int, int] = (140, 100, 60)) -> str:
    buf = BytesIO()
    Image.new("RGB", (180, 320), color=color).save(buf, format="JPEG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _make_response(status_code: int = 200, json_data: Any = None, text: str = "") -> mock.MagicMock:
    resp = mock.MagicMock()
    resp.status_code = status_code
    resp.text = text
    resp.json.return_value = json_data
    if status_code >= 400:
        err = requests.exceptions.HTTPError(f"HTTP {status_code}", response=resp)
        resp.raise_for_status.side_effect = err
    else:
        resp.raise_for_status.return_value = None
    return resp


class PromptSanitizationAndShotsTest(unittest.TestCase):
    def test_sanitize_removes_literal_from_character_anchor_leak(self) -> None:
        anchor = "17-year-old Hebrew shepherd boy with curly dark brown hair, faded blue linen tunic and leather belt"
        leaked = "Cinematic medium shot of the young shepherd boy from character_anchor kneeling beside a stream"
        cleaned = sanitize_anchor_placeholder(leaked, anchor)
        self.assertNotIn("character_anchor", cleaned.lower())
        self.assertIn("curly dark brown hair", cleaned)
        self.assertIn("faded blue linen tunic", cleaned)

    def test_parse_script_respects_has_protagonist_and_scene6_landscape(self) -> None:
        style = get_visual_style("3d")
        data = {
            "title": "Davi e Golias",
            "bible_reference": "1 Samuel 17:40-50",
            "character_anchor": "17-year-old Hebrew shepherd boy with curly dark brown hair and faded blue linen tunic",
            "scenes": [
                {
                    "narration": "Um garoto correu direto contra o gigante. Todo o exército de Israel assistiu paralisado.",
                    "has_protagonist": True,
                    "scene_subjects": [
                        "17-year-old Hebrew shepherd boy David in faded blue linen tunic running forward",
                        "towering giant Goliath in bronze armor"
                    ],
                    "scene_action": "Young Hebrew shepherd boy David running across the dusty valley toward towering giant Goliath",
                    "key_visual": "shepherd boy running toward towering giant Goliath",
                    "scene_setting": "dusty ancient valley of Elah under blazing sun",
                    "must_not_show": ["David standing still staring at camera"],
                    "image_prompt": "Wide shot of the shepherd boy from character_anchor standing on a dusty ridge",
                    "stock_query": "valley",
                },
                {
                    "narration": "A armadura de bronze do gigante reluzia sob o sol do deserto.",
                    "has_protagonist": False,
                    "scene_subjects": ["towering giant Goliath in heavy bronze armor raising spear"],
                    "scene_action": "Towering giant Goliath marching forward and raising a bronze spear across the valley",
                    "key_visual": "towering bronze giant Goliath raising spear",
                    "scene_setting": "sun-drenched ancient valley floor",
                    "must_not_show": ["shepherd boy", "modern weapons"],
                    "image_prompt": "Towering silhouette of Goliath in heavy bronze armor across the valley",
                    "stock_query": "giant",
                },
                {
                    "narration": "Davi escolheu cinco pedras lisas no riacho.",
                    "has_protagonist": True,
                    "scene_subjects": ["young Hebrew shepherd boy David kneeling beside stream"],
                    "scene_action": "David kneeling beside the sparkling stream picking smooth river stones",
                    "key_visual": "smooth river stones in shallow stream",
                    "scene_setting": "dry valley creek lined with rocks",
                    "image_prompt": "Selecting river stones",
                    "stock_query": "stream",
                },
                {
                    "narration": "Ele girou a funda de couro com firmeza.",
                    "has_protagonist": True,
                    "scene_subjects": ["young shepherd boy David swinging leather sling"],
                    "scene_action": "David swinging his leather sling overhead launching a stone across the valley",
                    "key_visual": "leather sling launching smooth stone",
                    "scene_setting": "dusty sunlit battlefield",
                    "image_prompt": "Swinging leather sling",
                    "stock_query": "sling",
                },
                {
                    "narration": "O gigante caiu no chão diante do vale inteiro.",
                    "has_protagonist": True,
                    "scene_subjects": [
                        "massive bronze giant Goliath falling backward into dust cloud",
                        "young shepherd boy David standing victorious in the valley"
                    ],
                    "scene_action": "Massive bronze giant Goliath crashing onto the dusty earth as David stands victorious",
                    "key_visual": "bronze giant falling in dust cloud",
                    "scene_setting": "sunlit ancient valley with cheering army",
                    "image_prompt": "Victory in the valley",
                    "stock_query": "valley",
                },
                {
                    "narration": "Grandes gigantes caem quando você confia. Siga o canal para mais histórias.",
                    "has_protagonist": False,
                    "scene_subjects": ["serene ancient valley hills at golden sunrise"],
                    "scene_action": "Golden sunrise rays breaking through clouds and illuminating the peaceful ancient valley",
                    "key_visual": "golden sunrise rays over peaceful valley",
                    "scene_setting": "serene Judean hills at dawn",
                    "image_prompt": "Serene ancient valley at golden sunrise with peaceful clouds",
                    "stock_query": "sunrise",
                },
            ],
        }
        script = _parse_script("Davi e Golias", data, style)
        self.assertTrue(script.scenes[0].has_protagonist)
        self.assertFalse(script.scenes[1].has_protagonist)
        self.assertFalse(script.scenes[5].has_protagonist)
        # Cena 1 limpou 'from character_anchor'
        self.assertNotIn("character_anchor", script.scenes[0].image_prompt.lower())
        # Cena 2 (Goliath sozinho) NÃO recebeu o shepherd boy injetado
        self.assertNotIn("faded blue linen tunic", script.scenes[1].image_prompt.lower())
        # Cena 6 (paisagem) NÃO recebeu o shepherd boy injetado
        self.assertNotIn("faded blue linen tunic", script.scenes[5].image_prompt.lower())

    def test_expand_shots_strips_conflicting_framing_and_skips_anchor_for_landscape(self) -> None:
        anchor = "40-year-old bearded apostle Paul in earth-brown wool cloak and cream linen tunic"
        char_scene = Scene(
            index=1,
            narration="Paulo na prisão.",
            image_prompt="Cinematic low-angle shot of Paul praying in a Roman dungeon",
            stock_query="dungeon",
            has_protagonist=True,
        )
        shots = expand_scene_to_shots(char_scene, shots_per_scene=2, character_anchor=anchor)
        self.assertEqual(len(shots), 2)
        self.assertIn("Wide establishing shot", shots[0].image_prompt)
        self.assertIn("medium close-up", shots[1].image_prompt)
        # Não manteve prefixo de câmera conflitante "Cinematic low-angle shot of"
        self.assertNotIn("Cinematic low-angle shot of", shots[1].image_prompt)
        # Âncora aparece logo no início (antes do fim do prompt)
        self.assertIn(anchor, shots[0].image_prompt)
        self.assertLess(shots[0].image_prompt.index(anchor), shots[0].image_prompt.index("Roman dungeon"))

        landscape_scene = Scene(
            index=6,
            narration="Amanhecer.",
            image_prompt="Wide majestic shot of ancient valley at sunrise",
            stock_query="sunrise",
            has_protagonist=False,
        )
        env_shots = expand_scene_to_shots(landscape_scene, shots_per_scene=2, character_anchor=anchor)
        self.assertNotIn(anchor, env_shots[0].image_prompt)
        self.assertNotIn(anchor, env_shots[1].image_prompt)
        self.assertNotIn("facial expression", env_shots[1].image_prompt)

    def test_strip_duplicate_style_suffix_for_fooocus(self) -> None:
        style = get_visual_style("3d")
        full = f"Wide shot of Noah building the ark, {style.prompt_suffix}, vertical 9:16 composition"
        stripped = _strip_duplicate_style_suffix(full, "3d")
        self.assertNotIn("Unreal Engine 5 render quality", stripped)
        self.assertIn("Noah building the ark", stripped)

    def test_opening_hook_formulas_and_prompts_enforce_short_punchy_scroll_stopper(self) -> None:
        self.assertGreaterEqual(len(HOOK_FORMULAS), 6)
        for formula in HOOK_FORMULAS:
            self.assertIn("5 E 8 PALAVRAS", formula["instruction"].upper())
            self.assertIn("5 TO 8 WORDS", formula["instruction_en"].upper())
            self.assertNotIn("O que você faria se", formula["instruction"])
            self.assertNotIn("Tudo parecia", formula["instruction"])

        style = get_visual_style("3d")
        pt_sys = _build_system_prompt(style=style, target_duration=72)
        self.assertIn("REGRA DE OURO DOS PRIMEIROS 3 SEGUNDOS", pt_sys)
        self.assertIn("O que você faria se", pt_sys)  # listado nas proibições

        demo = generate_demo_script("Benaia", style_key="3d")
        first_sentence = demo.scenes[0].narration.split(".")[0].strip()
        self.assertGreaterEqual(len(first_sentence.split()), 5)
        self.assertLessEqual(len(first_sentence.split()), 8)
        self.assertNotIn("A neve caía", first_sentence)

    def test_key_visual_is_front_loaded_before_character_anchor_in_both_shots(self) -> None:
        style = get_visual_style("3d")
        anchor = "60-year-old bearded Noah wearing coarse brown linen tunic and leather belt"
        data = {
            "title": "A Arca de Noé",
            "bible_reference": "Gênesis 6:14-22",
            "character_anchor": anchor,
            "scenes": [
                {
                    "narration": "Ele construiu uma arca no meio do deserto. Todos riram dele até a primeira gota cair.",
                    "has_protagonist": True,
                    "scene_subjects": [
                        "colossal half-built wooden ark towering in dry valley",
                        "60-year-old bearded Noah wearing coarse brown linen tunic and leather belt hammering planks",
                    ],
                    "scene_action": "Elderly Noah hammering timber planks on the colossal half-built wooden ark towering in the dry valley",
                    "key_visual": "colossal half-built wooden ark towering in dry valley",
                    "scene_setting": "ancient dry rocky valley under blazing sun with wooden scaffolding",
                    "must_not_show": ["Noah alone staring at camera", "modern tools"],
                    "image_prompt": "Noah hammering timber planks on wooden scaffolding",
                    "stock_query": "wooden ark valley",
                }
            ],
        }
        script = _parse_script("Noé e a Arca", data, style)
        scene = script.scenes[0]
        self.assertEqual(scene.key_visual, "colossal half-built wooden ark towering in dry valley")
        self.assertIn("colossal half-built wooden ark", scene.image_prompt)

        shots = expand_scene_to_shots(scene, shots_per_scene=2, character_anchor=anchor)
        for shot in shots:
            self.assertIn("colossal half-built wooden ark", shot.image_prompt)
            # scene_action (com a arca) aparece ANTES da roupa detalhada do personagem (primeiros tokens do CLIP)
            self.assertLess(
                shot.image_prompt.index("colossal half-built wooden ark"),
                shot.image_prompt.index("coarse brown linen tunic"),
            )


class FooocusCharacterConsistencyTest(unittest.TestCase):
    def _make_fooocus_config(self, out_dir: Path) -> AppConfig:
        cfg = AppConfig.from_env(env_path=Path("/nonexistent/.env"))
        cfg.output_dir = out_dir
        cfg.visual_style = "3d"
        cfg.visual_shots_per_scene = 2
        cfg.visual_provider = "fooocus"
        cfg.visual_provider_order = ["fooocus"]
        cfg.fooocus_api_url = "https://mock-fooocus.example"
        cfg.character_consistency = True
        cfg.fooocus_character_mode = "faceswap_ip"
        return cfg

    def test_fooocus_creates_char_ref_and_uses_faceswap_plus_ip_and_scene_ip(self) -> None:
        fake_b64 = _make_fake_jpeg_b64()
        calls: list[tuple[str, dict[str, Any]]] = []

        def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: int) -> mock.MagicMock:
            calls.append((url, json))
            return _make_response(200, [{"base64": fake_b64}])

        scenes = [
            Scene(index=1, narration="Cena 1", image_prompt="David facing the valley", stock_query="valley", has_protagonist=True),
            Scene(index=2, narration="Cena 2", image_prompt="Sunrise over empty hills", stock_query="sunrise", has_protagonist=False),
        ]
        anchor = "17-year-old Hebrew shepherd boy with curly dark brown hair and faded blue linen tunic"

        with tempfile.TemporaryDirectory() as tmp:
            work_dir = Path(tmp) / "video"
            cfg = self._make_fooocus_config(Path(tmp))
            with mock.patch("src.visual_generator.requests.post", side_effect=fake_post):
                assets = generate_visuals(scenes, work_dir, cfg, character_anchor=anchor)

            self.assertEqual(len(assets), 4)
            # Retrato referência foi criado mas NÃO entra na lista de shots do vídeo
            self.assertTrue((work_dir / "visuals" / CHARACTER_REF_FILENAME).is_file())
            self.assertEqual(len(calls), 5)  # 1 char_ref + 4 shots

            # Call 0: character_ref via v1 text-to-image
            self.assertTrue(calls[0][0].endswith("/v1/generation/text-to-image"))
            self.assertIn("character reference portrait", calls[0][1]["prompt"].lower())

            # Call 1: Scene 1 Shot 1 -> v2 text-to-image-with-ip com FaceSwap + ImagePrompt (CharIP)
            self.assertTrue(calls[1][0].endswith("/v2/generation/text-to-image-with-ip"))
            types_s1_1 = [p["cn_type"] for p in calls[1][1]["image_prompts"]]
            self.assertEqual(types_s1_1, ["FaceSwap", "ImagePrompt"])
            self.assertIn("FaceSwap+CharIP", assets[0].provider)

            # Call 2: Scene 1 Shot 2 -> v2 com FaceSwap + ImagePrompt (SceneIP do Shot 1)
            self.assertTrue(calls[2][0].endswith("/v2/generation/text-to-image-with-ip"))
            types_s1_2 = [p["cn_type"] for p in calls[2][1]["image_prompts"]]
            self.assertEqual(types_s1_2, ["FaceSwap", "ImagePrompt"])
            self.assertIn("FaceSwap+SceneIP", assets[1].provider)

            # Call 3: Scene 2 (has_protagonist=False) Shot 1 -> v1 sem FaceSwap!
            self.assertTrue(calls[3][0].endswith("/v1/generation/text-to-image"))
            self.assertNotIn("image_prompts", calls[3][1])

            # Call 4: Scene 2 (has_protagonist=False) Shot 2 -> v2 só com ImagePrompt (SceneIP), sem FaceSwap!
            self.assertTrue(calls[4][0].endswith("/v2/generation/text-to-image-with-ip"))
            types_s2_2 = [p["cn_type"] for p in calls[4][1]["image_prompts"]]
            self.assertEqual(types_s2_2, ["ImagePrompt"])
            self.assertIn("SceneIP", assets[3].provider)

    def test_fooocus_faceswap_http_500_falls_back_gracefully_to_ip_only(self) -> None:
        fake_b64 = _make_fake_jpeg_b64()
        calls: list[tuple[str, dict[str, Any]]] = []

        def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: int) -> mock.MagicMock:
            calls.append((url, json))
            ips = json.get("image_prompts") or []
            if any(p.get("cn_type") == "FaceSwap" for p in ips):
                return _make_response(500, text="InsightFace no face detected")
            return _make_response(200, [{"base64": fake_b64}])

        scenes = [
            Scene(index=1, narration="Cena 1", image_prompt="Stylized hero in desert", stock_query="desert", has_protagonist=True),
        ]
        anchor = "Stylized 3D young hero wearing red scarf and brown cloak"

        with tempfile.TemporaryDirectory() as tmp:
            work_dir = Path(tmp) / "video"
            cfg = self._make_fooocus_config(Path(tmp))
            with mock.patch("src.visual_generator.requests.post", side_effect=fake_post):
                assets = generate_visuals(scenes, work_dir, cfg, character_anchor=anchor)

            self.assertEqual(len(assets), 2)
            # Shot 1 tentou FaceSwap (500) e caiu para CharIP; Shot 2 nem perdeu tempo tentando FaceSwap de novo!
            faceswap_attempts = [
                c for c in calls if any(p.get("cn_type") == "FaceSwap" for p in (c[1].get("image_prompts") or []))
            ]
            self.assertEqual(len(faceswap_attempts), 1)
            self.assertIn("CharIP", assets[0].provider)
            self.assertIn("SceneIP", assets[1].provider)

    def test_stickman_2d_skips_faceswap_and_applies_2d_white_head_style(self) -> None:
        from src.visual_generator import _build_fooocus_image_prompts

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ref_path = tmp_path / "character_ref.jpg"
            Image.new("RGB", (320, 560), color=(240, 210, 140)).save(ref_path, format="JPEG")
            cfg = self._make_fooocus_config(tmp_path)
            cfg.visual_style = "stickman_2d"

            prompts, tag = _build_fooocus_image_prompts(
                style_key="stickman_2d",
                config=cfg,
                character_ref_path=ref_path,
                prev_shot_path=None,
                has_protagonist=True,
                allow_faceswap=True,
                subject_count=2,
            )
            self.assertEqual(tag, "CharIP")
            self.assertTrue(all(p["cn_type"] != "FaceSwap" for p in prompts))

            scene = Scene(
                index=1,
                narration="Um garoto correu direto contra o gigante.",
                image_prompt="David facing Goliath",
                stock_query="valley",
                has_protagonist=True,
                key_visual="leather sling held by small stickman David",
                scene_subjects=[
                    "small white round-head stick-figure boy David in blue tunic holding a leather sling",
                    "giant white round-head stick-figure warrior Goliath in bronze armor and red cape",
                ],
                scene_action="Small stickman David holding up his leather sling while confronting giant armored Goliath",
                scene_setting="warm golden sunset valley with ancient tents and rocky hills",
            )
            shots = expand_scene_to_shots(
                scene,
                shots_per_scene=2,
                character_anchor="small stickman boy David in blue tunic",
                style_key="stickman_2d",
            )
            self.assertIn("white round-head stickman", shots[0].image_prompt.lower())
            self.assertIn("bold thick black ink outlines", shots[0].image_prompt.lower())
            self.assertIn("richly illustrated 2d scenery of", shots[0].image_prompt.lower())
            # Termos proibidos ficam no negative_prompt (evita 'pink elephant' no prompt positivo!)
            self.assertNotIn("peach skin", shots[0].image_prompt.lower())
            self.assertIn("peach skin", shots[0].negative_prompt.lower())
            self.assertIn("normal human face", shots[0].negative_prompt.lower())

            # Cena com 2 humanos (incluindo barba) + animal: TODOS os humanos viram stickman cabeça-branca
            boat_scene = Scene(
                index=2,
                narration="Jesus mandou Pedro lançar as redes novamente.",
                image_prompt="Jesus and Peter in boat",
                stock_query="boat sea",
                has_protagonist=True,
                key_visual="fishing net in wooden boat",
                scene_subjects=[
                    "Peter in brown tunic holding fishing net",
                    "Jesus with brown beard in white robe and blue sash",
                ],
                scene_action="Jesus pointing to deep water while Peter holds a fishing net",
                scene_setting="calm Sea of Galilee at golden sunrise",
            )
            boat_shots = expand_scene_to_shots(boat_scene, shots_per_scene=1, style_key="stickman_2d")
            p_low = boat_shots[0].image_prompt.lower()
            self.assertIn("white round-head stickman peter", p_low)
            self.assertIn("white round-head stickman jesus", p_low)
            self.assertIn("simple flat cartoon brown beard drawn on white circle head", p_low)
            self.assertIn("stickman jesus pointing", p_low)
            self.assertIn("stickman peter holds", p_low)

            # Evita 'lion stickman' em animais
            lion_scene = Scene(
                index=3,
                narration="Daniel enfrentou um leão na cova.",
                image_prompt="Daniel and lion",
                stock_query="lion pit",
                has_protagonist=True,
                key_visual="roaring lion inside stone pit",
                scene_subjects=["Daniel in white robe", "massive orange lion stickman roaring"],
                scene_action="Daniel praying beside a massive orange lion stickman",
                scene_setting="ancient stone cavern",
            )
            lion_shots = expand_scene_to_shots(lion_scene, shots_per_scene=1, style_key="stickman_2d")
            self.assertNotIn("lion stickman", lion_shots[0].image_prompt.lower())
            self.assertIn("2d cartoon lion", lion_shots[0].image_prompt.lower())

    def test_default_mode_generates_per_scene_prompts_without_character_ref_image(self) -> None:
        fake_b64 = _make_fake_jpeg_b64()
        calls: list[tuple[str, dict[str, Any]]] = []

        def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: int) -> mock.MagicMock:
            calls.append((url, json))
            return _make_response(200, [{"base64": fake_b64}])

        scene = Scene(
            index=1,
            narration="Um garoto correu direto contra o gigante.",
            image_prompt="David facing Goliath",
            stock_query="valley",
            has_protagonist=True,
            key_visual="leather sling held by small stickman David",
            scene_subjects=[
                "small stickman David in blue tunic with sling",
                "giant stickman Goliath in bronze armor and red cape",
            ],
            scene_action="Small stickman David holding up his leather sling facing giant stickman Goliath",
            scene_setting="golden sunset valley with rocky hills and ancient army tents",
        )

        with tempfile.TemporaryDirectory() as tmp:
            work_dir = Path(tmp) / "video"
            cfg = AppConfig.from_env(env_path=Path("/nonexistent/.env"))
            self.assertFalse(cfg.character_consistency)
            cfg.output_dir = Path(tmp)
            cfg.visual_style = "stickman_2d"
            cfg.visual_shots_per_scene = 2
            cfg.visual_provider = "fooocus"
            cfg.visual_provider_order = ["fooocus"]
            cfg.fooocus_api_url = "https://mock-fooocus.example"

            with mock.patch("src.visual_generator.requests.post", side_effect=fake_post):
                assets = generate_visuals(
                    [scene], work_dir, cfg, character_anchor="small stickman David in blue tunic"
                )

            self.assertEqual(len(assets), 2)
            # Sem character_ref.jpg criado e apenas 2 chamadas diretas de text-to-image!
            self.assertFalse((work_dir / "visuals" / CHARACTER_REF_FILENAME).exists())
            self.assertEqual(len(calls), 2)
            for url, payload in calls:
                self.assertTrue(url.endswith("/v1/generation/text-to-image"))
                self.assertNotIn("image_prompts", payload)
                self.assertIn("richly illustrated 2D scenery of golden sunset valley", payload["prompt"])


class ComfyUIFluxColabTest(unittest.TestCase):
    def test_comfyui_flux_workflow_and_connection_and_generation(self) -> None:
        from src.batch_generator import update_env_comfyui_settings
        from src.visual_generator import _build_comfyui_flux_workflow, test_comfyui_connection

        # 1) Notebook Colab é JSON válido com os 4 modelos FLUX GGUF públicos
        nb = json.loads((Path(__file__).resolve().parents[1] / "comfyui_colab_api.ipynb").read_text(encoding="utf-8"))
        nb_src = "\n".join("".join(c.get("source") or []) for c in nb["cells"])
        self.assertIn("flux1-schnell-Q4_K_S.gguf", nb_src)
        self.assertIn("t5-v1_1-xxl-encoder-Q4_K_M.gguf", nb_src)
        self.assertIn("clip_l.safetensors", nb_src)
        self.assertIn("ae.safetensors", nb_src)

        # 2) Grafo ComfyUI FLUX.1-schnell GGUF 9:16
        wf = _build_comfyui_flux_workflow(prompt="test stickman prompt", seed=42, width=768, height=1344, steps=4)
        self.assertEqual(wf["1"]["class_type"], "UnetLoaderGGUF")
        self.assertEqual(wf["2"]["class_type"], "DualCLIPLoaderGGUF")
        self.assertEqual(wf["2"]["inputs"]["type"], "flux")
        self.assertEqual(wf["6"]["class_type"], "EmptySD3LatentImage")
        self.assertEqual(wf["6"]["inputs"]["width"], 768)
        self.assertEqual(wf["6"]["inputs"]["height"], 1344)
        self.assertEqual(wf["7"]["inputs"]["cfg"], 1.0)
        self.assertEqual(wf["7"]["inputs"]["steps"], 4)

        # 3) Teste de conexão + geração ponta a ponta via mock HTTP (sem rede)
        buf = BytesIO()
        Image.new("RGB", (384, 672), color=(240, 200, 120)).save(buf, format="JPEG", quality=90)
        fake_jpg = buf.getvalue()
        posted_workflows: list[dict[str, Any]] = []

        def fake_get(url: str, **kwargs):
            resp = mock.MagicMock()
            resp.status_code = 200
            resp.text = "{}"
            resp.raise_for_status.return_value = None
            if url.endswith("/system_stats"):
                resp.json.return_value = {"devices": [{"name": "Tesla T4"}]}
            elif url.endswith("/object_info/UnetLoaderGGUF"):
                resp.json.return_value = {
                    "UnetLoaderGGUF": {"input": {"required": {"unet_name": [["flux1-schnell-Q4_K_S.gguf"]]}}}
                }
            elif url.endswith("/object_info/DualCLIPLoaderGGUF"):
                resp.json.return_value = {
                    "DualCLIPLoaderGGUF": {
                        "input": {
                            "required": {
                                "clip_name1": [["clip_l.safetensors", "t5-v1_1-xxl-encoder-Q4_K_M.gguf"]]
                            }
                        }
                    }
                }
            elif url.endswith("/object_info/VAELoader"):
                resp.json.return_value = {
                    "VAELoader": {"input": {"required": {"vae_name": [["ae.safetensors"]]}}}
                }
            elif "/history/" in url:
                pid = url.rsplit("/", 1)[-1]
                resp.json.return_value = {
                    pid: {
                        "status": {"status_str": "success"},
                        "outputs": {"9": {"images": [{"filename": "autovideo_00001_.png", "subfolder": "", "type": "output"}]}},
                    }
                }
            elif url.endswith("/view"):
                resp.content = fake_jpg
            return resp

        def fake_post(url: str, json: dict[str, Any], **kwargs):
            posted_workflows.append(json["prompt"])
            resp = mock.MagicMock()
            resp.status_code = 200
            resp.text = '{"prompt_id":"pid-1"}'
            resp.json.return_value = {"prompt_id": f"pid-{len(posted_workflows)}"}
            resp.raise_for_status.return_value = None
            return resp

        with (
            mock.patch("src.visual_generator.requests.get", side_effect=fake_get),
            mock.patch("src.visual_generator.requests.post", side_effect=fake_post),
            mock.patch("src.visual_generator.time.sleep", return_value=None),
        ):
            conn = test_comfyui_connection("https://mock-comfy.trycloudflare.com")
            self.assertTrue(conn["ok"])
            self.assertIn("Tesla T4", conn["message"])
            self.assertIn("flux1-schnell-Q4_K_S.gguf", conn["models"])

            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                env_file = tmp_path / ".env"
                prev_url = os.environ.get("COMFYUI_API_URL")
                prev_steps = os.environ.get("COMFYUI_STEPS")
                try:
                    saved = update_env_comfyui_settings(env_file, "https://mock-comfy.trycloudflare.com/", steps=6)
                    self.assertEqual(saved["comfyui_api_url"], "https://mock-comfy.trycloudflare.com")
                    self.assertEqual(saved["comfyui_steps"], 6)

                    cfg = AppConfig.from_env(env_path=env_file)
                    self.assertEqual(cfg.resolve_visual_cascade()[0], "comfyui")
                    cfg.output_dir = tmp_path
                    cfg.visual_style = "stickman_2d"
                    cfg.visual_shots_per_scene = 2
                    cfg.visual_provider = "comfyui"

                    scene = Scene(
                        index=1,
                        narration="Um garoto correu direto contra o gigante.",
                        image_prompt="David facing Goliath",
                        stock_query="valley",
                        has_protagonist=True,
                        key_visual="leather sling held by small stickman David",
                        scene_subjects=[
                            "David in blue tunic holding sling",
                            "Goliath in bronze armor and red cape",
                        ],
                        scene_action="David holding up his leather sling facing giant Goliath",
                        scene_setting="golden sunset valley with ancient tents",
                    )
                    assets = generate_visuals([scene], tmp_path / "video", cfg)
                    self.assertEqual(len(assets), 2)
                    self.assertEqual(len(posted_workflows), 2)
                    self.assertTrue(assets[0].provider.startswith("comfyui"))
                    self.assertEqual(posted_workflows[0]["7"]["inputs"]["steps"], 6)
                    self.assertIn("white round-head stickman", posted_workflows[0]["4"]["inputs"]["text"].lower())
                finally:
                    if prev_url is None:
                        os.environ.pop("COMFYUI_API_URL", None)
                    else:
                        os.environ["COMFYUI_API_URL"] = prev_url
                    if prev_steps is None:
                        os.environ.pop("COMFYUI_STEPS", None)
                    else:
                        os.environ["COMFYUI_STEPS"] = prev_steps


if __name__ == "__main__":
    unittest.main()
