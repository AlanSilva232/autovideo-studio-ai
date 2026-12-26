"""Testes sem rede para validação de gancho inicial, exemplos 5-8 palavras, rotação e registro."""
from __future__ import annotations

import json
import os
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import src.script_generator as sg
from src.config import AppConfig
from src.models import Scene, VideoScript
from src.pipeline import load_script_json, script_to_dict
from src.script_generator import (
    FORBIDDEN_HOOK_OPENINGS,
    HOOK_FORMULAS,
    HookValidationError,
    _parse_script,
    generate_demo_script,
    generate_script,
    pick_hook_formula,
    record_topic_history,
    validate_opening_hook,
)
from src.styles import get_visual_style
from src.video_adapter import _parse_translated_script, translate_script_for_language


class HookValidationTest(unittest.TestCase):
    def test_valid_hooks_pass_pt_en_es(self) -> None:
        valid_cases = [
            ("Ele estava morto havia quatro dias. Até alguém gritar o nome dele.", "Ele estava morto havia quatro dias."),
            ("Ele pulou sozinho para enfrentar um leão faminto. Todos os outros soldados recuaram.", "Ele pulou sozinho para enfrentar um leão faminto."),
            ("One boy ran straight toward the giant. The entire army watched in silence.", "One boy ran straight toward the giant."),
            ("El rey prohibió orar bajo pena mortal. Él abrió su ventana igual.", "El rey prohibió orar bajo pena mortal."),
            ("Cinco palavras bastam para travar! Agora descubra o que aconteceu.", "Cinco palavras bastam para travar!"),
        ]
        for narration, expected_hook in valid_cases:
            self.assertEqual(validate_opening_hook(narration), expected_hook)

    def test_rejects_too_long_first_sentence(self) -> None:
        long_narration = (
            "Ele pulou sozinho numa cova congelada para encarar um leão faminto. "
            "Os outros guerreiros fugiram."
        )
        with self.assertRaises(HookValidationError):
            validate_opening_hook(long_narration)

    def test_rejects_too_short_first_sentence(self) -> None:
        short_narration = "Um homem caiu lá. E tudo mudou naquele instante."
        with self.assertRaises(HookValidationError):
            validate_opening_hook(short_narration)

    def test_rejects_missing_second_sentence(self) -> None:
        single_sentence = "Ele estava morto havia quatro dias."
        with self.assertRaises(HookValidationError):
            validate_opening_hook(single_sentence)

        trailing_dots = "Ele estava morto havia quatro dias. ..."
        with self.assertRaises(HookValidationError):
            validate_opening_hook(trailing_dots)

    def test_rejects_all_forbidden_openings_ignoring_case_and_accents(self) -> None:
        forbidden_samples = [
            "O que você faria se o rei mandasse? Ele encarou tudo.",
            "O QUE VOCE FARIA SE caísse agora? Descubra a história.",
            "Tudo parecia perdido naquela noite fria. Até uma voz surgir.",
            "Numa época de guerra e fome. Um profeta se levantou.",
            "Em uma época muito distante dali. Algo estranho aconteceu.",
            "Era uma vez um pastor corajoso. Ele mudou a história.",
            "Há muito tempo um rei tremeu. E a cidade inteira ouviu.",
            "What would you do if chains fell? Watch what happened.",
            "Everything seemed lost behind the stone. Then a voice echoed.",
            "Once upon a dark winter night. One warrior stepped forward.",
            "In a time of brutal empires. Faith broke every wall.",
            "Long ago a shepherd faced terror. Nobody expected the ending.",
            "¿Qué harías si el rey ordenara? Él no retrocedió.",
            "Todo parecía perdido en la prisión. Hasta la medianoche.",
            "Había una vez un joven pastor. Nadie creía en él.",
            "Hace mucho tiempo un muro cayó. El silencio dominó todo.",
        ]
        for sample in forbidden_samples:
            with self.assertRaises(HookValidationError, msg=f"Deveria rejeitar: {sample}"):
                validate_opening_hook(sample)
        self.assertGreaterEqual(len(FORBIDDEN_HOOK_OPENINGS), 15)

    def test_all_hook_formula_examples_and_demo_script_obey_5_to_8_word_rule(self) -> None:
        self.assertEqual(len(HOOK_FORMULAS), 6)
        for formula in HOOK_FORMULAS:
            pt_ex = formula["example"]
            en_ex = formula["example_en"]
            # Cada exemplo precisa ser uma única frase entre 5 e 8 palavras e passar na validação com 2ª frase
            self.assertEqual(validate_opening_hook(f"{pt_ex} O que aconteceu depois mudou tudo."), pt_ex)
            self.assertEqual(validate_opening_hook(f"{en_ex} What happened next changed everything."), en_ex)
            # Os exemplos embutidos nas instruções também precisam bater exatamente
            self.assertIn(pt_ex, formula["instruction"])
            self.assertIn(en_ex, formula["instruction_en"])
            quoted_pt = re.findall(r"'([^']+[.!?])'", formula["instruction"])
            quoted_en = re.findall(r"'([^']+[.!?])'", formula["instruction_en"])
            self.assertTrue(quoted_pt)
            self.assertTrue(quoted_en)
            for q in quoted_pt + quoted_en:
                self.assertEqual(validate_opening_hook(f"{q} Second sentence loop."), q)

        demo = generate_demo_script("Benaia", style_key="3d")
        self.assertEqual(validate_opening_hook(demo.scenes[0].narration), demo.opening_hook)
        self.assertEqual(demo.hook_formula, "Choque e Contraste")

    def test_parse_script_and_translation_enforce_hook_but_demo_mode_not_blocked(self) -> None:
        style = get_visual_style("3d")
        bad_script_data = {
            "title": "Teste",
            "scenes": [
                {
                    "narration": "Tudo parecia perdido naquela noite fria. Mas algo mudou.",
                    "image_prompt": "ancient valley",
                    "stock_query": "valley",
                }
            ],
        }
        with self.assertRaises(HookValidationError):
            _parse_script("Tema", bad_script_data, style)

        src = VideoScript(
            topic="T",
            title="Título",
            description="Desc",
            hashtags=["#shorts"],
            visual_style="3d",
            hook_formula="Verdade Oculta",
            opening_hook="Davi pegou cinco pedras por outro motivo.",
            scenes=[
                Scene(
                    index=1,
                    narration="Uma frase muito longa demais para o gancho inicial de dois segundos.",
                    image_prompt="prompt",
                    stock_query="valley",
                )
            ],
        )
        cfg = AppConfig.from_env(env_path=Path("/nonexistent/.env"))
        cfg.language = "en-US"

        bad_trans = {
            "title": "Test",
            "scenes": [{"index": 1, "narration": "What would you do if chains broke? Watch."}],
        }
        with self.assertRaises(HookValidationError):
            _parse_translated_script(src, bad_trans, cfg)

        # Modo demo/offline não é bloqueado mesmo que o roteiro fonte não respeite o gancho
        demo_out, llm = translate_script_for_language(src, cfg, demo=True)
        self.assertEqual(llm, "demo-translate")
        self.assertEqual(demo_out.hook_formula, "Verdade Oculta")

    def test_generate_script_retries_once_on_same_provider_then_falls_back(self) -> None:
        cfg = AppConfig.from_env(env_path=Path("/nonexistent/.env"))
        cfg.llm_provider = "auto"
        cfg.gemini_api_key = "fake-gemini"
        cfg.cloudflare_api_token = "fake-cf"
        cfg.groq_api_key = ""

        valid_script = generate_demo_script("Davi", style_key="3d")

        # Caso 1: 1ª tentativa no Gemini falha HookValidationError; 2ª no MESMO provedor (Gemini) passa!
        gemini_calls = {"n": 0}
        cf_calls = {"n": 0}

        def fake_gemini_retry_ok(*args, **kwargs):
            gemini_calls["n"] += 1
            if gemini_calls["n"] == 1:
                raise HookValidationError("gancho longo demais")
            return valid_script, "gemini (test)"

        def fake_cf(*args, **kwargs):
            cf_calls["n"] += 1
            return valid_script, "cloudflare (test)"

        with (
            mock.patch.object(sg, "_generate_with_gemini", side_effect=fake_gemini_retry_ok),
            mock.patch.object(sg, "_generate_with_cloudflare_llm", side_effect=fake_cf),
        ):
            out, provider = generate_script("Davi", cfg)
        self.assertEqual(provider, "gemini (test)")
        self.assertEqual(gemini_calls["n"], 2)
        self.assertEqual(cf_calls["n"], 0)
        self.assertEqual(out.title, valid_script.title)

        # Caso 2: 2 tentativas seguidas no Gemini falham HookValidationError -> cai para Cloudflare
        gemini_calls["n"] = 0
        cf_calls["n"] = 0

        def fake_gemini_always_bad(*args, **kwargs):
            gemini_calls["n"] += 1
            raise HookValidationError("gancho inválido")

        with (
            mock.patch.object(sg, "_generate_with_gemini", side_effect=fake_gemini_always_bad),
            mock.patch.object(sg, "_generate_with_cloudflare_llm", side_effect=fake_cf),
        ):
            _out2, provider2 = generate_script("Davi", cfg)
        self.assertEqual(provider2, "cloudflare (test)")
        self.assertEqual(gemini_calls["n"], 2)
        self.assertEqual(cf_calls["n"], 1)


class HookRotationAndPersistenceTest(unittest.TestCase):
    def test_pick_hook_formula_avoids_recent_in_history_and_batch_scripts(self) -> None:
        all_names = [f["name"] for f in HOOK_FORMULAS]
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            out_dir.mkdir(parents=True)
            cfg = AppConfig.from_env(env_path=Path("/nonexistent/.env"))
            cfg.output_dir = out_dir

            # 3 fórmulas já registradas no historico.json
            hist_path = out_dir / "historico.json"
            for idx, fname in enumerate(all_names[:3]):
                record_topic_history(
                    history_path=hist_path,
                    topic=f"Tema {idx}",
                    title=f"Título {idx}",
                    bible_reference="Gênesis 1:1",
                    style="3d",
                    video_path=out_dir / f"v_{idx}" / "video_final.mp4",
                    hook_formula=fname,
                    opening_hook="Ele estava morto havia quatro dias.",
                )

            # + 2 fórmulas em script.json de lote semanal ainda não renderizado
            for idx, fname in enumerate(all_names[3:5], start=3):
                batch_dir = out_dir / f"lote_2026122{idx}_1900"
                batch_dir.mkdir(parents=True)
                (batch_dir / "script.json").write_text(
                    json.dumps({"title": f"Lote {idx}", "hook_formula": fname, "scenes": []}),
                    encoding="utf-8",
                )

            # Só sobrou all_names[5] nunca usada -> tem que escolher exatamente ela!
            picked = pick_hook_formula(cfg)
            self.assertEqual(picked["name"], all_names[5])

            # Agora grava a 6ª fórmula também (todas 6 usadas); a mais antiga deve ser escolhida!
            last_dir = out_dir / "lote_20261229_1900"
            last_dir.mkdir(parents=True)
            sfile = last_dir / "script.json"
            sfile.write_text(
                json.dumps({"title": "Lote 5", "hook_formula": all_names[5], "scenes": []}),
                encoding="utf-8",
            )
            # Garante mtime recente para os lotes em relação ao histórico
            now = time.time()
            for offset, sub in enumerate(sorted(out_dir.iterdir())):
                sf = sub / "script.json"
                if sf.is_file():
                    os.utime(sf, (now + 100 + offset, now + 100 + offset))

            # A mais antiga no historico.json é all_names[0] (inserida primeiro, foi para o fim da lista)
            picked_next = pick_hook_formula(cfg)
            self.assertEqual(picked_next["name"], all_names[0])

    def test_hook_formula_and_opening_hook_roundtrip_script_json_and_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = VideoScript(
                topic="Lázaro",
                title="Quatro Dias no Sepulcro",
                description="Milagre",
                hashtags=["#biblia"],
                visual_style="3d",
                bible_reference="João 11:38-44",
                character_anchor="bearded man",
                narrative_angle="Virada Inexplicável + In Media Res",
                hook_formula="Virada Inexplicável",
                opening_hook="Ele estava morto havia quatro dias.",
                scenes=[
                    Scene(
                        index=1,
                        narration="Ele estava morto havia quatro dias. Até uma única voz ecoar lá fora.",
                        image_prompt="tomb",
                        stock_query="tomb",
                    )
                ],
            )
            script_path = root / "script.json"
            script_path.write_text(json.dumps(script_to_dict(script, "3d"), ensure_ascii=False), encoding="utf-8")

            loaded = load_script_json(script_path)
            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertEqual(loaded.hook_formula, "Virada Inexplicável")
            self.assertEqual(loaded.opening_hook, "Ele estava morto havia quatro dias.")

            # Compatibilidade com script.json legado sem os campos novos
            legacy_path = root / "legacy_script.json"
            legacy_path.write_text(
                json.dumps(
                    {
                        "title": "Antigo",
                        "scenes": [{"index": 1, "narration": "Oi", "image_prompt": "x", "stock_query": "y"}],
                    }
                ),
                encoding="utf-8",
            )
            legacy = load_script_json(legacy_path)
            self.assertIsNotNone(legacy)
            assert legacy is not None
            self.assertEqual(legacy.hook_formula, "")
            self.assertEqual(legacy.opening_hook, "")

            # Registro no historico.json
            hist_path = root / "historico.json"
            record_topic_history(
                history_path=hist_path,
                topic=loaded.topic,
                title=loaded.title,
                bible_reference=loaded.bible_reference,
                style="3d",
                video_path=root / "v1" / "video_final.mp4",
                hook_formula=loaded.hook_formula,
                opening_hook=loaded.opening_hook,
            )
            hist = json.loads(hist_path.read_text(encoding="utf-8"))
            self.assertEqual(hist[0]["hook_formula"], "Virada Inexplicável")
            self.assertEqual(hist[0]["opening_hook"], "Ele estava morto havia quatro dias.")


if __name__ == "__main__":
    unittest.main()
