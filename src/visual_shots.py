from __future__ import annotations

import re

from src.models import Scene, VisualShot
from src.styles import VISUAL_STYLES


# Enquadramentos enxutos para cenas estruturadas (mesma ação e mesmos personagens nos 2 shots;
# só muda o enquadramento — Shot 2 foca no rosto/mãos de quem executa a ação, não num retrato genérico).
STRUCTURED_SHOT_FRAMINGS: tuple[str, ...] = (
    "Wide establishing shot showing full spatial relationship and action, natural candid gaze toward the action",
    "Closer medium close-up shot focusing on the hands and facial expression of whoever executes the action, keeping the same action and interacting subjects visible, same lighting",
    "Dramatic detail shot on the key object and active hands executing the action, same lighting",
    "Over-the-shoulder cinematic angle keeping the same action and subjects interacting, same lighting",
)

STRUCTURED_ENV_FRAMINGS: tuple[str, ...] = (
    "Wide establishing shot showing full monumental scale and environment",
    "Closer dramatic medium shot highlighting the central visual action and focal object, same lighting",
    "Dramatic low-angle cinematic detail of the key landmark and atmosphere, same lighting",
    "Alternate sweeping cinematic perspective of the same location and lighting",
)

# Enquadramentos enxutos para o estilo stickman_2d: menos foco em detalhes faciais e leve ênfase no cenário ilustrado
STICKMAN_SHOT_FRAMINGS: tuple[str, ...] = (
    "Wide scenic 2D framing showcasing the full illustrated environment and characters' action together",
    "Medium 2D framing slightly closer on the action and simple cartoon expressions while keeping the illustrated scenery richly visible",
    "Dynamic 2D angle highlighting the key object and surrounding scenery",
    "Alternate wide 2D perspective showing the same action and illustrated landscape",
)

# Enquadramentos legados (para script.json antigos sem scene_action/scene_subjects)
SHOT_FRAMINGS: tuple[str, ...] = (
    "Wide establishing shot showing the full scene and main subject",
    "Closer medium close-up shot showing the character's reaction with the scene subject still visible, same lighting",
    "Dramatic detail shot highlighting the key object, action, or expression, same lighting",
    "Over-the-shoulder cinematic angle showing the subject and environment, same lighting",
)

ENVIRONMENT_SHOT_FRAMINGS: tuple[str, ...] = (
    "Wide establishing shot showing full monumental scale and environment",
    "Closer dramatic medium shot highlighting the central visual subject, same lighting",
    "Dramatic low-angle cinematic detail of the key landmark and atmosphere, same lighting",
    "Alternate sweeping cinematic perspective of the same scene and lighting",
)

MIN_SHOTS_PER_SCENE = 1
MAX_SHOTS_PER_SCENE = 4

_LEADING_FRAMING_RE = re.compile(
    r"^(?:a\s+)?(?:(?:epic|dramatic|cinematic|dynamic|intense|serene|peaceful|majestic|moody|wide|closer|close-up|closeup|medium|medium-wide|full|low-angle|high-angle|over-the-shoulder|action|establishing|panoramic|atmospheric)\s+){1,5}"
    r"(?:shot|view|angle|frame|still|scene|portrait)\s+(?:of|featuring|showing)\s+(?:the\s+)?",
    re.IGNORECASE,
)

_ANCHOR_PLACEHOLDER_RE = re.compile(
    r"\b(?:as\s+described\s+in|from\s+the|from|in\s+the|in|per)\s+character_anchor\b|\bcharacter_anchor\b",
    re.IGNORECASE,
)

_NON_HUMAN_OBJECT_RE = re.compile(
    r"\b(?:sun|sunrise|sunset|sunbeams|valley|landscape|sky|clouds|mountain|mountains|hills|"
    r"sea|ocean|waves|river|water|desert|forest|city|village|street|hall|corridor|palace|temple|"
    r"window|door|doors|gate|wall|walls|pit|cistern|cave|cavern|ark|boat|ship|vessel|elevator|"
    r"stone|stones|rock|seal|chains|shackles|scepter|sword|sling|staff|torch|torches|fire|flames|"
    r"furnace|lion|lions|fish|whale|sheep|dove|bird|horse|serpent|snake|bread|scroll|parchment|table)\b",
    re.IGNORECASE,
)

_HUMAN_SUBJECT_RE = re.compile(
    r"\b(?:stickman|stickmen|stick[\s-]?figure|man|men|woman|women|boy|girl|child|children|person|people|"
    r"human|crowd|onlookers|king|queen|prince|princess|warrior|soldier|soldiers|guard|guards|jailer|"
    r"centurion|fisherman|fishermen|shepherd|prophet|priest|bishop|disciple|disciples|apostle|apostles|"
    r"family|mother|father|daughter|son|sister|brother|giant|monarch|pharaoh|angel|watchman|keeper|"
    r"jesus|christ|peter|paul|silas|david|goliath|daniel|noah|moses|esther|ahasuerus|elijah|elisha|"
    r"abraham|isaac|jacob|joseph|lazarus|jonah|ruth|naomi|benaiah|gideon|joshua|nicholas|nicolau|"
    r"darius|nebuchadnezzar|mary|martha|zacchaeus|bartimaeus|solomon|samuel|saul|abigail|deborah|rahab)\b",
    re.IGNORECASE,
)


_STICKMAN_BARE_PERSON_RE = re.compile(
    r"(?<!stickman\s)(?<!stickmen\s)(?<!round-head\s)\b("
    r"Jesus|Christ|Peter|Paul|Silas|David|Goliath|Daniel|Noah|Moses|Esther|Ahasuerus|"
    r"Elijah|Elisha|Abraham|Isaac|Jacob|Joseph|Lazarus|Jonah|Ruth|Naomi|Benaiah|"
    r"Gideon|Joshua|Nicholas|Darius|Nebuchadnezzar|Solomon|Samuel|Saul|Mary|Martha|"
    r"King|Queen|Pharaoh|Bishop|Prophet|Fisherman|Shepherd|Warrior|Guard|Guards|Soldier|Soldiers"
    r")\b"
)


def _normalize_stickman_text(text: str) -> str:
    """Padroniza termos em stickman_2d: trava todo humano como stickman cabeça-branca e protege barbas como cartoon simples."""
    cleaned = " ".join((text or "").split()).strip(" ,.")
    if not cleaned:
        return cleaned
    cleaned = re.sub(
        r"\b(lion|lions|fish|whale|sheep|dove|horse|wolf|bear)\s+stickman\b",
        r"2D cartoon \1",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"\bbearded\b",
        "white round-head stickman with simple flat cartoon beard",
        cleaned,
        flags=re.IGNORECASE,
    )
    if re.search(r"\bbeard\b", cleaned, flags=re.IGNORECASE) and "cartoon" not in cleaned.lower():
        cleaned = re.sub(
            r"\b((?:simple|short|long|brown|white|black|gray|grey|flat)\s+)*beard\b",
            lambda m: f"simple flat cartoon {m.group(0).strip()} drawn on white circle head",
            cleaned,
            count=1,
            flags=re.IGNORECASE,
        )
    # Garante que nomes/papéis humanos dentro de scene_action (ex.: 'Jesus', 'Peter', 'King')
    # não apareçam soltos sem 'stickman' antes (evita o modelo desenhar humano normal no meio dos stickmen!)
    cleaned = _STICKMAN_BARE_PERSON_RE.sub(r"stickman \1", cleaned)
    # Evita duplicações tipo 'stickman King stickman Darius' -> 'stickman King Darius'
    cleaned = re.sub(
        r"\b(stickman\s+(?:King|Queen|Bishop|Prophet|Pharaoh))\s+stickman\s+",
        r"\1 ",
        cleaned,
        flags=re.IGNORECASE,
    )
    return cleaned


def _normalize_stickman_subject(subject: str) -> str:
    """Garante que TODO personagem humano em stickman_2d receba trava explícita de cabeça redonda branca + roupa."""
    cleaned = _normalize_stickman_text(subject)
    if not cleaned:
        return cleaned

    low = cleaned.lower()
    if "2d cartoon " in low and not _HUMAN_SUBJECT_RE.search(cleaned):
        return cleaned
    if not _HUMAN_SUBJECT_RE.search(cleaned):
        return cleaned

    if "white round-head" in low:
        return cleaned
    if re.search(r"\bstick[\s-]?figure\b|\bstickman\b|\bstickmen\b", low):
        return re.sub(
            r"\b(?:stick[\s-]?figure|stickman|stickmen)\b",
            "white round-head stickman",
            cleaned,
            count=1,
            flags=re.IGNORECASE,
        )
    return f"white round-head stickman {cleaned}"

_NOISE_SUFFIX_RE = re.compile(
    r",?\s*(?:vertical\s+9:16\s+(?:composition|framing)|no\s+text|no\s+letters|no\s+watermark|no\s+modern\s+objects)",
    re.IGNORECASE,
)

_INTRO_NARRATION_RE = re.compile(
    r"\b(?:o\s+nome\s+dele\s+era|o\s+nome\s+dela\s+era|chamava-se|his\s+name\s+was|her\s+name\s+was|su\s+nombre\s+era)\b",
    re.IGNORECASE,
)

_STOPWORDS_EN = {
    "with", "wearing", "from", "that", "this", "into", "over", "under", "around", "about",
    "young", "older", "elderly", "years", "holding", "carrying", "looking", "very", "dark",
    "light", "long", "short", "warm", "deep", "ancient", "hebrew", "biblical", "modern",
}


def clamp_shots_per_scene(value: int | str | None, default: int = 2) -> int:
    """Valida VISUAL_SHOTS_PER_SCENE sem derrubar o pipeline por typo no .env."""
    try:
        parsed = int(value) if value is not None and str(value).strip() != "" else int(default)
    except (TypeError, ValueError):
        parsed = int(default)
    return max(MIN_SHOTS_PER_SCENE, min(MAX_SHOTS_PER_SCENE, parsed))


def _strip_leading_framing(prompt: str) -> str:
    """Remove prefixos de plano de câmera do roteiro para evitar conflito com o enquadramento do shot."""
    cleaned = " ".join((prompt or "").split()).strip()
    stripped = _LEADING_FRAMING_RE.sub("", cleaned, count=1).strip()
    return stripped or cleaned


def _anchor_tokens(anchor: str) -> list[str]:
    return list(
        dict.fromkeys(
            w for w in re.findall(r"[a-zA-Z]{4,}", (anchor or "").lower()) if w not in _STOPWORDS_EN
        )
    )


def _anchor_already_covered(prompt: str, anchor: str) -> bool:
    a = (anchor or "").strip().lower()
    if not a:
        return True
    p_low = (prompt or "").lower()
    if a in p_low:
        return True
    tokens = _anchor_tokens(a)
    if not tokens:
        return True
    matched = sum(1 for tok in tokens if tok in p_low)
    needed = min(4, max(2, (len(tokens) + 1) // 2))
    return matched >= needed


def _clean_prompt_placeholders(prompt: str, anchor: str) -> str:
    cleaned = " ".join((prompt or "").split()).strip()
    if not cleaned or not _ANCHOR_PLACEHOLDER_RE.search(cleaned):
        return cleaned
    clean_anchor = " ".join((anchor or "").split()).strip().rstrip(".")
    without = _ANCHOR_PLACEHOLDER_RE.sub("", cleaned)
    rep = "" if (not clean_anchor or _anchor_already_covered(without, clean_anchor)) else f"({clean_anchor})"
    out = _ANCHOR_PLACEHOLDER_RE.sub(rep, cleaned)
    out = re.sub(r"\s+,", ",", out)
    out = re.sub(r",\s*,+", ",", out)
    return re.sub(r"\s+", " ", out).strip()


def build_shot_negative_prompt(scene: Scene, *, is_intro_scene: bool = False, style_key: str = "") -> str:
    """Monta os termos negativos específicos da cena (must_not_show + anti-olhar-para-câmera + bloqueios de estilo)."""
    neg_items: list[str] = []
    seen: set[str] = set()

    def _add(item: str) -> None:
        cleaned = " ".join((item or "").split()).strip(" ,.")
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            neg_items.append(cleaned)

    for forbidden in (getattr(scene, "must_not_show", None) or []):
        _add(str(forbidden))

    if (style_key or "").strip().lower() == "stickman_2d":
        for item in (
            "normal human face",
            "peach skin",
            "human skin tone",
            "nose",
            "ears",
            "naked stickman",
            "unclothed stick figure",
            "3d render",
        ):
            _add(item)

    if not is_intro_scene:
        _add("looking at camera")
        _add("staring directly at viewer")
        _add("static solo portrait pose")

    return ", ".join(neg_items)


def expand_scene_to_shots(
    scene: Scene,
    shots_per_scene: int = 2,
    character_anchor: str = "",
    style_key: str = "",
) -> list[VisualShot]:
    """Deriva os shots de uma cena priorizando no CLIP:
    1) scene_action -> 2) scene_subjects (+ character_anchor se has_protagonist) -> 3) key_visual -> 4) scene_setting, estilo e enquadramento 9:16.

    Mantém 100% de compatibilidade com script.json legados sem scene_action/scene_subjects.
    """
    count = clamp_shots_per_scene(shots_per_scene)
    preset = VISUAL_STYLES.get((style_key or "").strip().lower())
    style_prefix = (preset.prompt_prefix.strip(" ,.") if (preset and preset.prompt_prefix) else "")
    style_suffix = (preset.prompt_suffix.strip(" ,.") if (preset and preset.prompt_suffix) else "")
    anchor = " ".join((character_anchor or "").split()).strip().rstrip(".")
    key_visual = " ".join((getattr(scene, "key_visual", "") or "").split()).strip().rstrip(" ,.")
    scene_action = _clean_prompt_placeholders(getattr(scene, "scene_action", "") or "", anchor).rstrip(" ,.")
    scene_subjects = [
        _clean_prompt_placeholders(str(s), anchor).rstrip(" ,.")
        for s in (getattr(scene, "scene_subjects", None) or [])
        if str(s).strip()
    ]
    scene_setting = " ".join((getattr(scene, "scene_setting", "") or "").split()).strip().rstrip(" ,.")
    must_not_show = [
        " ".join(str(x).split()).strip(" ,.")
        for x in (getattr(scene, "must_not_show", None) or [])
        if str(x).strip()
    ]
    has_protagonist = bool(getattr(scene, "has_protagonist", True))
    is_intro = bool(
        len(scene_subjects) <= 1
        and _INTRO_NARRATION_RE.search(scene.narration or "")
    )
    shot_neg = build_shot_negative_prompt(scene, is_intro_scene=is_intro, style_key=style_key)

    # Caminho estruturado (novo): ordem otimizada para CLIP
    if scene_action or scene_subjects:
        is_stickman = (style_key or "").strip().lower() == "stickman_2d"
        if is_stickman and has_protagonist:
            framings = STICKMAN_SHOT_FRAMINGS
        else:
            framings = STRUCTURED_SHOT_FRAMINGS if has_protagonist else STRUCTURED_ENV_FRAMINGS
        shots: list[VisualShot] = []
        for shot_index in range(1, count + 1):
            framing = framings[(shot_index - 1) % len(framings)]
            parts: list[str] = []

            # Prefixo de estilo (quando o estilo exige trava forte no início do CLIP, ex.: stickman_2d)
            if style_prefix:
                parts.append(style_prefix)

            # 1) Ação exata primeiro (frase principal no topo do CLIP!)
            if scene_action:
                parts.append(_normalize_stickman_text(scene_action) if is_stickman else scene_action)

            # 2) Personagens/sujeitos na ordem de importância, forçando interação no mesmo quadro se >= 2
            if scene_subjects:
                render_subjects = (
                    [_normalize_stickman_subject(s) for s in scene_subjects]
                    if is_stickman
                    else scene_subjects
                )
                if len(render_subjects) >= 2:
                    joined_subjects = " and ".join(render_subjects)
                    if is_stickman:
                        parts.append(
                            f"both characters drawn as matching white round-head stickmen wearing clothes in the same frame: {joined_subjects}"
                        )
                    else:
                        parts.append(
                            f"both subjects clearly visible in the same frame interacting face to face: {joined_subjects}"
                        )
                else:
                    parts.append(render_subjects[0])

            # Mantém character_anchor somente quando has_protagonist=True e ainda não coberto
            # No stickman_2d, evita poluir o prompt se a cena já descreveu os personagens
            so_far = " ".join(parts)
            if has_protagonist and anchor and not _anchor_already_covered(so_far, anchor):
                if not is_stickman or not scene_subjects:
                    parts.append(anchor)

            # 3) key_visual reforçado (apenas se ainda não coberto)
            if key_visual and not _anchor_already_covered(" ".join(parts), key_visual):
                parts.append(f"clearly showing {key_visual}")
            elif key_visual and key_visual.lower() not in " ".join(parts).lower() and not is_stickman:
                parts.append(f"focusing on {key_visual}")

            # 4) Cenário (com leve ênfase no stickman_2d), estilo, luz e enquadramento 9:16
            if scene_setting:
                if is_stickman:
                    parts.append(f"richly illustrated 2D scenery of {scene_setting}")
                else:
                    parts.append(scene_setting)
            parts.append(framing)
            if style_suffix:
                parts.append(style_suffix)
            else:
                parts.append("vertical 9:16 composition, no text, no watermark")

            shots.append(
                VisualShot(
                    scene_index=scene.index,
                    shot_index=shot_index,
                    image_prompt=", ".join(p.strip(" ,.") for p in parts if p.strip(" ,.")) + ".",
                    stock_query=scene.stock_query,
                    narration=scene.narration,
                    has_protagonist=has_protagonist,
                    key_visual=key_visual,
                    scene_subjects=list(scene_subjects),
                    scene_action=scene_action,
                    scene_setting=scene_setting,
                    must_not_show=list(must_not_show),
                    negative_prompt=shot_neg,
                )
            )
        return shots

    # Caminho legado (compatibilidade com script.json antigos sem scene_action/scene_subjects)
    base_prompt = _clean_prompt_placeholders(scene.image_prompt or "", anchor)
    body_prompt = _strip_leading_framing(base_prompt)
    body_prompt = _NOISE_SUFFIX_RE.sub("", body_prompt)
    body_prompt = re.sub(r",\s*,+", ",", body_prompt).strip(" ,.")

    framings = SHOT_FRAMINGS if has_protagonist else ENVIRONMENT_SHOT_FRAMINGS
    need_anchor = bool(has_protagonist and anchor and not _anchor_already_covered(body_prompt, anchor))

    shots = []
    for shot_index in range(1, count + 1):
        framing = framings[(shot_index - 1) % len(framings)]
        parts = ([style_prefix] if style_prefix else []) + [framing]
        if key_visual:
            parts.append(f"clearly showing {key_visual}")
        if need_anchor:
            parts.append(anchor)
        if body_prompt:
            parts.append(body_prompt)
        if style_suffix and style_suffix.lower() not in (body_prompt or "").lower():
            parts.append(style_suffix)
        else:
            parts.append("vertical 9:16 composition, no text, no watermark")

        shots.append(
            VisualShot(
                scene_index=scene.index,
                shot_index=shot_index,
                image_prompt=", ".join(p.strip(" ,.") for p in parts if p.strip(" ,.")) + ".",
                stock_query=scene.stock_query,
                narration=scene.narration,
                has_protagonist=has_protagonist,
                key_visual=key_visual,
                scene_subjects=list(scene_subjects),
                scene_action=scene_action,
                scene_setting=scene_setting,
                must_not_show=list(must_not_show),
                negative_prompt=shot_neg,
            )
        )
    return shots


def expand_scenes_to_shots(
    scenes: list[Scene],
    shots_per_scene: int = 2,
    character_anchor: str = "",
    style_key: str = "",
) -> list[VisualShot]:
    shots: list[VisualShot] = []
    for scene in scenes:
        shots.extend(expand_scene_to_shots(scene, shots_per_scene, character_anchor, style_key=style_key))
    return shots
