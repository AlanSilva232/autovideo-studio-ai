"""Testes sem rede do pipeline retomável, 12 imagens/vídeo, slots semanais e agenda.

Rodar: python -m unittest discover -s tests -v
Não chama APIs, não usa .env e não posta nada.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from PIL import Image

from src.batch_generator import _find_or_build_batch_dir, build_weekly_slots
from src.config import AppConfig
from src.models import Scene, SceneAsset, SceneAudio, VideoScript
from src.pipeline import load_script_json, prepare_video_project, script_to_dict
from src.scheduler import upsert_batch_schedule_item
from src.visual_generator import collect_existing_visuals, generate_visuals
from src.visual_shots import clamp_shots_per_scene, expand_scenes_to_shots
from src.visual_slots import build_visual_slots


def make_script() -> VideoScript:
    return VideoScript(
        topic="Daniel na cova dos leões (Daniel 6:16-23)",
        title="Daniel e os Leões",
        description="História de fé",
        hashtags=["#biblia"],
        visual_style="3d",
        bible_reference="Daniel 6:16-23",
        character_anchor="young Hebrew prophet with dark beard and cream tunic",
        scenes=[
            Scene(
                index=i,
                narration=f"Narração da cena {i}.",
                image_prompt=f"Daniel in the lions den, moment {i}, ancient Babylon",
                stock_query="lions den",
            )
            for i in range(1, 7)
        ],
    )


def make_config(output_dir: Path) -> AppConfig:
    config = AppConfig.from_env(env_path=Path("/nonexistent/.env"))
    config.output_dir = output_dir
    config.visual_shots_per_scene = 2
    return config


def write_image(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (180, 320), color=(120, 80, 40)).save(path, format="JPEG")


class VisualShotsTest(unittest.TestCase):
    def test_expand_6_scenes_x_2_shots_is_12(self) -> None:
        script = make_script()
        shots = expand_scenes_to_shots(script.scenes, 2, script.character_anchor)
        self.assertEqual(len(shots), 12)
        self.assertEqual(
            [(s.scene_index, s.shot_index) for s in shots[:4]],
            [(1, 1), (1, 2), (2, 1), (2, 2)],
        )
        self.assertIn("Wide establishing shot", shots[0].image_prompt)
        self.assertIn("medium close-up", shots[1].image_prompt)
        self.assertIn(script.character_anchor, shots[0].image_prompt)
        self.assertEqual(shots[0].filename, "scene_01_shot_01.jpg")
        self.assertEqual(shots[1].filename, "scene_01_shot_02.jpg")

    def test_clamp_shots_per_scene(self) -> None:
        self.assertEqual(clamp_shots_per_scene(None), 2)
        self.assertEqual(clamp_shots_per_scene("2"), 2)
        self.assertEqual(clamp_shots_per_scene(0), 1)
        self.assertEqual(clamp_shots_per_scene(99), 4)
        self.assertEqual(clamp_shots_per_scene("abc"), 2)


class VisualSlotsTest(unittest.TestCase):
    def test_slots_split_scene_duration_between_shots(self) -> None:
        audios = [
            SceneAudio(scene_index=i, audio_path=Path(f"a{i}.mp3"), duration=10.0)
            for i in range(1, 7)
        ]
        assets = [
            SceneAsset(
                scene_index=scene,
                media_path=Path(f"scene_{scene:02d}_shot_{shot:02d}.jpg"),
                media_type="image",
                provider="existing",
                shot_index=shot,
            )
            for scene in range(1, 7)
            for shot in (1, 2)
        ]
        slots, adjusted, total = build_visual_slots(
            assets, audios, scene_pause_seconds=0.0, end_hold_seconds=2.0
        )
        self.assertEqual(len(slots), 12)
        self.assertEqual(len(adjusted), 6)
        self.assertAlmostEqual(total, 62.0)
        self.assertAlmostEqual(slots[0].start, 0.0)
        self.assertAlmostEqual(slots[0].end, 5.0)
        self.assertAlmostEqual(slots[1].start, 5.0)
        self.assertAlmostEqual(slots[1].end, 10.0)
        self.assertAlmostEqual(slots[-1].end, 62.0)

    def test_slots_reject_missing_scene_visual(self) -> None:
        audios = [SceneAudio(scene_index=1, audio_path=Path("a.mp3"), duration=5.0)]
        with self.assertRaises(ValueError):
            build_visual_slots([], audios)


class WeeklyBatchSlotsTest(unittest.TestCase):
    def test_build_14_future_slots_and_resume_dir(self) -> None:
        start = (date.today() + timedelta(days=2)).isoformat()
        slots = build_weekly_slots(start, days=7, daily_times="12:00,19:00")
        self.assertEqual(len(slots), 14)
        self.assertEqual(slots[0].strftime("%H:%M"), "12:00")
        self.assertEqual(slots[-1].strftime("%H:%M"), "19:00")

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            named = out / "lote_20261220_1900_daniel-e-os-leoes"
            named.mkdir()
            found = _find_or_build_batch_dir(out, "lote_20261220_1900")
            self.assertEqual(found, named)


class ResumeTest(unittest.TestCase):
    def test_prepare_reuses_existing_script_without_ai(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "output"
            project = output / "lote_20261214_1200"
            project.mkdir(parents=True)
            script = make_script()
            (project / "script.json").write_text(
                json.dumps(script_to_dict(script, "3d"), ensure_ascii=False),
                encoding="utf-8",
            )
            config = make_config(output)
            loaded, llm_used, _path = prepare_video_project(
                topic=None, config=config, project_dir=project
            )
            self.assertEqual(llm_used, "existing")
            self.assertEqual(loaded.title, script.title)
            self.assertEqual(len(loaded.scenes), 6)
            state = json.loads((project / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["stages"]["script"]["status"], "done")
            self.assertTrue(state["stages"]["script"]["reused"])

    def test_old_script_json_still_loads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "script.json"
            path.write_text(
                json.dumps(
                    {
                        "topic": "Tema antigo",
                        "title": "Título antigo",
                        "scenes": [
                            {"index": 1, "narration": "Oi", "image_prompt": "x", "stock_query": "y"}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            script = load_script_json(path)
            self.assertIsNotNone(script)
            assert script is not None
            self.assertEqual(script.character_anchor, "")
            self.assertEqual(len(script.scenes), 1)

    def test_generate_visuals_only_existing_skips_done_and_reports_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "output"
            project = output / "video"
            script = make_script()
            config = make_config(output)
            for scene in range(1, 7):
                for shot in (1, 2):
                    write_image(project / "visuals" / f"scene_{scene:02d}_shot_{shot:02d}.jpg")

            assets = generate_visuals(
                script.scenes,
                project,
                config,
                character_anchor=script.character_anchor,
                only_existing=True,
            )
            self.assertEqual(len(assets), 12)
            self.assertTrue(all(a.provider == "existing" for a in assets))

            (project / "visuals" / "scene_06_shot_02.jpg").unlink()
            existing, missing = collect_existing_visuals(
                script.scenes, project, config, script.character_anchor
            )
            self.assertEqual(len(existing), 11)
            self.assertEqual([m.filename for m in missing], ["scene_06_shot_02.jpg"])
            with self.assertRaises(RuntimeError):
                generate_visuals(
                    script.scenes,
                    project,
                    config,
                    character_anchor=script.character_anchor,
                    only_existing=True,
                )


class AgendaDedupeTest(unittest.TestCase):
    def test_upsert_batch_item_does_not_duplicate_slot_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            agenda = Path(tmp) / "agenda.json"
            kwargs = dict(
                scheduled_at="2026-12-14T12:00",
                platforms=["youtube", "tiktok"],
                folder="lote_20261214_1200_daniel-e-os-leoes",
                slot_key="2026-12-14_12:00",
                topic="Daniel",
                title="Daniel e os Leões",
                agenda_path=agenda,
            )
            item1, action1 = upsert_batch_schedule_item(**kwargs)
            item2, action2 = upsert_batch_schedule_item(**kwargs)
            self.assertEqual(action1, "created")
            self.assertEqual(action2, "updated")
            self.assertEqual(item1["id"], item2["id"])
            items = json.loads(agenda.read_text(encoding="utf-8"))
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["folder"], "lote_20261214_1200_daniel-e-os-leoes")


class OpeningFrameTest(unittest.TestCase):
    def test_video_opens_without_black_screen_at_frame_zero(self) -> None:
        import wave
        import numpy as np
        from PIL import Image
        from moviepy import VideoFileClip
        from src.config import AppConfig
        from src.video_composer import compose_video

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            img_path = tmp_path / "scene_01_shot_01.jpg"
            Image.new("RGB", (360, 640), color=(235, 195, 110)).save(img_path, format="JPEG", quality=92)

            wav_path = tmp_path / "scene_01.wav"
            with wave.open(str(wav_path), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(22050)
                wf.writeframes(b"\x00\x00" * 22050)

            cfg = AppConfig.from_env()
            cfg.video_width = 180
            cfg.video_height = 320
            cfg.video_fps = 12
            cfg.music_enabled = False
            cfg.show_top_badge = False
            cfg.show_watermark = False

            out_mp4 = tmp_path / "video_final.mp4"
            out_srt = tmp_path / "legendas.srt"
            compose_video(
                scene_assets=[SceneAsset(scene_index=1, shot_index=1, media_path=img_path, media_type="image", provider="test")],
                scene_audios=[SceneAudio(scene_index=1, audio_path=wav_path, duration=1.0)],
                output_video_path=out_mp4,
                srt_output_path=out_srt,
                config=cfg,
            )

            clip = VideoFileClip(str(out_mp4))
            try:
                first_frame = clip.get_frame(0.0)
                top_half_mean = float(np.mean(first_frame[: first_frame.shape[0] // 2]))
                self.assertGreater(top_half_mean, 120.0, "Frame 0 não deve começar em tela preta.")
            finally:
                clip.close()


class StandaloneYouTubePublishTest(unittest.TestCase):
    def test_publish_folder_to_youtube_uploads_and_records_agenda(self) -> None:
        from unittest import mock
        from src.profiles import ChannelProfile
        from src.scheduler import publish_folder_to_youtube

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_dir = tmp_path / "output"
            folder = out_dir / "20261220_avulso_ester"
            folder.mkdir(parents=True)
            (folder / "video_final.mp4").write_bytes(b"fake-mp4")
            (folder / "script.json").write_text(
                json.dumps(
                    {
                        "topic": "Ester",
                        "title": "A Coragem de Ester",
                        "description": "Ester diante do rei.",
                        "hashtags": ["#biblia", "#shorts"],
                        "bible_reference": "Ester 5:1-2",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            ag_path = tmp_path / "agenda.json"
            ap_path = tmp_path / "autopilot.json"
            cred_dir = tmp_path / "creds"
            prof = ChannelProfile(id="biblico", name="Canal Teste", language="pt-BR")

            fake_upload = mock.Mock(
                return_value={
                    "ok": True,
                    "video_id": "yt12345",
                    "url": "https://youtube.com/shorts/yt12345",
                    "scheduled_natively": False,
                    "publish_at": "",
                }
            )
            with (
                mock.patch("src.scheduler._resolve_profile_ctx", return_value=(prof, out_dir, ag_path, ap_path, cred_dir)),
                mock.patch("src.publishers.youtube_publisher.upload_to_youtube", fake_upload),
            ):
                res = publish_folder_to_youtube("20261220_avulso_ester", profile_id="biblico")

            self.assertTrue(res["ok"])
            self.assertEqual(res["video_id"], "yt12345")
            self.assertEqual(res["url"], "https://youtube.com/shorts/yt12345")
            fake_upload.assert_called_once()
            self.assertEqual(fake_upload.call_args.kwargs["title"], "A Coragem de Ester")
            self.assertEqual(fake_upload.call_args.kwargs["default_language"], "pt-BR")

            saved = json.loads(ag_path.read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0]["folder"], "20261220_avulso_ester")
            self.assertTrue(saved[0]["results"]["youtube"]["ok"])

            with self.assertRaises(ValueError):
                publish_folder_to_youtube("../evil", profile_id="biblico")


if __name__ == "__main__":
    unittest.main()
