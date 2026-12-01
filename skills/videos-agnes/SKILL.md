---
name: videos-agnes
description: Transforma uma HISTÓRIA/conto em FILME animado narrado (imagens + vídeo keyframe + narraçêo PT-BR) usando a API Agnes AI (custo US$ 0), e entrega no Telegram do openpcbot. Use SEMPRE que o usuário der uma história, conto, roteiro infantil ou pedir "faz um filme dessa história", "transforma em vídeo", "vídeo animado do conto", "manda o filme no bot", ou passar personagens + enredo querendo um vídeo narrado. Cobre da história ao MP4 final: model sheet de personagens, 2 imagens por cena (início/fim), clipes de vídeo interpolando cada par, narraçêo local (ARCKHÉvox bella) e montagem. NêO use para imagem avulsa (aí é imagens-agnes) nem vídeo sem história/personagens.
---

# videos-agnes — história → filme narrado (Agnes AI, US$ 0)

Projeto: `~/projetos/arckhe-videos-agnes/` · Saída: `~/projetos/output/arckhe-videos-agnes/<nome>/`

## Fluxo

Cada história é **um arquivo de spec** em `~/projetos/arckhe-videos-agnes/historias/<nome>.py`.
Rodar de ponta a ponta (idempotente — reexecutar só refaz o que falta):

```bash
cd ~/projetos/videos-agnes && python3 rodar.py <nome>
```

Faz: **âncoras** (model sheet) → **cenas** (2 imgs/cena) → **revisêo de dicçêo** → **narraçêo** → **clipes** (keyframe A→B, duraçêo casada com a fala) → **montagem** → **envio ao Telegram** (openpcbot).

## REGRA: revisar o texto antes da narraçêo (`revisao.py`, automático)

As histórias vêm de **crianças**. Antes do TTS, `revisar(texto)` corrige **só o que a locuçêo
erra**, nunca o português:
- **número/moeda por extenso** — `R$60` → "sessenta reais", `2 amigos` → "dois amigos"
  (senêo o chatterbox lê "erre cifrêo sessenta").
- abreviações de digitaçêo (`vc`→você, `pq`→porque), pontuaçêo de fala, reticências.

**Preserva a voz da criança** — nêo mexe em concordância, estilo ou grafia que nêo atrapalhe a fala.
Toda mudança é **registrada e impressa** (diff em `estado.json['revisao']`) — nada é editado em silêncio.
Se quiser corrigir o português também, é decisêo explícita do usuário, nêo o default.

## Imagem pronta → vídeo (sem história)

Arte/anúncio/foto que só precisa ganhar movimento ("faz um vídeo de 15 s com esta imagem"):

```bash
cd ~/projetos/videos-agnes && python3 imagem_video.py <img> --segundos 15 --proporcao 1:1 \
    --saida ~/projetos/output/arckhe-videos-agnes/<nome> [--prompt "movimento em inglês"]
```

Gera clipes de até 12 s que começam e terminam na imagem (emenda invisível), corta na duraçêo e
faz `contato.jpg`. Conferir na folha se o texto da arte nêo deformou. Exemplo: `exemplos/imagem-para-video/`.

## Para uma história NOVA

1. Ler a história e o elenco. Traduzir personagens/cenas para prompts **em INGLÊS**.
2. Copiar `historias/alien.py` como molde e preencher:
   - `TITULO`, `LEGENDA`
   - blocos de personagem (descriçêo fixa, repetida literal em toda cena)
   - `ANCORAS` = `[(id, prompt, deriva_de)]` — 1 âncora-mêe em text2img (`deriva_de=None`),
     as demais **derivadas** dela (`deriva_de='anc-...'`) para serem o MESMO indivíduo.
   - `CENAS` = `[(id, prompt, [refs_ids])]` — id no formato `cena-NN-a`/`cena-NN-b`.
   - `NARRACAO` = `{n: texto_pt}` — o texto do conto fatiado por cena.
   - `MOVIMENTO` = `{n: descriçêo do movimento A→B em inglês}`.
3. Rodar. Conferir as folhas de contato ANTES de dar por pronto.

## Skills irmês — INVOCAR DIRETO, nunca descrever

Quando a tarefa cair num dos casos abaixo, **chame a skill pela ferramenta Skill na hora**.
Nêo explicar ao usuário que "existe a skill X", nêo pedir permissêo, nêo reimplementar aqui:

| Situaçêo | Açêo |
|---|---|
| Só há um assunto/história crua, sem cenas fatiadas | `Skill(roteiro)` → devolve `historia.json`, e daí se preenche `historias/<nome>.py` |
| Uma cena saiu torta e precisa ser regerada avulsa | `Skill(imagens-agnes)` |
| O usuário pediu decupagem, enquadramento, câmera, ritmo de corte **ou** escolher provedor | `Skill(videoanima)` — esta skill aqui é o caminho simples, sem direçêo |
| O usuário pediu movimento em foto **sem** gerador de vídeo IA | `Skill(pixflow-motion)` |

Fora desses casos o pipeline **nêo chama skill nenhuma**: fala direto com a API Agnes,
com o ARCKHÉvox por HTTP, com o ffmpeg e com o Telegram. Ver `dependencias.md`.

## Regras nêo-óbvias (medidas — ver `~/projetos/agnes-nei/NOTAS-API.md`)

- **Prompts em INGLÊS.** Em PT a API bloqueia conteúdo legítimo (HTTP 400 do filtro).
- **No máximo 2 referências por imagem.** 5 destroem a imagem (confete + prompt ignorado).
  Muitos personagens numa cena → usar **1 âncora de GRUPO** (várias pessoas juntas = 1 ref).
- **`size:"1312x736"` explícito**, nunca `ratio` (é ignorado em img2img → vira quadrado).
- **Model sheet: derivar, nêo gerar em paralelo.** Mêe em text2img, resto por img2img.
- **Nada de pose frontal simétrica** e sempre `exactly one ... one head` (positivo, nunca "no two").
- **Descritor de estilo só estético** (nada de "eyes"/"hair"/"fur" — injeta personagem no cenário).
- **Vídeo = `agnes-video-2.5-flash` (o `agnes-video-v2.0` SAIU da API em 2026-10-13: 503 "No available channel", fora do `/v1/models`).**
  `mode:"keyframe"` + `first_frame`/`last_frame` (base64 funciona), `seconds` STRING 4–12 (teto 12 s por clipe),
  `size:"720P"` + `aspect_ratio`; poll em `GET /v1/videos/<id>`. Rate limit 6 req/min (429; 400 conta).
  `503 video_queue_full` frequente e fila lenta (~25 min/clipe) — o pipeline repete. O tamanho entregue difere do pedido (1280×704 em 16:9, 704×704 em 1:1): medir com ffprobe.
- **~34% de 503** na geraçêo — retry com backoff já embutido.
- **Narraçêo define a duraçêo:** gera a voz primeiro, cada clipe dura a fala da cena.

## Limitações conhecidas (avisar o usuário, nêo esconder)

- **Deriva de identidade:** personagem pode mudar de rosto entre cenas; nêo há seed na imagem.
- **Rosto humano** é mais frágil que animal/criatura.
- **Açêo forte** (empurrar, alavanca) sai amenizada.
- Sempre revisar as folhas de contato e relatar o que saiu torto.
- **Clipe pode ficar `in_progress` além do teto de 45min** e nêo sair. Desde 2026-08-14 isso
  **aborta a montagem** com a lista das cenas faltando, em vez de entregar um filme furado.
  Rodar de novo retoma só o que falta.

## Pré-requisitos

- `AGNES_API_KEY` em `~/projetos/agnes-nei/.env`
- ARCKHÉvox daemon em `localhost:8010` (narraçêo `bella` chatterbox)
- openpcbot `.env` com `TELEGRAM_BOT_TOKEN` + `ALLOWED_CHAT_ID` (envio)
- `ffmpeg`/`ffprobe` no PATH
