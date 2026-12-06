[![arckhe-videos-agnes — ARCKHÉ AI](capa/capa.png)](https://linnoff88-dev.github.io/arckhe-videos-agnes/guia/)

# videos-agnes

História → filme animado narrado via **Agnes AI** (custo US$ 0). Você dá o conto e os
personagens; o pipeline devolve o MP4 narrado.

Guia: https://linnoff88-dev.github.io/arckhe-videos-agnes/guia/ · Skills: `videos-agnes` (filme) e `imagens-agnes` (imagem avulsa).

```bash
python3 rodar.py exemplo          # gera o filme de exemplo (âncoras→cenas→narração→clipes→montagem→Telegram)
cp historias/exemplo.py historias/minha.py   # e preencha
python3 rodar.py minha

# NOVO (2026-10-13): imagem pronta -> vídeo de N segundos
python3 imagem_video.py arte.png --segundos 15 --proporcao 1:1 --saida ~/projetos/output/arckhe-videos-agnes/x
```

> ⛔ **2026-10-13: o `agnes-video-v2.0` saiu da API** — some do `/v1/models` e responde
> `503 No available channel for model agnes-video-v2.0`. O único modelo de vídeo é o
> **`agnes-video-2.5-flash`**, e o pipeline foi migrado para ele (`mode:"keyframe"`, `seconds` 4–12).
> O que está abaixo sobre o v2.0 fica como histórico.

## Exemplo: imagem → vídeo de 15 s (2026-10-13)

Arte de anúncio do ARCKHÉ AI (1:1) virou vídeo de 15 s — ver [`exemplos/imagem-para-video/`](exemplos/imagem-para-video/)
e o vídeo no [guia](https://linnoff88-dev.github.io/arckhe-videos-agnes/guia/#exemplos/).
Como o 2.5-flash faz no máximo 12 s, o `imagem_video.py` gera clipes que **começam e terminam na própria
imagem** (`first_frame` = `last_frame`), o último termina livre, e emenda tudo: a costura não aparece.
Texto, logo e tela do celular ficaram firmes. Medido: ~25 min de fila por clipe, 3× `503 video_queue_full`
antes de aceitar o 2º; saída 704×704 (1:1 pedido em 720P).

---

# Documentação da API Agnes AI (medida na prática)

> Tudo abaixo saiu de **~70 chamadas reais**, não da documentação oficial. Onde a doc e a
> prática divergem, está marcado. Gateway: `apihub.agnes-ai.com` (roda **litellm** sobre **one-api**).
> Custo atual: **US$ 0** para imagem, vídeo e texto. Sem créditos.

## As 6 regras que valem dinheiro

1. **Prompts em INGLÊS.** Não por qualidade (é empatada) — porque em **português a API bloqueia
   conteúdo legítimo** com HTTP 400 (filtro de conteúdo). Ex.: "usar um galho como alavanca" foi
   recusado 4× em PT, passou de primeira em EN.
2. **No máximo 2 referências por imagem.** 5 destroem a saída (confete de pixels + o prompt é
   ignorado, vira cópia das âncoras). 1+1 (personagens diferentes) foi o melhor resultado.
3. **Retry com backoff é obrigatório.** ~34% das chamadas retornam **503**; o retry recupera quase 100%.
4. **Descritor de estilo só com estética.** Palavras como `fur`, `expressive eyes`, `children's book`
   **injetam personagens** em prompts de cenário (uma paisagem veio com uma menina no meio).
5. **1K para volume.** 4K custa ~150s/imagem e falha muito; 1K sai em ~32s. E **4K (23 MB) não serve
   como referência** depois (teto de 10 MB por imagem de entrada).
6. **Baixar o PNG na hora** — a URL de saída é temporária.

## Imagem — `agnes-image-2.1-flash`

`POST /v1/images/generations`

```bash
curl https://apihub.agnes-ai.com/v1/images/generations \
  -H "Authorization: Bearer $AGNES_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"agnes-image-2.1-flash","prompt":"...","size":"1312x736",
       "extra_body":{"response_format":"url"}}'
```

| Parâmetro | Notas |
|---|---|
| `model` | `agnes-image-2.1-flash` |
| `prompt` | **em inglês** |
| `size` | `1K`..`4K` **ou pixels exatos** (`1312x736`). Ver o ponto do `ratio` abaixo |
| `ratio` | `1:1 16:9 9:16 4:3 3:4 2:3 3:2 21:9`. Default `1:1` |
| `extra_body.image` | array de refs (URL pública ou **data URI base64**) → img2img |
| `extra_body.response_format` | `url` \| `b64_json`. **Não** pôr no nível raiz (HTTP 400) |

**Não existe `seed` nem LoRA** na imagem. Params desconhecidos são **descartados em silêncio**
(litellm `drop_params`) — HTTP 200 **não** prova que o parâmetro foi usado.

### Os três modelos de imagem (medido 2026-09-01)

`2.0-flash`, `2.1-flash` e `2.5-flash` estão **todos liberados**, no mesmo endpoint e com o
**mesmo schema** (mesma resposta: `url`, `b64_json`, `revised_prompt`).

| | 2.0-flash | 2.1-flash (em uso) | 2.5-flash |
|---|---|---|---|
| `size` 1K / pixels | ✅ | ✅ | ✅ |
| `ratio` em text2img | ✅ 1K+16:9 → 1312×736 | ✅ | ✅ |
| `seed` | ignorado | ignorado | ignorado |
| img2img **5 refs** | — | ⚠️ **duplicou o personagem** | ✅ **não duplicou** (n=1) |

O 2.5-flash é o **candidato** para trocar o 2.1 — o ganho plausível é aguentar mais referências
(que é o gargalo do model sheet). Ainda **não** é regra: o teste foi com 5 cópias da mesma imagem.
Medições completas em **[MODELOS.md](MODELOS.md)**.

### Contradições medidas (doc × prática)

- ⚠️ **`ratio` em img2img — NÃO reproduz mais.** Estava documentado como "ignorado" (voltava
  1024×1024 com referência). Em **2026-09-01** o mesmo teste devolveu **1312×736** no 2.1 e no 2.5.
  **Contorno segue válido e é mais seguro:** `size` em **pixels explícitos** (`"1312x736"`).
- ⚠️ O guia diz "3K/4K = 1 img/min". **Não observei esse limite** — duas chamadas 4K consecutivas
  passaram, sem 429.
- ⚠️ Não há **cota real** consultável. `/v1/dashboard/billing/*` devolve valores de preenchimento
  (`hard_limit_usd: 100000000`, `total_usage: 0`). O único medidor de saturação é a taxa de 503.

### Referências (`extra_body.image`) — o que preserva e o que não

- Preserva **estilo e composição** ✅. **NÃO** trava **identidade de personagem** com 1 ref (o rosto
  muda). Com **2 refs** a identidade melhora muito.
- **Model sheet:** gerar N vistas independentes em text2img dá N personagens diferentes. O certo é
  **1 âncora-mãe em text2img** e as demais vistas **derivadas dela via img2img** (mesmo indivíduo).
- Teto: **2 refs úteis**, **10 MB por imagem**.

### Defeitos do modelo e como evitar

- **Cauda/cabeça dupla** em **pose frontal simétrica** (bug de espelhamento). Evitar frontal (usar
  perfil/três-quartos) e pedir `exactly one tail, one head` — **positivo**; nunca "no two tails"
  (a negação vira atrator e o bug volta).
- **Texto:** curto e grande funciona (título, uma palavra); denso vira sopa de letras. Revisar a
  grafia à mão (o modelo já escreveu "SUU" por "SEU").
- **Estilo sequestra o assunto:** "futurista" deixou um esquilo ruivo prateado; "castanha" virou
  cupcake em 7/10 estilos. Reforçar o atributo no prompt.
- Modelo **forte em cenário/paisagem, fraco em personagem**. Avatar humano fotorrealista sai bem.

## Vídeo — `agnes-video-v2.0`

Assíncrono: `POST /v1/videos` → `GET /agnesapi?video_id=<ID>` (`queued`→`in_progress`→`completed`|`failed`).

```bash
curl -X POST https://apihub.agnes-ai.com/v1/videos \
  -H "Authorization: Bearer $AGNES_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"agnes-video-v2.0","prompt":"Smooth cinematic transition between the keyframes...",
       "num_frames":81,"frame_rate":24,"width":1312,"height":736,
       "extra_body":{"image":["<A>","<B>"],"mode":"keyframes"}}'
```

| Fato | Status |
|---|---|
| `mode: "keyframes"` com par A→B | ✅ interpola de verdade, personagem consistente no movimento |
| 3+ keyframes | ✅ aceito |
| **`seed`** | ✅ **existe no vídeo** (na imagem não!) · **`negative_prompt`** também |
| `num_frames` | regra **8n+1** (1, 9, 17…); teto **depende da resolução** (medido 2026-08-31, ver abaixo); `seconds = num_frames / frame_rate` |
| `mode: "ti2vid"` | ✅ imagem única + movimento sutil (uma âncora, deriva menos que A→B) |
| **RATE LIMIT — criação** | **6 requisições/min** no `POST /v1/videos` → HTTP 429 (medido 2026-08-31: erra no 7º; a mensagem da API diz `allows 6 requests per 1 minute(s)`). Vale para **todos** os modelos de vídeo — o 2.5-flash tem o mesmo teto |
| **RATE LIMIT — status** | ⚠️ o **polling** (`GET /agnesapi`) TAMBÉM é limitado (`video status query rate limit`). Espaçar as consultas (≥15s), não só a criação |
| Keyframes por **base64** | ✅ funciona — a doc diz que exige URL pública, **mentira** |
| ⚠️ `size` da resposta **mente** | pede `1312x736`, entrega **1280x704** (nem 16:9 exato). **Medir com ffprobe** |
| Tempo | 19–50s por clipe de ~3,4s |

### Limite de duração do clipe (medido 2026-08-31)

O teto **não é 441** como estava documentado — é **481 em 720p**, e varia com a resolução.
A própria API devolve a tabela no erro 400:

| Resolução | Máx `num_frames` | Duração @24fps |
|---|---|---|
| **480p** (qualquer proporção) | **961** | 40,0s |
| **720p** (qualquer proporção) | **481** | 20,0s |
| **1080p** (qualquer proporção) | **241** | 10,0s |

A proporção (16:9, 4:3, 1:1, 3:4, 9:16) **não altera** o teto — só a resolução altera.
O limite é em **frames**, não em segundos: `seconds = num_frames / frame_rate`.
Fora da regra 8n+1 → 400 (`num_frames must equal 8 * n + 1`); acima do teto → 400 com a tabela.

O pipeline usa 720p (`1312x736` → entrega `1280x704`) e limitava em 441 por engano:
**perdia ~1,7s por clipe** (441 → 481 frames = 18,4s → 20,0s).

## Técnica multi-plano (FUTURO — parada por causa dos rate limits)

**Independente de modelo** — vale pra qualquer gerador de vídeo por keyframe (Agnes, Kling, Veo…),
não é específico da Agnes. Fica documentada aqui para adoção quando os limites de vídeo afrouxarem.

O problema: a interpolação A→B tem **dois defeitos distintos**.
1. **Defeito de vídeo** (dentro do clipe): o morph inventa o "entre" — objetos se atravessam,
   movimento vaza (o pássaro voa e a barraca "bate asas"), coisas surgem/caem sem razão, a roupa
   se deforma durante o gesto. Piora quanto mais **longo** o clipe (esticar pra 18s é onde desmorona).
2. **Defeito de imagem** (no corte entre clipes): `cena-N-b` e `cena-(N+1)-a` são gerados
   separadamente → derivam → a roupa/rosto **muda no corte**.

A técnica ataca os dois:
- **Planos curtos + corte seco** — quebrar cada beat da narração em 3–4 planos de ~3,4s
  (o ponto doce do modelo) em vez de 1 morph longo. Corte não interpola → zero defeito de vídeo.
  Mistura `keyframes` (A→B onde há ação) com `ti2vid` (imagem viva onde é só atmosfera).
- **Referência encadeada** — cada plano gera usando o **plano anterior** como referência
  (`extra_body.image=[frame_anterior]`), não só a âncora. A roupa/estado carrega adiante →
  mata o defeito de imagem no corte. (Testado: 3 planos da "noite gelada", figurino idêntico.)

Por que está **parada**: multiplica as chamadas de vídeo (1 clipe/cena → 3–4), e os **três** rate
limits de vídeo (criação 6/min + status query) tornam o forno longo demais hoje. Quando os limites
afrouxarem — ou num modelo sem esse gargalo — vira o default. Comprovado num teste de uma cena
(morph de 13s × 4 planos curtos cortados, mesma narração): o figurino se manteve e o movimento
ficou mais limpo.

## Modelos disponíveis (`GET /v1/models`)

> Todas as medições brutas (schemas, erros que revelaram os limites, testes A/B e o que **ainda
> não** foi confirmado) estão em **[MODELOS.md](MODELOS.md)**.

Listagem ao vivo em **2026-10-13** (6 modelos): `agnes-video-2.5-flash`, `agnes-3.0-flash` (novo),
`agnes-image-2.1-flash`, `agnes-image-2.0-flash`, `agnes-2.5-flash`, `agnes-image-2.5-flash`.
**Sem `agnes-video-v2.0`** (503 no channel) e sem `agnes-2.0-flash`.

Listagem anterior, **2026-09-01** (7 modelos — a lista MUDA: em 2026-08-31 eram 11):

| Tipo | Modelos |
|---|---|
| Imagem | `agnes-image-2.5-flash` · `agnes-image-2.1-flash` (em uso) · `agnes-image-2.0-flash` |
| Vídeo | `agnes-video-2.5-flash` ✅ (em uso desde 2026-10-13) · ~~`agnes-video-v2.0`~~ (saiu em 2026-10) |
| Texto/visão | `agnes-2.5-flash` · `agnes-2.0-flash` |

⛔ **`agnes-video-2.5` (não-flash) sumiu da listagem em 2026-09-01** — e continua barrado se
chamado direto: `503 — No available channel for model agnes-video-2.5 under group TokenPlan`.
Os `agnes-2.5-pro*` também sumiram da lista. Aparecer no `/v1/models` não garante canal, e
**não aparecer não é permanente**: a listagem oscila.

## `agnes-video-2.5-flash` — schema PRÓPRIO (medido 2026-09-01)

**Não é o mesmo endpoint lógico do v2.0.** O 2.5-flash rejeita quase todos os campos do 2.0:
`num_frames`, `frame_rate`, `width`, `height`, `quality`, `resolution` → **400 `forbidden field`**.
A API valida campo a campo e devolve os valores válidos no erro — foi assim que a tabela abaixo
foi levantada.

| Campo | Valor |
|---|---|
| `mode` (**obrigatório**) | `text` · `reference` · `keyframe` — (`ti2vid`, `keyframes`, `t2v`, `i2v` → `invalid mode`) |
| `seconds` | **string**, `"4"`–`"12"` (`seconds must be in [4, 12]`); número puro → `invalid_json` |
| `aspect_ratio` | `21:9` · `16:9` · `4:3` · `1:1` · `3:4` · `9:16` |
| `size` | a API aceita `720P`, `960P`, `2K` **na doc do erro**, mas **nesta assinatura só `720P`**: pedir 2K → 400 `size must be 720P` |
| `images` | modo `reference`: **até 5** (`images length must not exceed 5`); aceita também `audios` e `videos` |
| `first_frame` / `last_frame` | modo `keyframe` (`keyframe mode requires first_frame and/or last_frame`) |
| polling | **`GET /v1/videos/<task_id>`** — o `GET /agnesapi?video_id=` do v2.0 devolve **404 task not found** para tarefas 2.5 |
| rate limit | mesmo teto: **6 req/min** (o 429 conta requisições inválidas também) |

Teste real (2026-09-01): `mode:"text"`, `seconds:"4"`, `aspect_ratio:"16:9"` → **completed em 62s**,
custo US$ 0, MP4 em `platform-outputs.agnes-ai.space`. ffprobe: **1280x704 @24fps, 4,46s / 107 frames**
— ou seja, o `size` continua mentindo (16:9 pedido, 1280x704 entregue) e a duração real passa um
pouco do `seconds` pedido.

### 2.0 × 2.5-flash — o que cada um ganha

| | `agnes-video-v2.0` (em uso) | `agnes-video-2.5-flash` |
|---|---|---|
| Duração | `num_frames` 8n+1, teto por resolução: **480p 961 (40s)** · 720p 481 (20s) · 1080p 241 (10s) | **4–12s**, em passo de segundo |
| Controle fino | frame a frame (`num_frames`/`frame_rate`) | só segundos inteiros |
| Resolução | `width`/`height` livres (720p em uso) | só `720P` neste plano |
| Referências | `extra_body.image` — na prática **máx. 2 úteis** (5 destroem a imagem) | **até 5** declaradas (não testado em qualidade) |
| A→B | `mode:"keyframes"` | `mode:"keyframe"` (`first_frame`/`last_frame`) |
| Multimodal | — | aceita `audios` e `videos` como referência |

**Até 2026-09 o pipeline ficava no v2.0** porque os clipes passavam de 12 s. **Desde 2026-10-13 o v2.0
não existe mais** e o pipeline usa o 2.5-flash: `seconds` = duração da fala arredondada para cima
(4–12); fala acima de 12 s congela o último quadro na montagem (`tpad`), sem cortar a fala.

### Cota diária de vídeo — o que é fato, o que está em aberto

| Afirmação | Fonte | Status |
|---|---|---|
| **500 s/dia de vídeo no `agnes-video-v2.0`** | **painel da conta** (visto pelo usuário, 2026-09-01) | ✅ confirmado pelo painel — **não** pela API |
| Cota diária do `agnes-video-2.5-flash` | — | 🔬 **em teste** (medição empírica em andamento, 2026-09-01). Não assumir que é a mesma do 2.0 |
| "200 s/dia" | terceiros / interface promocional | ⚠️ **não confirmado** aqui |
| "2.5 Flash grátis temporariamente em 720p" | doc de terceiro (`video.lichuanyang.top`) | ⚠️ plausível — bate com o fato de que aqui **só 720P é aceito** e o custo é US$ 0, mas a palavra "temporariamente" não tem confirmação nossa |
| "Video 2.5 lançado em 2026-08-27" | doc de terceiro | ⚠️ não verificável pela API (o `created` do `/v1/models` é fixo/falso: 1626777600 para todos) |
| 1080p / 2K no 2.5 "na versão paga" | doc de terceiro | ❌ **contradito pela API nesta conta**: pedir 2K → 400 `size must be 720P` |

**Regra:** a API **não** expõe cota (ver logo abaixo). Tudo que for número de cota vem do painel ou
de medição empírica — anotar sempre a fonte e a data, porque muda.

### Cota / limites da assinatura — não são consultáveis (verificado 2026-08-31)

`/v1/rate_limits`, `/v1/limits` e `/v1/me` → **404**. `/v1/models/<id>` → `model_not_found`
(só a listagem existe). `/v1/dashboard/billing/subscription` devolve placeholder
(`hard_limit_usd: 100000000`, `total_usage: 0`, `has_payment_method: true`, `access_until: 0`),
igual para qualquer plano. Não há headers `X-RateLimit-*`: **o 429 é o único aviso**.
Limite só se mede empiricamente.

## Riscos

Sem SLA no plano gratuito; cotas e políticas podem mudar. No free, **seus dados podem treinar os
modelos** (salvo opt-out). Usar como camada gratuita de alto volume com fallback — nunca como
fornecedor único crítico.

---

## Como o pipeline aplica isso

`historias/<nome>.py` (spec) → `rodar.py`:

1. **Âncoras** — model sheet derivado (mãe em text2img, resto por img2img).
2. **Cenas** — 2 imagens por cena (A abre / B fecha), ≤ 2 refs, `size` em pixels.
3. **Revisão de dicção** (`revisao.py`) — número/moeda por extenso etc. antes do TTS, preservando o texto original.
4. **Narração** — arckhevox `bella` (chatterbox) local; a fala define a duração de cada clipe.
5. **Clipes** — keyframe A→B (`agnes-video-2.5-flash`, `first_frame`/`last_frame`), `seconds` casado com a narração (teto 12 s), throttle de 6/min (o pipeline pausa a cada 4 — conservador de propósito).
6. **Montagem** — concatena, casa áudio/vídeo sem cortar fala, comprime, envia ao Telegram.

## Pré-requisitos

- `AGNES_API_KEY` em `~/projetos/agnes-nei/.env` (lida em runtime; nunca versionada)
- arckhevox em `localhost:8010` (narração) · `ffmpeg`/`ffprobe` no PATH
- openpcbot `.env` com `TELEGRAM_BOT_TOKEN` + `ALLOWED_CHAT_ID` (envio)

Mapa completo (endpoints, credenciais, limites, falhas conhecidas): **[`dependencias.md`](dependencias.md)**.

## Estrutura

```
pipeline.py            motor (imagem, vídeo, TTS, montagem, envio)
rodar.py               orquestra uma história de ponta a ponta (idempotente)
revisao.py             revisão de dicção antes do TTS
dependencias.md        o que o projeto consome (Agnes, arckhevox, ffmpeg, Telegram)
historias/exemplo.py   molde comentado — copie para criar a sua
skills/                videos-agnes e imagens-agnes (as skills do projeto)
```
