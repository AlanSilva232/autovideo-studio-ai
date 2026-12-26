# AutoVideo AI Studio — Estúdio Multi-Nicho & Multi-Idioma 9:16 com Fooocus Colab, Consistência Visual e Piloto Automático

Estúdio completo em Python para criação, localização (PT/EN/ES), renderização e agendamento automático de vídeos verticais **9:16 (`1080×1920`, >62s elegíveis à monetização)** para **YouTube Shorts**, **TikTok** e **Kwai** — com **múltiplos canais/nichos isolados**, **consistência visual de personagens (`FaceSwap` + `ImagePrompt`)**, **reaproveitamento de vídeos prontos para Inglês sem regerar imagens**, **modo Resumir História** e **Fooocus no Google Colab (GPU T4 gratuita)** com cascata de failover.

> **Versão exclusivamente bíblica preservada:** a tag Git `v1.0-biblico` marca o ponto de restauração anterior à evolução multi-nicho.

---

## Principais Recursos

- **Interface Minimalista em 3 Abas ([`web/index.html`](web/index.html)):**
  - **`🎬 Criar`**: alterna entre **🎬 Vídeo Único** (com *Resumir História* e *Opções avançadas*), **📦 Lote Semanal** (Fooocus) e **🌎 Reaproveitar p/ EN** (adaptação de idioma sem regerar imagens).
  - **`📅 Postagens`**: lista todos os **🎵 Pendentes no TikTok** (com botões 1-clique **🌐 TikTok Studio**, **🎵 Enviar API** e **✅ OK**) + **📋 Fila de Agendamentos** filtrável + **🤖 Piloto Automático**.
  - **`⚙️ Canais & Contas`**: gerencia perfis/nichos/idiomas isolados e conexões YouTube/TikTok (com botão **🔍 Testar conexões** ao vivo).
- **Perfis Multi-Nicho & Multi-Idioma (`🇧🇷 pt-BR`, `🇺🇸 en-US`, `🇪🇸 es-ES`):**
  - Crie quantos canais quiser pelo Painel Web (`CRIAR_VIDEO.bat`), cada um com idioma próprio, vozes nativas Edge-TTS, hashtags, CTAs, pasta de vídeos nomeada pelo título, `historico.json`, `agenda.json`, `piloto_config.json` e **contas YouTube/TikTok próprias** em `profiles/<id>/`.
  - O perfil padrão **`biblico` (Contos Religiosos)** preserva integralmente `output/` e `credentials/`.
  - Modelos prontos: **📖 Histórias Bíblicas**, **👻 Terror & Sombrio**, **🕵️ Mistério & Histórias Reais**, **🧠 Autoajuda & Estoicismo** e **✨ Personalizado / Livre**.
  - Vídeos limpos sem marca d'água e com encerramento neutro convidando a seguir o canal, reutilizáveis em qualquer plataforma.
- **🌎 Reaproveitar Vídeos Prontos para Inglês (0 Imagens Regeradas — [`src/video_adapter.py`](src/video_adapter.py)):**
  - Reutiliza as **6 ou 12 imagens já prontas** de qualquer vídeo existente, traduzindo e adaptando o roteiro 1:1 (mantendo sincronia exata cena a cena, referências bíblicas localizadas como *Atos → Acts*, gancho forte e CTA nativo), gerando nova narração Edge-TTS + legendas no idioma de destino em segundos.
  - Suporta seleção em lote (*Só pendentes* / *Todos*), criação automática de perfil `en-US` em 1 clique (`+ 🇺🇸`), alternância automática de vozes e deduplicação via `adapted_from` em `state.json`.
- **Consistência Visual & Fidelidade Literal com a Narração (a imagem mostra exatamente o que é falado):**
  - **Roteiro visual estruturado por cena**: cada cena define `scene_action` (verbo de ação concreto congelado no quadro), `scene_subjects` (todos os personagens citados na narração em ordem de importância), `key_visual` (objeto/evento central obrigatório), `scene_setting` (cenário e luz), `has_protagonist` e `must_not_show` (itens proibidos injetados no negative prompt junto com o bloqueio de "olhando para a câmera" fora de apresentações).
  - **Prompt otimizado para o CLIP**: montado na ordem `scene_action` → `scene_subjects` (forçando ambos no mesmo quadro com relação espacial em cenas de 2+ personagens) → `key_visual` → `scene_setting` + enquadramento 9:16. Shot 1 (plano aberto) e Shot 2 (close nas mãos/expressão de quem executa a ação) compartilham exatamente a mesma ação e personagens.
  - **Validação automática em código (`SceneValidationError`)**: antes de gerar imagens (na criação do roteiro e na adaptação para inglês), rejeita e regenera automaticamente no mesmo provedor se a narração citar um personagem ausente em `scene_subjects`, se `scene_action` for vazio/genérico/sem verbo de ação ou se `key_visual` não aparecer em `scene_action`/`scene_subjects`.
  - **Retrato-âncora (`visuals/character_ref.jpg`) + proteção de 2º personagem**: Fooocus v2 (`FaceSwap` + `ImagePrompt`) e Gemini Multimodal travam o rosto/roupa do protagonista e **reduzem automaticamente o peso do `ImagePrompt` em cenas com 2+ personagens** para nunca apagar ou substituir o segundo personagem (ex.: rei Assuero + rainha Ester). Configurável via `CHARACTER_CONSISTENCY` e `FOOOCUS_CHARACTER_MODE` (`faceswap_ip` | `ip_only` | `off`).
- **Gancho Inicial de Alta Retenção (0–2,5s) com Validação & Rotação:**
  - 6 fórmulas de abertura (*Choque e Contraste*, *Verdade Oculta*, *Decisão Impensável*, *Segundos Antes do Fim*, *Confronto Impossível* e *Virada Inexplicável*) com regra rígida validada em código (**5 a 8 palavras** na 1ª frase + 2ª frase de loop de curiosidade + bloqueio de aberturas proibidas em PT/EN/ES, com retentativa automática no mesmo provedor).
  - Rotação inteligente (`pick_hook_formula`) evitando fórmulas repetidas no `historico.json` e nos `script.json` do lote, gravando `hook_formula` e `opening_hook` em `script.json` e `historico.json`.
- **Modo "Resumir História / Texto Livre":**
  - Cole qualquer conto, resumo de livro/filme, notícia ou roteiro base no Painel Web (ou via `--source-file` no terminal) para a IA adaptar em 6 cenas cinematográficas no tom e idioma do perfil ativo.
- **12 Imagens por Vídeo (`VISUAL_SHOTS_PER_SCENE=2`) & Pipeline 100% Retomável (`state.json`):**
  - Cada uma das 6 cenas gera 2 enquadramentos complementares com crossfade suave (alternável entre **12 imagens** ou **6 imagens** no painel).
  - Roteiros, áudios + timings de palavra (`audio/scene_XX.json`), `character_ref.jpg`, imagens válidas e `video_final.mp4` já prontos são reaproveitados automaticamente se o Colab ou o PC cair.
- **Fooocus no Google Colab (GPU T4 grátis) + Lote Semanal (`📦 Lote Semanal`):**
  - Notebook [`fooocus_colab_api.ipynb`](fooocus_colab_api.ipynb) com ambiente isolado **Python 3.10 (`uv`)**, `--always-normal-vram --unet-in-fp8-e5m2 --clip-in-fp8-e5m2 --vae-in-fp16`, `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, túnel `trycloudflare.com` e auto-reinício do servidor.
  - Gere **7 a 14 vídeos inéditos de uma vez** (alternando vozes do idioma do perfil) e já suba agendado nativamente no YouTube (`publishAt`).
- **5 Climas de Trilha Sonora Instrumental (100% livre de direitos autorais):**
  - `celestial`, `terror`, `tensao`, `calmo` e `epico` — além de suporte a músicas próprias em `assets/music/<clima>/` ou `assets/music/`.
- **Publicação & Agendamento:**
  - **YouTube Shorts** (YouTube Data API v3 com agendamento nativo `publishAt` e `defaultLanguage` por perfil), **TikTok** (Content Posting API v2 com upload em bloco único até 64 MB + fluxo 1-clique para **TikTok Studio** + lista de vídeos pendentes) e **Kwai** (pacote `kwai_pronto.txt`).

---

## Estilos Visuais Disponíveis (`--style`)

| Chave | Estilo | Indicação |
| :--- | :--- | :--- |
| `3d` *(padrão)* | **3D Pixar / Disney** (`sai-3d-model`) | Histórias bíblicas, fábulas e narrativas virais |
| `3d_sombrio` | **3D Sombrio (Coraline / Tim Burton Dark)** | Terror psicológico, lendas urbanas e contos sombrios |
| `terror_gotico` | **Terror Gótico / Dark Fantasy** | Mansões, suspense sobrenatural e mistério obscuro |
| `noir` | **Cinema Noir / Thriller** | Casos reais, investigações e enigmas históricos |
| `ilustracao` | **Ilustração Pintada Dourada** | Storybook épico e narrativas clássicas |
| `realista` | **Cinema Realista 65mm** | Autoajuda, estoicismo e documentários cinematográficos |
| `pintura` | **Pintura a Óleo Épica** | Arte clássica dramática estilo Caravaggio/Rembrandt |

---

## Cascata de Imagens (Failover Automático)

Ordem configurável em `VISUAL_PROVIDER_ORDER`:
1. **`fooocus`** — Fooocus-API no Google Colab GPU T4 (`fooocus_colab_api.ipynb`, grátis, com `FaceSwap` + `ImagePrompt`)
2. **`cloudflare`** — Cloudflare Workers AI (`@cf/black-forest-labs/flux-1-schnell`)
3. **`pollinations`** — Pollinations (`zimage` / `flux`)
4. **`google`** — Google AI (`gemini-3.1-flash-image` multimodal com referência / `imagen`)
5. **`huggingface`** — Hugging Face Inference Providers (`FLUX.1-schnell`)

---

## Instalação Rápida (Windows / PowerShell)

```powershell
# 1. Criar ambiente virtual e instalar dependências
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# 2. Configurar chaves de API
Copy-Item .env.example .env
# Edite o .env e preencha ao menos GEMINI_API_KEY (https://aistudio.google.com/apikey)
```

---

## Como Usar

### 1. Painel Web Minimalista (Recomendado)
Dê duplo clique em **`CRIAR_VIDEO.bat`** (abre `http://127.0.0.1:8765`):
- Troque de canal no seletor do topo ou crie novos perfis (PT/EN/ES) na aba **⚙️ Canais & Contas**.
- Para gerar a semana inteira com **Fooocus no Colab**:
  1. Suba [`fooocus_colab_api.ipynb`](fooocus_colab_api.ipynb) no [Google Colab](https://colab.research.google.com) com **GPU T4**.
  2. Execute a Célula 1 e a Célula 2 e copie o link `https://xxxx.trycloudflare.com`.
  3. Na aba **🎬 Criar**, selecione **📦 Lote Semanal**, cole o link, clique em **🔍 Testar** e depois em **📦 GERAR SEMANA + AGENDAR**.
- Para **reaproveitar seus vídeos já prontos em Inglês** (sem gastar GPU nem regerar imagens):
  1. Na aba **🎬 Criar**, clique em **🌎 Reaproveitar p/ EN** (ou clique em **🌎 Adaptar p/ EN** abaixo do player).
  2. Selecione o canal de origem e o canal de destino em Inglês (ou clique em **`+ 🇺🇸`** para criar automaticamente).
  3. Marque os vídeos pendentes e clique em **🌎 ADAPTAR SELECIONADOS (SEM REGERAR IMAGENS)**.
- Abra a aba **📅 Postagens** para ver todos os vídeos pendentes no TikTok e enviar via API ou agendar em 1 clique no **TikTok Studio**.

### 2. Piloto Automático em Segundo Plano
- **`PILOTO_AUTOMATICO.bat`**: mantém o agendador ativo em segundo plano para todos os perfis configurados.
- Guia detalhado de OAuth: [`GUIA_CONTAS_YOUTUBE_TIKTOK_KWAI.md`](GUIA_CONTAS_YOUTUBE_TIKTOK_KWAI.md).

### 3. Linha de Comando (CLI)

```powershell
# Gerar vídeo no perfil padrão (3D Pixar, 12 imagens)
.\.venv\Scripts\python.exe main.py "Davi e Golias" --style 3d

# Gerar vídeo em um perfil sombrio específico
.\.venv\Scripts\python.exe main.py --profile contos_sombrios --random

# Resumir uma história a partir de um arquivo .txt no clima de terror
.\.venv\Scripts\python.exe main.py "O Elevador das 3h14" --profile contos_sombrios --source-file historia.txt
```

---

## Testes Automatizados

24 testes unitários sem rede cobrindo pipeline retomável, perfis multi-nicho/multi-idioma, consistência visual (`character_ref.jpg`, `FaceSwap`/`ImagePrompt`, `key_visual`, gancho inicial) e adaptação de vídeos para Inglês:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Segurança (Arquivos Ignorados pelo Git)

O `.gitignore` garante que `.env`, `credentials/`, `output/`, `profiles/` e `.venv/` nunca sejam enviados ao repositório.
