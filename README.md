ï»¿# videos-agnes

HistêÂ³ria ê¢â â filme animado narrado via **Agnes AI** (custo US$ 0). VocêÂª dêÂ¡ o conto e os
personagens; o pipeline devolve o MP4 narrado.

Guia: https://linnoff88-dev.github.io/arckhe-videos-agnes/guia/ êÂ· Skills: `videos-agnes` (filme) e `imagens-agnes` (imagem avulsa).

```bash
python3 rodar.py exemplo          # gera o filme de exemplo (êÂ¢ncorasê¢â âcenasê¢â ânarraêÂ§êÂ£oê¢â âclipesê¢â âmontagemê¢â âTelegram)
cp historias/exemplo.py historias/minha.py   # e preencha
python3 rodar.py minha

# NOVO (2026-10-13): imagem pronta -> vêÂ­deo de N segundos
python3 imagem_video.py arte.png --segundos 15 --proporcao 1:1 --saida ~/projetos/output/arckhe-videos-agnes/x
```

> ê¢âºâ **2026-10-13: o `agnes-video-v2.0` saiu da API** ê¢â¬â some do `/v1/models` e responde
> `503 No available channel for model agnes-video-v2.0`. O êÂºnico modelo de vêÂ­deo êÂ© o
> **`agnes-video-2.5-flash`**, e o pipeline foi migrado para ele (`mode:"keyframe"`, `seconds` 4ê¢â¬â12).
> O que estêÂ¡ abaixo sobre o v2.0 fica como histêÂ³rico.

## Exemplo: imagem ê¢â â vêÂ­deo de 15 s (2026-10-13)

Arte de anêÂºncio da ArckhêÂ© (1:1) virou vêÂ­deo de 15 s ê¢â¬â ver [`exemplos/imagem-para-video/`](exemplos/imagem-para-video/)
e o vêÂ­deo no [guia](https://linnoff88-dev.github.io/arckhe-videos-agnes/guia/#exemplos).
Como o 2.5-flash faz no mêÂ¡ximo 12 s, o `imagem_video.py` gera clipes que **comeêÂ§am e terminam na prêÂ³pria
imagem** (`first_frame` = `last_frame`), o êÂºltimo termina livre, e emenda tudo: a costura nêÂ£o aparece.
Texto, logo e tela do celular ficaram firmes. Medido: ~25 min de fila por clipe, 3êâ `503 video_queue_full`
antes de aceitar o 2êÂº; saêÂ­da 704êâ704 (1:1 pedido em 720P).

---

# DocumentaêÂ§êÂ£o da API Agnes AI (medida na prêÂ¡tica)

> Tudo abaixo saiu de **~70 chamadas reais**, nêÂ£o da documentaêÂ§êÂ£o oficial. Onde a doc e a
> prêÂ¡tica divergem, estêÂ¡ marcado. Gateway: `apihub.agnes-ai.com` (roda **litellm** sobre **one-api**).
> Custo atual: **US$ 0** para imagem, vêÂ­deo e texto. Sem crêÂ©ditos.

## As 6 regras que valem dinheiro

1. **Prompts em INGLêÅ S.** NêÂ£o por qualidade (êÂ© empatada) ê¢â¬â porque em **portuguêÂªs a API bloqueia
   conteêÂºdo legêÂ­timo** com HTTP 400 (filtro de conteêÂºdo). Ex.: "usar um galho como alavanca" foi
   recusado 4êâ em PT, passou de primeira em EN.
2. **No mêÂ¡ximo 2 referêÂªncias por imagem.** 5 destroem a saêÂ­da (confete de pixels + o prompt êÂ©
   ignorado, vira cêÂ³pia das êÂ¢ncoras). 1+1 (personagens diferentes) foi o melhor resultado.
3. **Retry com backoff êÂ© obrigatêÂ³rio.** ~34% das chamadas retornam **503**; o retry recupera quase 100%.
4. **Descritor de estilo sêÂ³ com estêÂ©tica.** Palavras como `fur`, `expressive eyes`, `children's book`
   **injetam personagens** em prompts de cenêÂ¡rio (uma paisagem veio com uma menina no meio).
5. **1K para volume.** 4K custa ~150s/imagem e falha muito; 1K sai em ~32s. E **4K (23 MB) nêÂ£o serve
   como referêÂªncia** depois (teto de 10 MB por imagem de entrada).
6. **Baixar o PNG na hora** ê¢â¬â a URL de saêÂ­da êÂ© temporêÂ¡ria.

## Imagem ê¢â¬â `agnes-image-2.1-flash`

`POST /v1/images/generations`

```bash
curl https://apihub.agnes-ai.com/v1/images/generations \
  -H "Authorization: Bearer $AGNES_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"agnes-image-2.1-flash","prompt":"...","size":"1312x736",
       "extra_body":{"response_format":"url"}}'
```

| ParêÂ¢metro | Notas |
|---|---|
| `model` | `agnes-image-2.1-flash` |
| `prompt` | **em inglêÂªs** |
| `size` | `1K`..`4K` **ou pixels exatos** (`1312x736`). Ver o ponto do `ratio` abaixo |
| `ratio` | `1:1 16:9 9:16 4:3 3:4 2:3 3:2 21:9`. Default `1:1` |
| `extra_body.image` | array de refs (URL pêÂºblica ou **data URI base64**) ê¢â â img2img |
| `extra_body.response_format` | `url` \| `b64_json`. **NêÂ£o** pêÂ´r no nêÂ­vel raiz (HTTP 400) |

**NêÂ£o existe `seed` nem LoRA** na imagem. Params desconhecidos sêÂ£o **descartados em silêÂªncio**
(litellm `drop_params`) ê¢â¬â HTTP 200 **nêÂ£o** prova que o parêÂ¢metro foi usado.

### Os trêÂªs modelos de imagem (medido 2026-09-01)

`2.0-flash`, `2.1-flash` e `2.5-flash` estêÂ£o **todos liberados**, no mesmo endpoint e com o
**mesmo schema** (mesma resposta: `url`, `b64_json`, `revised_prompt`).

| | 2.0-flash | 2.1-flash (em uso) | 2.5-flash |
|---|---|---|---|
| `size` 1K / pixels | ê¢Åâ¦ | ê¢Åâ¦ | ê¢Åâ¦ |
| `ratio` em text2img | ê¢Åâ¦ 1K+16:9 ê¢â â 1312êâ736 | ê¢Åâ¦ | ê¢Åâ¦ |
| `seed` | ignorado | ignorado | ignorado |
| img2img **5 refs** | ê¢â¬â | ê¢Å¡Â ê¯Â¸Â **duplicou o personagem** | ê¢Åâ¦ **nêÂ£o duplicou** (n=1) |

O 2.5-flash êÂ© o **candidato** para trocar o 2.1 ê¢â¬â o ganho plausêÂ­vel êÂ© aguentar mais referêÂªncias
(que êÂ© o gargalo do model sheet). Ainda **nêÂ£o** êÂ© regra: o teste foi com 5 cêÂ³pias da mesma imagem.
MediêÂ§êÂµes completas em **[MODELOS.md](MODELOS.md)**.

### ContradiêÂ§êÂµes medidas (doc êâ prêÂ¡tica)

- ê¢Å¡Â ê¯Â¸Â **`ratio` em img2img ê¢â¬â NêÆO reproduz mais.** Estava documentado como "ignorado" (voltava
  1024êâ1024 com referêÂªncia). Em **2026-09-01** o mesmo teste devolveu **1312êâ736** no 2.1 e no 2.5.
  **Contorno segue vêÂ¡lido e êÂ© mais seguro:** `size` em **pixels explêÂ­citos** (`"1312x736"`).
- ê¢Å¡Â ê¯Â¸Â O guia diz "3K/4K = 1 img/min". **NêÂ£o observei esse limite** ê¢â¬â duas chamadas 4K consecutivas
  passaram, sem 429.
- ê¢Å¡Â ê¯Â¸Â NêÂ£o hêÂ¡ **cota real** consultêÂ¡vel. `/v1/dashboard/billing/*` devolve valores de preenchimento
  (`hard_limit_usd: 100000000`, `total_usage: 0`). O êÂºnico medidor de saturaêÂ§êÂ£o êÂ© a taxa de 503.

### ReferêÂªncias (`extra_body.image`) ê¢â¬â o que preserva e o que nêÂ£o

- Preserva **estilo e composiêÂ§êÂ£o** ê¢Åâ¦. **NêÆO** trava **identidade de personagem** com 1 ref (o rosto
  muda). Com **2 refs** a identidade melhora muito.
- **Model sheet:** gerar N vistas independentes em text2img dêÂ¡ N personagens diferentes. O certo êÂ©
  **1 êÂ¢ncora-mêÂ£e em text2img** e as demais vistas **derivadas dela via img2img** (mesmo indivêÂ­duo).
- Teto: **2 refs êÂºteis**, **10 MB por imagem**.

### Defeitos do modelo e como evitar

- **Cauda/cabeêÂ§a dupla** em **pose frontal simêÂ©trica** (bug de espelhamento). Evitar frontal (usar
  perfil/trêÂªs-quartos) e pedir `exactly one tail, one head` ê¢â¬â **positivo**; nunca "no two tails"
  (a negaêÂ§êÂ£o vira atrator e o bug volta).
- **Texto:** curto e grande funciona (têÂ­tulo, uma palavra); denso vira sopa de letras. Revisar a
  grafia êÂ  mêÂ£o (o modelo jêÂ¡ escreveu "SUU" por "SEU").
- **Estilo sequestra o assunto:** "futurista" deixou um esquilo ruivo prateado; "castanha" virou
  cupcake em 7/10 estilos. ReforêÂ§ar o atributo no prompt.
- Modelo **forte em cenêÂ¡rio/paisagem, fraco em personagem**. Avatar humano fotorrealista sai bem.

## VêÂ­deo ê¢â¬â `agnes-video-v2.0`

AssêÂ­ncrono: `POST /v1/videos` ê¢â â `GET /agnesapi?video_id=<ID>` (`queued`ê¢â â`in_progress`ê¢â â`completed`|`failed`).

```bash
curl -X POST https://apihub.agnes-ai.com/v1/videos \
  -H "Authorization: Bearer $AGNES_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"agnes-video-v2.0","prompt":"Smooth cARCKHÉtic transition between the keyframes...",
       "num_frames":81,"frame_rate":24,"width":1312,"height":736,
       "extra_body":{"image":["<A>","<B>"],"mode":"keyframes"}}'
```

| Fato | Status |
|---|---|
| `mode: "keyframes"` com par Aê¢â âB | ê¢Åâ¦ interpola de verdade, personagem consistente no movimento |
| 3+ keyframes | ê¢Åâ¦ aceito |
| **`seed`** | ê¢Åâ¦ **existe no vêÂ­deo** (na imagem nêÂ£o!) êÂ· **`negative_prompt`** tambêÂ©m |
| `num_frames` | regra **8n+1** (1, 9, 17ê¢â¬Â¦); teto **depende da resoluêÂ§êÂ£o** (medido 2026-08-31, ver abaixo); `seconds = num_frames / frame_rate` |
| `mode: "ti2vid"` | ê¢Åâ¦ imagem êÂºnica + movimento sutil (uma êÂ¢ncora, deriva menos que Aê¢â âB) |
| **RATE LIMIT ê¢â¬â criaêÂ§êÂ£o** | **6 requisiêÂ§êÂµes/min** no `POST /v1/videos` ê¢â â HTTP 429 (medido 2026-08-31: erra no 7êÂº; a mensagem da API diz `allows 6 requests per 1 minute(s)`). Vale para **todos** os modelos de vêÂ­deo ê¢â¬â o 2.5-flash tem o mesmo teto |
| **RATE LIMIT ê¢â¬â status** | ê¢Å¡Â ê¯Â¸Â o **polling** (`GET /agnesapi`) TAMBêâ°M êÂ© limitado (`video status query rate limit`). EspaêÂ§ar as consultas (ê¢â°Â¥15s), nêÂ£o sêÂ³ a criaêÂ§êÂ£o |
| Keyframes por **base64** | ê¢Åâ¦ funciona ê¢â¬â a doc diz que exige URL pêÂºblica, **mentira** |
| ê¢Å¡Â ê¯Â¸Â `size` da resposta **mente** | pede `1312x736`, entrega **1280x704** (nem 16:9 exato). **Medir com ffprobe** |
| Tempo | 19ê¢â¬â50s por clipe de ~3,4s |

### Limite de duraêÂ§êÂ£o do clipe (medido 2026-08-31)

O teto **nêÂ£o êÂ© 441** como estava documentado ê¢â¬â êÂ© **481 em 720p**, e varia com a resoluêÂ§êÂ£o.
A prêÂ³pria API devolve a tabela no erro 400:

| ResoluêÂ§êÂ£o | MêÂ¡x `num_frames` | DuraêÂ§êÂ£o @24fps |
|---|---|---|
| **480p** (qualquer proporêÂ§êÂ£o) | **961** | 40,0s |
| **720p** (qualquer proporêÂ§êÂ£o) | **481** | 20,0s |
| **1080p** (qualquer proporêÂ§êÂ£o) | **241** | 10,0s |

A proporêÂ§êÂ£o (16:9, 4:3, 1:1, 3:4, 9:16) **nêÂ£o altera** o teto ê¢â¬â sêÂ³ a resoluêÂ§êÂ£o altera.
O limite êÂ© em **frames**, nêÂ£o em segundos: `seconds = num_frames / frame_rate`.
Fora da regra 8n+1 ê¢â â 400 (`num_frames must equal 8 * n + 1`); acima do teto ê¢â â 400 com a tabela.

O pipeline usa 720p (`1312x736` ê¢â â entrega `1280x704`) e limitava em 441 por engano:
**perdia ~1,7s por clipe** (441 ê¢â â 481 frames = 18,4s ê¢â â 20,0s).

## TêÂ©cnica multi-plano (FUTURO ê¢â¬â parada por causa dos rate limits)

**Independente de modelo** ê¢â¬â vale pra qualquer gerador de vêÂ­deo por keyframe (Agnes, Kling, Veoê¢â¬Â¦),
nêÂ£o êÂ© especêÂ­fico da Agnes. Fica documentada aqui para adoêÂ§êÂ£o quando os limites de vêÂ­deo afrouxarem.

O problema: a interpolaêÂ§êÂ£o Aê¢â âB tem **dois defeitos distintos**.
1. **Defeito de vêÂ­deo** (dentro do clipe): o morph inventa o "entre" ê¢â¬â objetos se atravessam,
   movimento vaza (o pêÂ¡ssaro voa e a barraca "bate asas"), coisas surgem/caem sem razêÂ£o, a roupa
   se deforma durante o gesto. Piora quanto mais **longo** o clipe (esticar pra 18s êÂ© onde desmorona).
2. **Defeito de imagem** (no corte entre clipes): `cena-N-b` e `cena-(N+1)-a` sêÂ£o gerados
   separadamente ê¢â â derivam ê¢â â a roupa/rosto **muda no corte**.

A têÂ©cnica ataca os dois:
- **Planos curtos + corte seco** ê¢â¬â quebrar cada beat da narraêÂ§êÂ£o em 3ê¢â¬â4 planos de ~3,4s
  (o ponto doce do modelo) em vez de 1 morph longo. Corte nêÂ£o interpola ê¢â â zero defeito de vêÂ­deo.
  Mistura `keyframes` (Aê¢â âB onde hêÂ¡ aêÂ§êÂ£o) com `ti2vid` (imagem viva onde êÂ© sêÂ³ atmosfera).
- **ReferêÂªncia encadeada** ê¢â¬â cada plano gera usando o **plano anterior** como referêÂªncia
  (`extra_body.image=[frame_anterior]`), nêÂ£o sêÂ³ a êÂ¢ncora. A roupa/estado carrega adiante ê¢â â
  mata o defeito de imagem no corte. (Testado: 3 planos da "noite gelada", figurino idêÂªntico.)

Por que estêÂ¡ **parada**: multiplica as chamadas de vêÂ­deo (1 clipe/cena ê¢â â 3ê¢â¬â4), e os **trêÂªs** rate
limits de vêÂ­deo (criaêÂ§êÂ£o 6/min + status query) tornam o forno longo demais hoje. Quando os limites
afrouxarem ê¢â¬â ou num modelo sem esse gargalo ê¢â¬â vira o default. Comprovado num teste de uma cena
(morph de 13s êâ 4 planos curtos cortados, mesma narraêÂ§êÂ£o): o figurino se manteve e o movimento
ficou mais limpo.

## Modelos disponêÂ­veis (`GET /v1/models`)

> Todas as mediêÂ§êÂµes brutas (schemas, erros que revelaram os limites, testes A/B e o que **ainda
> nêÂ£o** foi confirmado) estêÂ£o em **[MODELOS.md](MODELOS.md)**.

Listagem ao vivo em **2026-10-13** (6 modelos): `agnes-video-2.5-flash`, `agnes-3.0-flash` (novo),
`agnes-image-2.1-flash`, `agnes-image-2.0-flash`, `agnes-2.5-flash`, `agnes-image-2.5-flash`.
**Sem `agnes-video-v2.0`** (503 no channel) e sem `agnes-2.0-flash`.

Listagem anterior, **2026-09-01** (7 modelos ê¢â¬â a lista MUDA: em 2026-08-31 eram 11):

| Tipo | Modelos |
|---|---|
| Imagem | `agnes-image-2.5-flash` êÂ· `agnes-image-2.1-flash` (em uso) êÂ· `agnes-image-2.0-flash` |
| VêÂ­deo | `agnes-video-2.5-flash` ê¢Åâ¦ (em uso desde 2026-10-13) êÂ· ~~`agnes-video-v2.0`~~ (saiu em 2026-10) |
| Texto/visêÂ£o | `agnes-2.5-flash` êÂ· `agnes-2.0-flash` |

ê¢âºâ **`agnes-video-2.5` (nêÂ£o-flash) sumiu da listagem em 2026-09-01** ê¢â¬â e continua barrado se
chamado direto: `503 ê¢â¬â No available channel for model agnes-video-2.5 under group TokenPlan`.
Os `agnes-2.5-pro*` tambêÂ©m sumiram da lista. Aparecer no `/v1/models` nêÂ£o garante canal, e
**nêÂ£o aparecer nêÂ£o êÂ© permanente**: a listagem oscila.

## `agnes-video-2.5-flash` ê¢â¬â schema PRêâPRIO (medido 2026-09-01)

**NêÂ£o êÂ© o mesmo endpoint lêÂ³gico do v2.0.** O 2.5-flash rejeita quase todos os campos do 2.0:
`num_frames`, `frame_rate`, `width`, `height`, `quality`, `resolution` ê¢â â **400 `forbidden field`**.
A API valida campo a campo e devolve os valores vêÂ¡lidos no erro ê¢â¬â foi assim que a tabela abaixo
foi levantada.

| Campo | Valor |
|---|---|
| `mode` (**obrigatêÂ³rio**) | `text` êÂ· `reference` êÂ· `keyframe` ê¢â¬â (`ti2vid`, `keyframes`, `t2v`, `i2v` ê¢â â `invalid mode`) |
| `seconds` | **string**, `"4"`ê¢â¬â`"12"` (`seconds must be in [4, 12]`); nêÂºmero puro ê¢â â `invalid_json` |
| `aspect_ratio` | `21:9` êÂ· `16:9` êÂ· `4:3` êÂ· `1:1` êÂ· `3:4` êÂ· `9:16` |
| `size` | a API aceita `720P`, `960P`, `2K` **na doc do erro**, mas **nesta assinatura sêÂ³ `720P`**: pedir 2K ê¢â â 400 `size must be 720P` |
| `images` | modo `reference`: **atêÂ© 5** (`images length must not exceed 5`); aceita tambêÂ©m `audios` e `videos` |
| `first_frame` / `last_frame` | modo `keyframe` (`keyframe mode requires first_frame and/or last_frame`) |
| polling | **`GET /v1/videos/<task_id>`** ê¢â¬â o `GET /agnesapi?video_id=` do v2.0 devolve **404 task not found** para tarefas 2.5 |
| rate limit | mesmo teto: **6 req/min** (o 429 conta requisiêÂ§êÂµes invêÂ¡lidas tambêÂ©m) |

Teste real (2026-09-01): `mode:"text"`, `seconds:"4"`, `aspect_ratio:"16:9"` ê¢â â **completed em 62s**,
custo US$ 0, MP4 em `platform-outputs.agnes-ai.space`. ffprobe: **1280x704 @24fps, 4,46s / 107 frames**
ê¢â¬â ou seja, o `size` continua mentindo (16:9 pedido, 1280x704 entregue) e a duraêÂ§êÂ£o real passa um
pouco do `seconds` pedido.

### 2.0 êâ 2.5-flash ê¢â¬â o que cada um ganha

| | `agnes-video-v2.0` (em uso) | `agnes-video-2.5-flash` |
|---|---|---|
| DuraêÂ§êÂ£o | `num_frames` 8n+1, teto por resoluêÂ§êÂ£o: **480p 961 (40s)** êÂ· 720p 481 (20s) êÂ· 1080p 241 (10s) | **4ê¢â¬â12s**, em passo de segundo |
| Controle fino | frame a frame (`num_frames`/`frame_rate`) | sêÂ³ segundos inteiros |
| ResoluêÂ§êÂ£o | `width`/`height` livres (720p em uso) | sêÂ³ `720P` neste plano |
| ReferêÂªncias | `extra_body.image` ê¢â¬â na prêÂ¡tica **mêÂ¡x. 2 êÂºteis** (5 destroem a imagem) | **atêÂ© 5** declaradas (nêÂ£o testado em qualidade) |
| Aê¢â âB | `mode:"keyframes"` | `mode:"keyframe"` (`first_frame`/`last_frame`) |
| Multimodal | ê¢â¬â | aceita `audios` e `videos` como referêÂªncia |

**AtêÂ© 2026-09 o pipeline ficava no v2.0** porque os clipes passavam de 12 s. **Desde 2026-10-13 o v2.0
nêÂ£o existe mais** e o pipeline usa o 2.5-flash: `seconds` = duraêÂ§êÂ£o da fala arredondada para cima
(4ê¢â¬â12); fala acima de 12 s congela o êÂºltimo quadro na montagem (`tpad`), sem cortar a fala.

### Cota diêÂ¡ria de vêÂ­deo ê¢â¬â o que êÂ© fato, o que estêÂ¡ em aberto

| AfirmaêÂ§êÂ£o | Fonte | Status |
|---|---|---|
| **500 s/dia de vêÂ­deo no `agnes-video-v2.0`** | **painel da conta** (visto pelo usuêÂ¡rio, 2026-09-01) | ê¢Åâ¦ confirmado pelo painel ê¢â¬â **nêÂ£o** pela API |
| Cota diêÂ¡ria do `agnes-video-2.5-flash` | ê¢â¬â | ê°Å¸âÂ¬ **em teste** (mediêÂ§êÂ£o empêÂ­rica em andamento, 2026-09-01). NêÂ£o assumir que êÂ© a mesma do 2.0 |
| "200 s/dia" | terceiros / interface promocional | ê¢Å¡Â ê¯Â¸Â **nêÂ£o confirmado** aqui |
| "2.5 Flash grêÂ¡tis temporariamente em 720p" | doc de terceiro (`video.lichuanyang.top`) | ê¢Å¡Â ê¯Â¸Â plausêÂ­vel ê¢â¬â bate com o fato de que aqui **sêÂ³ 720P êÂ© aceito** e o custo êÂ© US$ 0, mas a palavra "temporariamente" nêÂ£o tem confirmaêÂ§êÂ£o nossa |
| "Video 2.5 lanêÂ§ado em 2026-08-27" | doc de terceiro | ê¢Å¡Â ê¯Â¸Â nêÂ£o verificêÂ¡vel pela API (o `created` do `/v1/models` êÂ© fixo/falso: 1626777600 para todos) |
| 1080p / 2K no 2.5 "na versêÂ£o paga" | doc de terceiro | ê¢ÂÅ **contradito pela API nesta conta**: pedir 2K ê¢â â 400 `size must be 720P` |

**Regra:** a API **nêÂ£o** expêÂµe cota (ver logo abaixo). Tudo que for nêÂºmero de cota vem do painel ou
de mediêÂ§êÂ£o empêÂ­rica ê¢â¬â anotar sempre a fonte e a data, porque muda.

### Cota / limites da assinatura ê¢â¬â nêÂ£o sêÂ£o consultêÂ¡veis (verificado 2026-08-31)

`/v1/rate_limits`, `/v1/limits` e `/v1/me` ê¢â â **404**. `/v1/models/<id>` ê¢â â `model_not_found`
(sêÂ³ a listagem existe). `/v1/dashboard/billing/subscription` devolve placeholder
(`hard_limit_usd: 100000000`, `total_usage: 0`, `has_payment_method: true`, `access_until: 0`),
igual para qualquer plano. NêÂ£o hêÂ¡ headers `X-RateLimit-*`: **o 429 êÂ© o êÂºnico aviso**.
Limite sêÂ³ se mede empiricamente.

## Riscos

Sem SLA no plano gratuito; cotas e polêÂ­ticas podem mudar. No free, **seus dados podem treinar os
modelos** (salvo opt-out). Usar como camada gratuita de alto volume com fallback ê¢â¬â nunca como
fornecedor êÂºnico crêÂ­tico.

---

## Como o pipeline aplica isso

`historias/<nome>.py` (spec) ê¢â â `rodar.py`:

1. **êâncoras** ê¢â¬â model sheet derivado (mêÂ£e em text2img, resto por img2img).
2. **Cenas** ê¢â¬â 2 imagens por cena (A abre / B fecha), ê¢â°Â¤ 2 refs, `size` em pixels.
3. **RevisêÂ£o de dicêÂ§êÂ£o** (`revisao.py`) ê¢â¬â nêÂºmero/moeda por extenso etc. antes do TTS, preservando o texto original.
4. **NarraêÂ§êÂ£o** ê¢â¬â ARCKHÉvox `bella` (chatterbox) local; a fala define a duraêÂ§êÂ£o de cada clipe.
5. **Clipes** ê¢â¬â keyframe Aê¢â âB (`agnes-video-2.5-flash`, `first_frame`/`last_frame`), `seconds` casado com a narraêÂ§êÂ£o (teto 12 s), throttle de 6/min (o pipeline pausa a cada 4 ê¢â¬â conservador de propêÂ³sito).
6. **Montagem** ê¢â¬â concatena, casa êÂ¡udio/vêÂ­deo sem cortar fala, comprime, envia ao Telegram.

## PrêÂ©-requisitos

- `AGNES_API_KEY` em `~/projetos/agnes-nei/.env` (lida em runtime; nunca versionada)
- ARCKHÉvox em `localhost:8010` (narraêÂ§êÂ£o) êÂ· `ffmpeg`/`ffprobe` no PATH
- openpcbot `.env` com `TELEGRAM_BOT_TOKEN` + `ALLOWED_CHAT_ID` (envio)

Mapa completo (endpoints, credenciais, limites, falhas conhecidas): **[`dependencias.md`](dependencias.md)**.

## Estrutura

```
pipeline.py            motor (imagem, vêÂ­deo, TTS, montagem, envio)
rodar.py               orquestra uma histêÂ³ria de ponta a ponta (idempotente)
revisao.py             revisêÂ£o de dicêÂ§êÂ£o antes do TTS
dependencias.md        o que o projeto consome (Agnes, ARCKHÉvox, ffmpeg, Telegram)
historias/exemplo.py   molde comentado ê¢â¬â copie para criar a sua
skills/                videos-agnes e imagens-agnes (as skills do projeto)
```

---

Projeto  - ARCKHÉe