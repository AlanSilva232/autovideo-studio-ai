from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VisualStylePreset:
    key: str
    label: str
    llm_guidance: str
    prompt_suffix: str
    prompt_prefix: str = ""


VISUAL_STYLES: dict[str, VisualStylePreset] = {
    "ilustracao": VisualStylePreset(
        key="ilustracao",
        label="Ilustração Bíblica Dourada (estilo Gemini)",
        llm_guidance=(
            "Estilo visual escolhido: ILUSTRAÇÃO BÍBLICA PINTADA CINEMATOGRÁFICA (semi-realista com pinceladas ricas, "
            "raios dourados celestiais, paleta quente de deserto e ouro, composição heroica e inspiradora). "
            "Priorize planos abertos e médios dramáticos (wide shot, medium shot, over-the-shoulder shot) "
            "com personagens em trajes antigos autênticos. Na última cena (Mensagem Final), crie um amanhecer sereno "
            "com nuvens douradas e raios de sol majestosos."
        ),
        prompt_suffix=(
            "stunning semi-realistic biblical digital illustration, painterly brushstrokes, radiant golden sunbeams "
            "breaking through dramatic clouds, warm amber and ancient earth tones, heroic cinematic composition, "
            "authentic ancient Middle Eastern robes and sandals, epic storybook realism, vertical 9:16 framing, "
            "clean proportions, no text, no letters, no watermark"
        ),
    ),
    "realista": VisualStylePreset(
        key="realista",
        label="Cinema Bíblico Ultrarrealista",
        llm_guidance=(
            "Estilo visual escolhido: CINEMA BÍBLICO ULTRARREALISTA (live-action de alto orçamento). "
            "Prefira planos abertos, planos médios e ângulos épicos (wide shot, medium shot, low-angle shot), "
            "mostrando o cenário antigo, roupas de linho/lã, multidões ou natureza dramática. "
            "Evite close-ups extremos de mãos ou rostos muito colados na câmera."
        ),
        prompt_suffix=(
            "epic live-action biblical feature film still, shot on ARRI Alexa 65mm anamorphic lens, "
            "golden volumetric divine sunlight, authentic ancient Middle Eastern linen robes and stone architecture, "
            "dramatic atmospheric depth, crisp natural details, cinema color grading, vertical 9:16 framing, "
            "no modern objects, no text, no watermark"
        ),
    ),
    "3d": VisualStylePreset(
        key="3d",
        label="Animação 3D Cinematográfica (Pixar / DreamWorks)",
        llm_guidance=(
            "Estilo visual escolhido: ANIMAÇÃO 3D CINEMATOGRÁFICA moderna (estilo Pixar / DreamWorks). "
            "Descreva personagens expressivos e estilizados, cenários épicos detalhados, iluminação quente "
            "com raios de luz e partículas douradas no ar, mantendo consistência visual entre todas as cenas."
        ),
        prompt_suffix=(
            "high-budget 3D animated biblical feature film still in modern Pixar and DreamWorks style, "
            "expressive stylized characters with clean crisp faces and eyes, warm golden rim lighting, "
            "volumetric sunbeams and glowing dust particles, rich cloth textures, vibrant cinema palette, "
            "Unreal Engine 5 render quality, vertical 9:16 composition, no text, no watermark"
        ),
    ),
    "pintura": VisualStylePreset(
        key="pintura",
        label="Pintura Épica / Arte Clássica Dramática",
        llm_guidance=(
            "Estilo visual escolhido: PINTURA A ÓLEO ÉPICA DRAMÁTICA (estilo Caravaggio / Rembrandt com concept art). "
            "Descreva composições monumentais com forte contraste claro-escuro, raios celestiais dourados "
            "rompendo nuvens ou sombras e atmosfera solene de obra de museu."
        ),
        prompt_suffix=(
            "masterpiece epic oil painting in dramatic chiaroscuro style of Caravaggio and Rembrandt "
            "blended with modern cinematic concept art, radiant dramatic light rays cutting through deep shadows, "
            "rich brushwork, monumental vertical 9:16 composition, no text, no watermark"
        ),
    ),
    "3d_sombrio": VisualStylePreset(
        key="3d_sombrio",
        label="3D Sombrio (Coraline / Tim Burton Dark)",
        llm_guidance=(
            "Estilo visual escolhido: ANIMAÇÃO 3D SOMBRIA E ATMOSFÉRICA (estilo Coraline / Tim Burton / Pixar Dark). "
            "Descreva personagens 3D estilizados com olhos expressivos e sombras profundas, cenários sinistros com "
            "neblina fria, iluminação azul-meia-noite e lampejos âmbar/vermelho, mantendo o protagonista idêntico nas cenas."
        ),
        prompt_suffix=(
            "dark eerie 3D animated horror feature film still in Coraline and Tim Burton dark Pixar style, "
            "stylized 3D character with expressive haunted eyes, moody midnight blue fog and flickering amber shadows, "
            "atmospheric cinematic lighting, Octane 3D render, vertical 9:16 composition, no text, no watermark"
        ),
    ),
    "terror_gotico": VisualStylePreset(
        key="terror_gotico",
        label="Terror Gótico / Dark Fantasy",
        llm_guidance=(
            "Estilo visual escolhido: TERROR GÓTICO / DARK FANTASY CINEMATOGRÁFICO. "
            "Descreva mansões antigas, corredores escuros, névoa espessa, luz de vela ou luar pálido, "
            "silhuetas inquietantes e contrastes profundos de sombra e terror psicológico (sem gore explícito)."
        ),
        prompt_suffix=(
            "cinematic gothic dark horror fantasy art, eerie moonlit fog, oppressive deep shadows, "
            "flickering candlelight, haunting atmospheric mystery, unsettling surreal mood, "
            "chiaroscuro dark teal and crimson accents, vertical 9:16 composition, no text, no watermark"
        ),
    ),
    "noir": VisualStylePreset(
        key="noir",
        label="Cinema Noir / Suspense & Mistério",
        llm_guidance=(
            "Estilo visual escolhido: CINEMA NOIR / DOCUMENTÁRIO DE SUSPENSE E MISTÉRIO (estilo filme investigativo). "
            "Descreva ruas chuvosas à noite, luzes de poste cortando a névoa, escritórios antigos, arquivos misteriosos, "
            "sombras dramáticas e enquadramentos tensos de thriller cinematográfico."
        ),
        prompt_suffix=(
            "moody neo-noir suspense thriller film still, rain-slicked shadows, dramatic volumetric streetlights "
            "cutting through cold mist, deep cinematic contrast, muted teal and warm amber accents, "
            "35mm cinema lens depth of field, vertical 9:16 framing, no text, no watermark"
        ),
    ),
    "stickman_2d": VisualStylePreset(
        key="stickman_2d",
        label="Cartoon 2D Stickman (Cabeça Branca / Traço Preto)",
        llm_guidance=(
            "Estilo visual escolhido: CARTOON 2D MINIMALISTA STICKMAN / CABEÇA BRANCA (traço preto grosso, cores planas). "
            "REGRAS VISUAIS OBRIGATÓRIAS PARA TODOS OS PERSONAGENS NÃO SAIREM DO PADRÃO:\n"
            "- TODOS OS HUMANOS DA CENA (protagonista, Jesus, reis, guardas, multidão) DEVEM ser descritos INDIVIDUALMENTE "
            "como 'white round-head stickman' vestindo roupa colorida completa (túnica, manto, armadura, capa — nunca stickman "
            "sem roupa!).\n"
            "- PODE adicionar características simples para diferenciar personagens — como barba cartoon simples colada na cabeça branca, "
            "tufo simples de cabelo, coroa, elmo ou véu — mantendo SEMPRE a cabeça redonda branca lisa com olhos de pontinho preto, "
            "boca em traço simples e braços/pernas finos pretos de palito (NUNCA rosto humano, NUNCA pele cor de pele, NUNCA nariz nem orelhas!).\n"
            "  Exemplos certos: 'small white round-head stickman David with tiny hair tuft in blue tunic with sling', "
            "'white round-head stickman Jesus with simple brown cartoon beard in cream robe and blue sash', "
            "'giant white round-head stickman Goliath in bronze armor, helmet and red cape'.\n"
            "- Animais (leão, peixe, ovelha) são cartoon 2D plano com contorno preto grosso (não escreva 'lion stickman').\n"
            "- LEVE ÊNFASE NO CENÁRIO: capriche em scene_setting descrevendo o fundo 2D ilustrado à mão (colinas, tendas antigas, "
            "mar brilhando, barco de madeira, salão com colunas, céu de pôr do sol com nuvens suaves) para dar profundidade à cena."
        ),
        prompt_prefix=(
            "2D flat cartoon illustration with bold thick black ink outlines, "
            "every person is a uniform white round-head stickman wearing full colorful clothes, "
            "blank pure-white circular heads with two tiny black dot eyes, simple line mouth, "
            "and thin black stick arms and legs, "
        ),
        prompt_suffix=(
            "matching blank pure-white circular stickman heads on every character with optional simple flat cartoon beard or hair tuft, "
            "every stickman dressed in colorful flat cel-shaded outfits, richly illustrated hand-drawn 2D scenic background "
            "with warm golden sky and clean black ink outlines, vertical 9:16 framing, clean borderless illustration"
        ),
    ),
}


def get_visual_style(style_key: str) -> VisualStylePreset:
    cleaned = (style_key or "3d").strip().lower()
    if cleaned not in VISUAL_STYLES:
        valid = ", ".join(VISUAL_STYLES.keys())
        raise ValueError(f"Estilo visual inválido '{style_key}'. Use um de: {valid}")
    return VISUAL_STYLES[cleaned]
