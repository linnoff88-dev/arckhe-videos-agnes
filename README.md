# videos-agnes

HistÃ³ria â†’ filme animado narrado via **Agnes AI** (custo US$ 0). VocÃª dÃ¡ o conto e os
personagens; o pipeline devolve o MP4 narrado.

Guia: https://linnoff88-dev.github.io/arckhe-videos-agnes/guia/ Â· Skills: `videos-agnes` (filme) e `imagens-agnes` (imagem avulsa).

```bash
python3 rodar.py exemplo          # gera o filme de exemplo (Ã¢ncorasâ†’cenasâ†’narraÃ§Ã£oâ†’clipesâ†’montagemâ†’Telegram)
cp historias/exemplo.py historias/minha.py   # e preencha
python3 rodar.py minha

# NOVO (2026-10-13): imagem pronta -> vÃ­deo de N segundos
python3 imagem_video.py arte.png --segundos 15 --proporcao 1:1 --saida ~/projetos/output/videos-agnes/x
```

> â›” **2026-10-13: o `agnes-video-v2.0` saiu da API** â€” some do `/v1/models` e responde
> `503 No available channel for model agnes-video-v2.0`. O Ãºnico modelo de vÃ­deo Ã© o
> **`agnes-video-2.5-flash`**, e o pipeline foi migrado para ele (`mode:"keyframe"`, `seconds` 4â€“12).
> O que estÃ¡ abaixo sobre o v2.0 fica como histÃ³rico.

## Exemplo: imagem â†’ vÃ­deo de 15 s (2026-10-13)

Arte de anÃºncio da ArckhÃ© (1:1) virou vÃ­deo de 15 s â€” ver [`exemplos/imagem-para-video/`](exemplos/imagem-para-video/)
e o vÃ­deo no [guia](https://linnoff88-dev.github.io/arckhe-videos-agnes/guia/#exemplos).
Como o 2.5-flash faz no mÃ¡ximo 12 s, o `imagem_video.py` gera clipes que **comeÃ§am e terminam na prÃ³pria
imagem** (`first_frame` = `last_frame`), o Ãºltimo termina livre, e emenda tudo: a costura nÃ£o aparece.
Texto, logo e tela do celular ficaram firmes. Medido: ~25 min de fila por clipe, 3Ã— `503 video_queue_full`
antes de aceitar o 2Âº; saÃ­da 704Ã—704 (1:1 pedido em 720P).

---

# DocumentaÃ§Ã£o da API Agnes AI (medida na prÃ¡tica)

> Tudo abaixo saiu de **~70 chamadas reais**, nÃ£o da documentaÃ§Ã£o oficial. Onde a doc e a
> prÃ¡tica divergem, estÃ¡ marcado. Gateway: `apihub.agnes-ai.com` (roda **litellm** sobre **one-api**).
> Custo atual: **US$ 0** para imagem, vÃ­deo e texto. Sem crÃ©ditos.

## As 6 regras que valem dinheiro

1. **Prompts em INGLÃŠS.** NÃ£o por qualidade (Ã© empatada) â€” porque em **portuguÃªs a API bloqueia
   conteÃºdo legÃ­timo** com HTTP 400 (filtro de conteÃºdo). Ex.: "usar um galho como alavanca" foi
   recusado 4Ã— em PT, passou de primeira em EN.
2. **No mÃ¡ximo 2 referÃªncias por imagem.** 5 destroem a saÃ­da (confete de pixels + o prompt Ã©
   ignorado, vira cÃ³pia das Ã¢ncoras). 1+1 (personagens diferentes) foi o melhor resultado.
3. **Retry com backoff Ã© obrigatÃ³rio.** ~34% das chamadas retornam **503**; o retry recupera quase 100%.
4. **Descritor de estilo sÃ³ com estÃ©tica.** Palavras como `fur`, `expressive eyes`, `children's book`
   **injetam personagens** em prompts de cenÃ¡rio (uma paisagem veio com uma menina no meio).
5. **1K para volume.** 4K custa ~150s/imagem e falha muito; 1K sai em ~32s. E **4K (23 MB) nÃ£o serve
   como referÃªncia** depois (teto de 10 MB por imagem de entrada).
6. **Baixar o PNG na hora** â€” a URL de saÃ­da Ã© temporÃ¡ria.

## Imagem â€” `agnes-image-2.1-flash`

`POST /v1/images/generations`

```bash
curl https://apihub.agnes-ai.com/v1/images/generations \
  -H "Authorization: Bearer $AGNES_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"agnes-image-2.1-flash","prompt":"...","size":"1312x736",
       "extra_body":{"response_format":"url"}}'
```

| ParÃ¢metro | Notas |
|---|---|
| `model` | `agnes-image-2.1-flash` |
| `prompt` | **em inglÃªs** |
| `size` | `1K`..`4K` **ou pixels exatos** (`1312x736`). Ver o ponto do `ratio` abaixo |
| `ratio` | `1:1 16:9 9:16 4:3 3:4 2:3 3:2 21:9`. Default `1:1` |
| `extra_body.image` | array de refs (URL pÃºblica ou **data URI base64**) â†’ img2img |
| `extra_body.response_format` | `url` \| `b64_json`. **NÃ£o** pÃ´r no nÃ­vel raiz (HTTP 400) |

**NÃ£o existe `seed` nem LoRA** na imagem. Params desconhecidos sÃ£o **descartados em silÃªncio**
(litellm `drop_params`) â€” HTTP 200 **nÃ£o** prova que o parÃ¢metro foi usado.

### Os trÃªs modelos de imagem (medido 2026-09-01)

`2.0-flash`, `2.1-flash` e `2.5-flash` estÃ£o **todos liberados**, no mesmo endpoint e com o
**mesmo schema** (mesma resposta: `url`, `b64_json`, `revised_prompt`).

| | 2.0-flash | 2.1-flash (em uso) | 2.5-flash |
|---|---|---|---|
| `size` 1K / pixels | âœ… | âœ… | âœ… |
| `ratio` em text2img | âœ… 1K+16:9 â†’ 1312Ã—736 | âœ… | âœ… |
| `seed` | ignorado | ignorado | ignorado |
| img2img **5 refs** | â€” | âš ï¸ **duplicou o personagem** | âœ… **nÃ£o duplicou** (n=1) |

O 2.5-flash Ã© o **candidato** para trocar o 2.1 â€” o ganho plausÃ­vel Ã© aguentar mais referÃªncias
(que Ã© o gargalo do model sheet). Ainda **nÃ£o** Ã© regra: o teste foi com 5 cÃ³pias da mesma imagem.
MediÃ§Ãµes completas em **[MODELOS.md](MODELOS.md)**.

### ContradiÃ§Ãµes medidas (doc Ã— prÃ¡tica)

- âš ï¸ **`ratio` em img2img â€” NÃƒO reproduz mais.** Estava documentado como "ignorado" (voltava
  1024Ã—1024 com referÃªncia). Em **2026-09-01** o mesmo teste devolveu **1312Ã—736** no 2.1 e no 2.5.
  **Contorno segue vÃ¡lido e Ã© mais seguro:** `size` em **pixels explÃ­citos** (`"1312x736"`).
- âš ï¸ O guia diz "3K/4K = 1 img/min". **NÃ£o observei esse limite** â€” duas chamadas 4K consecutivas
  passaram, sem 429.
- âš ï¸ NÃ£o hÃ¡ **cota real** consultÃ¡vel. `/v1/dashboard/billing/*` devolve valores de preenchimento
  (`hard_limit_usd: 100000000`, `total_usage: 0`). O Ãºnico medidor de saturaÃ§Ã£o Ã© a taxa de 503.

### ReferÃªncias (`extra_body.image`) â€” o que preserva e o que nÃ£o

- Preserva **estilo e composiÃ§Ã£o** âœ…. **NÃƒO** trava **identidade de personagem** com 1 ref (o rosto
  muda). Com **2 refs** a identidade melhora muito.
- **Model sheet:** gerar N vistas independentes em text2img dÃ¡ N personagens diferentes. O certo Ã©
  **1 Ã¢ncora-mÃ£e em text2img** e as demais vistas **derivadas dela via img2img** (mesmo indivÃ­duo).
- Teto: **2 refs Ãºteis**, **10 MB por imagem**.

### Defeitos do modelo e como evitar

- **Cauda/cabeÃ§a dupla** em **pose frontal simÃ©trica** (bug de espelhamento). Evitar frontal (usar
  perfil/trÃªs-quartos) e pedir `exactly one tail, one head` â€” **positivo**; nunca "no two tails"
  (a negaÃ§Ã£o vira atrator e o bug volta).
- **Texto:** curto e grande funciona (tÃ­tulo, uma palavra); denso vira sopa de letras. Revisar a
  grafia Ã  mÃ£o (o modelo jÃ¡ escreveu "SUU" por "SEU").
- **Estilo sequestra o assunto:** "futurista" deixou um esquilo ruivo prateado; "castanha" virou
  cupcake em 7/10 estilos. ReforÃ§ar o atributo no prompt.
- Modelo **forte em cenÃ¡rio/paisagem, fraco em personagem**. Avatar humano fotorrealista sai bem.

## VÃ­deo â€” `agnes-video-v2.0`

AssÃ­ncrono: `POST /v1/videos` â†’ `GET /agnesapi?video_id=<ID>` (`queued`â†’`in_progress`â†’`completed`|`failed`).

```bash
curl -X POST https://apihub.agnes-ai.com/v1/videos \
  -H "Authorization: Bearer $AGNES_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"agnes-video-v2.0","prompt":"Smooth cinematic transition between the keyframes...",
       "num_frames":81,"frame_rate":24,"width":1312,"height":736,
       "extra_body":{"image":["<A>","<B>"],"mode":"keyframes"}}'
```

| Fato | Status |
|---|---|
| `mode: "keyframes"` com par Aâ†’B | âœ… interpola de verdade, personagem consistente no movimento |
| 3+ keyframes | âœ… aceito |
| **`seed`** | âœ… **existe no vÃ­deo** (na imagem nÃ£o!) Â· **`negative_prompt`** tambÃ©m |
| `num_frames` | regra **8n+1** (1, 9, 17â€¦); teto **depende da resoluÃ§Ã£o** (medido 2026-08-31, ver abaixo); `seconds = num_frames / frame_rate` |
| `mode: "ti2vid"` | âœ… imagem Ãºnica + movimento sutil (uma Ã¢ncora, deriva menos que Aâ†’B) |
| **RATE LIMIT â€” criaÃ§Ã£o** | **6 requisiÃ§Ãµes/min** no `POST /v1/videos` â†’ HTTP 429 (medido 2026-08-31: erra no 7Âº; a mensagem da API diz `allows 6 requests per 1 minute(s)`). Vale para **todos** os modelos de vÃ­deo â€” o 2.5-flash tem o mesmo teto |
| **RATE LIMIT â€” status** | âš ï¸ o **polling** (`GET /agnesapi`) TAMBÃ‰M Ã© limitado (`video status query rate limit`). EspaÃ§ar as consultas (â‰¥15s), nÃ£o sÃ³ a criaÃ§Ã£o |
| Keyframes por **base64** | âœ… funciona â€” a doc diz que exige URL pÃºblica, **mentira** |
| âš ï¸ `size` da resposta **mente** | pede `1312x736`, entrega **1280x704** (nem 16:9 exato). **Medir com ffprobe** |
| Tempo | 19â€“50s por clipe de ~3,4s |

### Limite de duraÃ§Ã£o do clipe (medido 2026-08-31)

O teto **nÃ£o Ã© 441** como estava documentado â€” Ã© **481 em 720p**, e varia com a resoluÃ§Ã£o.
A prÃ³pria API devolve a tabela no erro 400:

| ResoluÃ§Ã£o | MÃ¡x `num_frames` | DuraÃ§Ã£o @24fps |
|---|---|---|
| **480p** (qualquer proporÃ§Ã£o) | **961** | 40,0s |
| **720p** (qualquer proporÃ§Ã£o) | **481** | 20,0s |
| **1080p** (qualquer proporÃ§Ã£o) | **241** | 10,0s |

A proporÃ§Ã£o (16:9, 4:3, 1:1, 3:4, 9:16) **nÃ£o altera** o teto â€” sÃ³ a resoluÃ§Ã£o altera.
O limite Ã© em **frames**, nÃ£o em segundos: `seconds = num_frames / frame_rate`.
Fora da regra 8n+1 â†’ 400 (`num_frames must equal 8 * n + 1`); acima do teto â†’ 400 com a tabela.

O pipeline usa 720p (`1312x736` â†’ entrega `1280x704`) e limitava em 441 por engano:
**perdia ~1,7s por clipe** (441 â†’ 481 frames = 18,4s â†’ 20,0s).

## TÃ©cnica multi-plano (FUTURO â€” parada por causa dos rate limits)

**Independente de modelo** â€” vale pra qualquer gerador de vÃ­deo por keyframe (Agnes, Kling, Veoâ€¦),
nÃ£o Ã© especÃ­fico da Agnes. Fica documentada aqui para adoÃ§Ã£o quando os limites de vÃ­deo afrouxarem.

O problema: a interpolaÃ§Ã£o Aâ†’B tem **dois defeitos distintos**.
1. **Defeito de vÃ­deo** (dentro do clipe): o morph inventa o "entre" â€” objetos se atravessam,
   movimento vaza (o pÃ¡ssaro voa e a barraca "bate asas"), coisas surgem/caem sem razÃ£o, a roupa
   se deforma durante o gesto. Piora quanto mais **longo** o clipe (esticar pra 18s Ã© onde desmorona).
2. **Defeito de imagem** (no corte entre clipes): `cena-N-b` e `cena-(N+1)-a` sÃ£o gerados
   separadamente â†’ derivam â†’ a roupa/rosto **muda no corte**.

A tÃ©cnica ataca os dois:
- **Planos curtos + corte seco** â€” quebrar cada beat da narraÃ§Ã£o em 3â€“4 planos de ~3,4s
  (o ponto doce do modelo) em vez de 1 morph longo. Corte nÃ£o interpola â†’ zero defeito de vÃ­deo.
  Mistura `keyframes` (Aâ†’B onde hÃ¡ aÃ§Ã£o) com `ti2vid` (imagem viva onde Ã© sÃ³ atmosfera).
- **ReferÃªncia encadeada** â€” cada plano gera usando o **plano anterior** como referÃªncia
  (`extra_body.image=[frame_anterior]`), nÃ£o sÃ³ a Ã¢ncora. A roupa/estado carrega adiante â†’
  mata o defeito de imagem no corte. (Testado: 3 planos da "noite gelada", figurino idÃªntico.)

Por que estÃ¡ **parada**: multiplica as chamadas de vÃ­deo (1 clipe/cena â†’ 3â€“4), e os **trÃªs** rate
limits de vÃ­deo (criaÃ§Ã£o 6/min + status query) tornam o forno longo demais hoje. Quando os limites
afrouxarem â€” ou num modelo sem esse gargalo â€” vira o default. Comprovado num teste de uma cena
(morph de 13s Ã— 4 planos curtos cortados, mesma narraÃ§Ã£o): o figurino se manteve e o movimento
ficou mais limpo.

## Modelos disponÃ­veis (`GET /v1/models`)

> Todas as mediÃ§Ãµes brutas (schemas, erros que revelaram os limites, testes A/B e o que **ainda
> nÃ£o** foi confirmado) estÃ£o em **[MODELOS.md](MODELOS.md)**.

Listagem ao vivo em **2026-10-13** (6 modelos): `agnes-video-2.5-flash`, `agnes-3.0-flash` (novo),
`agnes-image-2.1-flash`, `agnes-image-2.0-flash`, `agnes-2.5-flash`, `agnes-image-2.5-flash`.
**Sem `agnes-video-v2.0`** (503 no channel) e sem `agnes-2.0-flash`.

Listagem anterior, **2026-09-01** (7 modelos â€” a lista MUDA: em 2026-08-31 eram 11):

| Tipo | Modelos |
|---|---|
| Imagem | `agnes-image-2.5-flash` Â· `agnes-image-2.1-flash` (em uso) Â· `agnes-image-2.0-flash` |
| VÃ­deo | `agnes-video-2.5-flash` âœ… (em uso desde 2026-10-13) Â· ~~`agnes-video-v2.0`~~ (saiu em 2026-10) |
| Texto/visÃ£o | `agnes-2.5-flash` Â· `agnes-2.0-flash` |

â›” **`agnes-video-2.5` (nÃ£o-flash) sumiu da listagem em 2026-09-01** â€” e continua barrado se
chamado direto: `503 â€” No available channel for model agnes-video-2.5 under group TokenPlan`.
Os `agnes-2.5-pro*` tambÃ©m sumiram da lista. Aparecer no `/v1/models` nÃ£o garante canal, e
**nÃ£o aparecer nÃ£o Ã© permanente**: a listagem oscila.

## `agnes-video-2.5-flash` â€” schema PRÃ“PRIO (medido 2026-09-01)

**NÃ£o Ã© o mesmo endpoint lÃ³gico do v2.0.** O 2.5-flash rejeita quase todos os campos do 2.0:
`num_frames`, `frame_rate`, `width`, `height`, `quality`, `resolution` â†’ **400 `forbidden field`**.
A API valida campo a campo e devolve os valores vÃ¡lidos no erro â€” foi assim que a tabela abaixo
foi levantada.

| Campo | Valor |
|---|---|
| `mode` (**obrigatÃ³rio**) | `text` Â· `reference` Â· `keyframe` â€” (`ti2vid`, `keyframes`, `t2v`, `i2v` â†’ `invalid mode`) |
| `seconds` | **string**, `"4"`â€“`"12"` (`seconds must be in [4, 12]`); nÃºmero puro â†’ `invalid_json` |
| `aspect_ratio` | `21:9` Â· `16:9` Â· `4:3` Â· `1:1` Â· `3:4` Â· `9:16` |
| `size` | a API aceita `720P`, `960P`, `2K` **na doc do erro**, mas **nesta assinatura sÃ³ `720P`**: pedir 2K â†’ 400 `size must be 720P` |
| `images` | modo `reference`: **atÃ© 5** (`images length must not exceed 5`); aceita tambÃ©m `audios` e `videos` |
| `first_frame` / `last_frame` | modo `keyframe` (`keyframe mode requires first_frame and/or last_frame`) |
| polling | **`GET /v1/videos/<task_id>`** â€” o `GET /agnesapi?video_id=` do v2.0 devolve **404 task not found** para tarefas 2.5 |
| rate limit | mesmo teto: **6 req/min** (o 429 conta requisiÃ§Ãµes invÃ¡lidas tambÃ©m) |

Teste real (2026-09-01): `mode:"text"`, `seconds:"4"`, `aspect_ratio:"16:9"` â†’ **completed em 62s**,
custo US$ 0, MP4 em `platform-outputs.agnes-ai.space`. ffprobe: **1280x704 @24fps, 4,46s / 107 frames**
â€” ou seja, o `size` continua mentindo (16:9 pedido, 1280x704 entregue) e a duraÃ§Ã£o real passa um
pouco do `seconds` pedido.

### 2.0 Ã— 2.5-flash â€” o que cada um ganha

| | `agnes-video-v2.0` (em uso) | `agnes-video-2.5-flash` |
|---|---|---|
| DuraÃ§Ã£o | `num_frames` 8n+1, teto por resoluÃ§Ã£o: **480p 961 (40s)** Â· 720p 481 (20s) Â· 1080p 241 (10s) | **4â€“12s**, em passo de segundo |
| Controle fino | frame a frame (`num_frames`/`frame_rate`) | sÃ³ segundos inteiros |
| ResoluÃ§Ã£o | `width`/`height` livres (720p em uso) | sÃ³ `720P` neste plano |
| ReferÃªncias | `extra_body.image` â€” na prÃ¡tica **mÃ¡x. 2 Ãºteis** (5 destroem a imagem) | **atÃ© 5** declaradas (nÃ£o testado em qualidade) |
| Aâ†’B | `mode:"keyframes"` | `mode:"keyframe"` (`first_frame`/`last_frame`) |
| Multimodal | â€” | aceita `audios` e `videos` como referÃªncia |

**AtÃ© 2026-09 o pipeline ficava no v2.0** porque os clipes passavam de 12 s. **Desde 2026-10-13 o v2.0
nÃ£o existe mais** e o pipeline usa o 2.5-flash: `seconds` = duraÃ§Ã£o da fala arredondada para cima
(4â€“12); fala acima de 12 s congela o Ãºltimo quadro na montagem (`tpad`), sem cortar a fala.

### Cota diÃ¡ria de vÃ­deo â€” o que Ã© fato, o que estÃ¡ em aberto

| AfirmaÃ§Ã£o | Fonte | Status |
|---|---|---|
| **500 s/dia de vÃ­deo no `agnes-video-v2.0`** | **painel da conta** (visto pelo usuÃ¡rio, 2026-09-01) | âœ… confirmado pelo painel â€” **nÃ£o** pela API |
| Cota diÃ¡ria do `agnes-video-2.5-flash` | â€” | ðŸ”¬ **em teste** (mediÃ§Ã£o empÃ­rica em andamento, 2026-09-01). NÃ£o assumir que Ã© a mesma do 2.0 |
| "200 s/dia" | terceiros / interface promocional | âš ï¸ **nÃ£o confirmado** aqui |
| "2.5 Flash grÃ¡tis temporariamente em 720p" | doc de terceiro (`video.lichuanyang.top`) | âš ï¸ plausÃ­vel â€” bate com o fato de que aqui **sÃ³ 720P Ã© aceito** e o custo Ã© US$ 0, mas a palavra "temporariamente" nÃ£o tem confirmaÃ§Ã£o nossa |
| "Video 2.5 lanÃ§ado em 2026-08-27" | doc de terceiro | âš ï¸ nÃ£o verificÃ¡vel pela API (o `created` do `/v1/models` Ã© fixo/falso: 1626777600 para todos) |
| 1080p / 2K no 2.5 "na versÃ£o paga" | doc de terceiro | âŒ **contradito pela API nesta conta**: pedir 2K â†’ 400 `size must be 720P` |

**Regra:** a API **nÃ£o** expÃµe cota (ver logo abaixo). Tudo que for nÃºmero de cota vem do painel ou
de mediÃ§Ã£o empÃ­rica â€” anotar sempre a fonte e a data, porque muda.

### Cota / limites da assinatura â€” nÃ£o sÃ£o consultÃ¡veis (verificado 2026-08-31)

`/v1/rate_limits`, `/v1/limits` e `/v1/me` â†’ **404**. `/v1/models/<id>` â†’ `model_not_found`
(sÃ³ a listagem existe). `/v1/dashboard/billing/subscription` devolve placeholder
(`hard_limit_usd: 100000000`, `total_usage: 0`, `has_payment_method: true`, `access_until: 0`),
igual para qualquer plano. NÃ£o hÃ¡ headers `X-RateLimit-*`: **o 429 Ã© o Ãºnico aviso**.
Limite sÃ³ se mede empiricamente.

## Riscos

Sem SLA no plano gratuito; cotas e polÃ­ticas podem mudar. No free, **seus dados podem treinar os
modelos** (salvo opt-out). Usar como camada gratuita de alto volume com fallback â€” nunca como
fornecedor Ãºnico crÃ­tico.

---

## Como o pipeline aplica isso

`historias/<nome>.py` (spec) â†’ `rodar.py`:

1. **Ã‚ncoras** â€” model sheet derivado (mÃ£e em text2img, resto por img2img).
2. **Cenas** â€” 2 imagens por cena (A abre / B fecha), â‰¤ 2 refs, `size` em pixels.
3. **RevisÃ£o de dicÃ§Ã£o** (`revisao.py`) â€” nÃºmero/moeda por extenso etc. antes do TTS, preservando o texto original.
4. **NarraÃ§Ã£o** â€” inemavox `bella` (chatterbox) local; a fala define a duraÃ§Ã£o de cada clipe.
5. **Clipes** â€” keyframe Aâ†’B (`agnes-video-2.5-flash`, `first_frame`/`last_frame`), `seconds` casado com a narraÃ§Ã£o (teto 12 s), throttle de 6/min (o pipeline pausa a cada 4 â€” conservador de propÃ³sito).
6. **Montagem** â€” concatena, casa Ã¡udio/vÃ­deo sem cortar fala, comprime, envia ao Telegram.

## PrÃ©-requisitos

- `AGNES_API_KEY` em `~/projetos/agnes-nei/.env` (lida em runtime; nunca versionada)
- inemavox em `localhost:8010` (narraÃ§Ã£o) Â· `ffmpeg`/`ffprobe` no PATH
- openpcbot `.env` com `TELEGRAM_BOT_TOKEN` + `ALLOWED_CHAT_ID` (envio)

Mapa completo (endpoints, credenciais, limites, falhas conhecidas): **[`dependencias.md`](dependencias.md)**.

## Estrutura

```
pipeline.py            motor (imagem, vÃ­deo, TTS, montagem, envio)
rodar.py               orquestra uma histÃ³ria de ponta a ponta (idempotente)
revisao.py             revisÃ£o de dicÃ§Ã£o antes do TTS
dependencias.md        o que o projeto consome (Agnes, inemavox, ffmpeg, Telegram)
historias/exemplo.py   molde comentado â€” copie para criar a sua
skills/                videos-agnes e imagens-agnes (as skills do projeto)
```

---

Projeto adaptado da comunidade INEMA TDS - Marca Arckhe