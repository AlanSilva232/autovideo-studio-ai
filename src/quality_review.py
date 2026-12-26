"""Revisão de roteiro e imagens com Gemini. Se a revisão falhar, a geração segue normalmente."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.config import AppConfig


def _ask_gemini_json(config: AppConfig, parts: list[Any]) -> dict[str, Any]:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=config.gemini_api_key)
    contents = [
        types.Part.from_bytes(data=p, mime_type="image/jpeg") if isinstance(p, bytes) else p
        for p in parts
    ]
    response = client.models.generate_content(
        model=config.gemini_model,
        contents=contents,
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.1),
    )
    data = json.loads(response.text or "")
    if not isinstance(data, dict):
        raise ValueError("Resposta de revisão inválida.")
    return data


def review_image(path: Path, prompt: str, config: AppConfig) -> tuple[bool | None, str]:
    """(True, "") aprovada; (False, motivo) reprovada; (None, motivo) não revisada."""
    if not config.gemini_api_key:
        return None, "sem GEMINI_API_KEY"
    instructions = (
        "Revise esta ilustração de um vídeo narrado. Reprove somente por defeito claro: "
        "o protagonista claramente clonado (duas figuras com a mesma roupa, barba e acessórios, "
        "fazendo o papel dele); um corpo com duas cabeças ou membros sobrando; "
        "anacronismo (ex.: cruz cristã antes da crucificação, objetos modernos); "
        "texto ou marca d'água na imagem. "
        "O estilo pode ser de bonecos palito: cabeças redondas brancas, olhos de ponto e corpos "
        "iguais entre personagens diferentes são o estilo, NÃO são defeito. Figurantes parecidos, "
        "inclusive com roupas parecidas, também são aceitáveis. Na dúvida, aprove. "
        f"Descrição pedida: {prompt}\n"
        'Responda em JSON: {"ok": true ou false, "motivo": "curto"}'
    )
    try:
        data = _ask_gemini_json(config, [path.read_bytes(), instructions])
        if not isinstance(data.get("ok"), bool):
            raise ValueError("campo 'ok' ausente")
    except Exception as exc:
        return None, f"revisão indisponível: {exc}"
    return data["ok"], "" if data["ok"] else str(data.get("motivo") or "defeito não descrito")


def review_narrations(
    narrations: list[str], reference: str, language: str, config: AppConfig, source_text: str | None = None
) -> list[str]:
    """Corrige gramática e invenções. Devolve a lista original se não for possível revisar."""
    if not config.gemini_api_key:
        return narrations
    instructions = (
        f"Revise as narrações abaixo (idioma: {language}). Corrija apenas erros de gramática e "
        "afirmações que contradizem ou inventam fatos em relação à fonte. Não invente detalhes "
        "para criar suspense. Mantenha o tamanho e o tom. A primeira frase da primeira cena deve "
        "continuar com 5 a 8 palavras. Frases corretas ficam idênticas.\n"
        f"Fonte: {source_text or reference or 'sem fonte informada; corrija só a gramática'}\n"
        f"Narrações: {json.dumps(narrations, ensure_ascii=False)}\n"
        'Responda em JSON: {"narrations": [...]} com a mesma quantidade de itens.'
    )
    try:
        revised = _ask_gemini_json(config, [instructions]).get("narrations")
    except Exception:
        return narrations
    if (
        not isinstance(revised, list)
        or len(revised) != len(narrations)
        or not all(isinstance(t, str) and t.strip() for t in revised)
    ):
        return narrations
    return [t.strip() for t in revised]
