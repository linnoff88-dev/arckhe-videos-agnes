"""Pipeline generico: historia -> filme narrado.

Encapsula TUDO que foi aprendido em 2026-07-17 (ver ~/projetos/agnes-nei/NOTAS-API.md):

  imagem (agnes-image-2.1-flash)
    - prompts em INGLES (o PT apanha do filtro de conteudo -> HTTP 400)
    - `size` em pixels explicitos ("1312x736"); `ratio` e IGNORADO em img2img
    - NO MAXIMO 2 referencias — 5 destroem a imagem (confete + prompt ignorado)
    - descritor de estilo so estetico (senao injeta personagem em cenario)
    - nada de pose frontal simetrica (duplica cauda/cabeca)
    - "exactly one" POSITIVO; nunca "never two" (negacao vira atrator)
    - ~34% de 503 -> retry com backoff obrigatorio
    - salvar a URL publica (o video precisa dela; base64 tambem serve)

  model sheet
    - ancora-mae em text2img; demais vistas DERIVADAS dela por img2img
      (gerar em paralelo produz personagens diferentes)

  video (agnes-video-2.5-flash desde 2026-10-13: o agnes-video-v2.0 SAIU do /v1/models
         e responde 503 "No available channel" — nao existe mais para esta chave)
    - mode "keyframe" com first_frame/last_frame (base64 data URI funciona)
    - seconds STRING "4".."12" (teto 12 s por clipe); num_frames/width/height/frame_rate PROIBIDOS
    - size "720P" + aspect_ratio ("16:9", "1:1", "9:16"...); entrega 1280x704 em 16:9, 704x704 em 1:1
    - poll em GET /v1/videos/<id>; url em metadata.url
    - RATE LIMIT REAL: 6 req/min -> HTTP 429; 400 tambem conta no limite
    - 503 video_queue_full e comum -> esperar e repetir; fila lenta (~25 min por clipe medido 2026-10-13)

  montagem
    - narracao PRIMEIRO: a duracao da fala define os seconds de cada clipe
    - fala > 12 s: o clipe fica em 12 s e a montagem congela o ultimo quadro (tpad)
"""
import base64, datetime, json, math, os, subprocess, sys, time, urllib.request, urllib.error

def _acha_env():
    """AGNES_ENV, ou ~/projetos/agnes-nei/.env, ou ../agnes-nei/.env ao lado do projeto (ex.: /opt/agnes na VPS)."""
    aqui = os.path.dirname(os.path.abspath(__file__))
    for c in (os.environ.get('AGNES_ENV', ''), os.path.expanduser('~/projetos/agnes-nei/.env'),
              os.path.join(aqui, '..', 'agnes-nei', '.env'), os.path.join(aqui, '..', '..', '..', 'agnes-nei', '.env')):
        if c and os.path.exists(c):
            return c
    return os.path.expanduser('~/projetos/agnes-nei/.env')


# ---------- Chaves Agnes: ordem de fallback (FREE primeiro, PAGA por último) ----------
# B/C = Free/Default (pool gratuito da conta, R$0, cota diária).
# AGNES_API_TOKEN_PLAN_KEY = chave PAGA (Token Plan; cota mensal, 500 s/dia de vídeo).
# A ordem é por TAG de custo: todas as free em primeiro, a paga só quando as free falharem.
_SLOTS = (
    ('AGNES_API_KEY_B',        'free'),
    ('AGNES_API_KEY_C',        'free'),
    ('AGNES_API_TOKEN_PLAN_KEY', 'paid'),
    ('AGNES_API_KEY',          'free'),   # legado: se existir, entra como free
)

def _parse_env(p):
    """Lê um .env e devolve {NOME: valor} (valor sem aspas, nome exato)."""
    out = {}
    if not os.path.exists(p):
        return out
    for line in open(p):
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        name, _, val = line.partition('=')
        out[name.strip()] = val.strip().strip('"').strip("'")
    return out

_env = _parse_env(_acha_env())

def _keys():
    """Lista de (valor, tag) em ordem de uso: free primeiro, paid por último. Deduplica valores."""
    out = []
    for name, tag in _SLOTS:
        v = _env.get(name) or os.environ.get(name)
        if v:
            out.append((v, tag))
    seen, uniq = set(), []
    for v, t in out:
        if v not in seen:
            seen.add(v); uniq.append((v, t))
    return uniq

_KEYS = _keys()
KEY = _KEYS[0][0] if _KEYS else None   # compat: a 1ª na ordem de uso (B, free, hoje)

# ---------- Tetos diários de cota ----------
def _int_var(name, default):
    try:
        return int(_env.get(name) or os.environ.get(name) or default)
    except (TypeError, ValueError):
        return default

AGNES_DAILY_LIMIT   = _int_var('AGNES_DAILY_LIMIT', 3000)      # teto de chamadas/dia por chave
AGNES_VIDEO_SEC_LIMIT = _int_var('AGNES_VIDEO_SEC_LIMIT', 480) # teto de s/dia de vídeo (cota Token Plan = 500 s; folga 20 s)

# ---------- Contador de uso por dia (persistido em usage.json) ----------
def _usage_path():
    """usage.json fica AO LADO do .env (C:\\Users\\flori\\ARCKHÉ\\Adaptados\\usage.json)."""
    p = os.path.dirname(_acha_env())
    return os.path.join(p, 'usage.json')

def _today():
    return datetime.date.today().isoformat()

def _load_usage():
    p = _usage_path()
    if not os.path.exists(p):
        return {}
    try:
        d = json.load(open(p))
        if d.get('date') != _today():
            # virou dia: zera contadores (mantém só a data)
            return {'date': _today(), 'keys': {}}
        return d
    except Exception:
        return {}

def _usage():
    global _USAGE
    if '_USAGE' not in globals():
        _USAGE = _load_usage()
        _USAGE.setdefault('keys', {})
    return _USAGE

def _save_usage():
    p = _usage_path()
    json.dump(_usage(), open(p, 'w'), indent=2)

def _record(key, kind, amount=1):
    """Registra uso da chave no uso.json. kind: 'img' | 'vid' | 'text'."""
    u = _usage()
    d = _today()
    k = key[:16]   # chave curta como id
    rec = u['keys'].setdefault(k, {})
    if rec.get('date') != d:
        rec.update({'date': d, 'imgs': 0, 'vids_s': 0, 'texts': 0})
    if kind == 'img':
        rec['imgs'] = rec.get('imgs', 0) + amount
    elif kind == 'vid':
        rec['vids_s'] = rec.get('vids_s', 0) + int(amount)
    elif kind == 'text':
        rec['texts'] = rec.get('texts', 0) + amount
    _save_usage()

def _chave_disponivel(key):
    """Checa se a chave ainda tem cota diária (sem chamar a API)."""
    u = _usage()
    rec = u['keys'].get(key[:16], {})
    if rec.get('date') != _today():
        return True   # virou dia, zerado
    # cota de vídeo (só importa pra chave paga, mas o teto é global)
    if rec.get('vids_s', 0) >= AGNES_VIDEO_SEC_LIMIT:
        return False
    # cota total de chamadas
    total = rec.get('imgs', 0) + rec.get('texts', 0)
    if total >= AGNES_DAILY_LIMIT:
        return False
    return True

def _resumo_uso():
    u = _usage()
    lines = []
    for k, r in u.get('keys', {}).items():
        if r.get('date') != _today():
            continue
        total = r.get('imgs', 0) + r.get('texts', 0)
        lines.append(f'  {k}…  imgs={r.get("imgs",0):>4}  vids={r.get("vids_s",0):>4}s  '
                     f'texts={r.get("texts",0):>4}  total={total}/{AGNES_DAILY_LIMIT}')
    return '\n'.join(lines) if lines else '  (vazio)'
IMG_API = 'https://apihub.agnes-ai.com/v1/images/generations'
VID_API = 'https://apihub.agnes-ai.com/v1/videos'
VID_GET = 'https://apihub.agnes-ai.com/v1/videos/'   # 2.5: /v1/videos/<id> (o /agnesapi do v2.0 da 404)
VIDEO_MODEL = 'agnes-video-2.5-flash'   # agnes-video-v2.0 saiu da API em 2026-10 (503 no channel)
ASPECT = '16:9'
VOX = 'http://localhost:8010'
FPS, SEED = 24, 12345
ESPERA_VIDEO = 2700   # teto de polling por clipe (45min). 30min deixava job lento virar buraco no filme

STYLE = ('Pixar-style 3D animated feature film render, soft cARCKHÉtic lighting, warm color palette, '
         'shallow depth of field, restrained natural saturation')
SO_UM = 'Exactly one of each character, one head each, no duplicates, natural anatomy.'
MESMO = ('Keep exactly the same characters as in the reference images: same faces, same hair color, '
         'same eye color, same clothes, same proportions.')


def _rota(chave, tag, i, n):
    """Marca qual chave está sendo usada (loga explicitamente quando entra a PAGA)."""
    label = 'PAGA' if tag == 'paid' else 'FREE'
    print(f'    chave {label} ({chave[:10]}… [{i+1}/{n}]', flush=True)


def _post(url, body, timeout=400, kind=None, amount=1):
    """POST com fallback por chave.

    kind: 'img' | 'vid' | 'text' — usado pra registrar em usage.json.
    amount: pra vídeo é a quantidade de SEGUNDOS gerados (ex.: 12); pra imagem/texto é 1.
    Em 401/429/503: rola pra próxima chave. Se todas falharem: levanta com resumo.
    """
    global _KEYS
    last_err = None
    n = len(_KEYS)
    for i, (k, tag) in enumerate(_KEYS):
        # Teto de cota (local, sem chamar a API): se estourou, pula sem gastar
        if not _chave_disponivel(k):
            label = 'PAGA' if tag == 'paid' else 'FREE'
            print(f'    chave {label} ({k[:10]}…) sem cota diária -> próxima', flush=True)
            continue
        _rota(k, tag, i, n)
        try:
            r = urllib.request.Request(url, data=json.dumps(body).encode())
            r.add_header('Authorization', 'Bearer ' + k)
            r.add_header('Content-Type', 'application/json')
            d = json.loads(urllib.request.urlopen(r, timeout=timeout).read())
            _record(k, kind, amount)
            return d
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (401, 429, 503) and i < n - 1:
                print(f'    HTTP {e.code} -> tentando próxima', flush=True)
                continue
            raise
    # Todas as chaves estouraram (ou falharam)
    if last_err is None:
        print('❌ NENHUMA chave Agnes disponível (todas acima do teto diário).', flush=True)
        print(_resumo_uso(), flush=True)
        print('Aguarde a virada de dia (cota free) ou o reset do window 5h (cota paga).', flush=True)
        sys.exit(2)
    raise last_err


def _get(url, timeout=120):
    """GET com fallback por chave (mesmo padrêo de _post, mas sem kind/amount)."""
    global _KEYS
    last_err = None
    n = len(_KEYS)
    for i, (k, tag) in enumerate(_KEYS):
        if not _chave_disponivel(k):
            label = 'PAGA' if tag == 'paid' else 'FREE'
            print(f'    chave {label} ({k[:10]}…) sem cota diária -> próxima', flush=True)
            continue
        _rota(k, tag, i, n)
        try:
            r = urllib.request.Request(url)
            r.add_header('Authorization', 'Bearer ' + k)
            return json.loads(urllib.request.urlopen(r, timeout=timeout).read())
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (401, 429, 503) and i < n - 1:
                print(f'    HTTP {e.code} -> tentando próxima', flush=True)
                continue
            raise
    if last_err is None:
        print('❌ NENHUMA chave Agnes disponível (todas acima do teto diário).', flush=True)
        print(_resumo_uso(), flush=True)
        sys.exit(2)
    raise last_err


def dur(p):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                        '-of', 'csv=p=0', p], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def gerar_imagem(dest, prompt, refs=None, tentativas=5):
    """text2img (refs=None) ou img2img (<=2 refs). Devolve a URL publica."""
    if refs and len(refs) > 2:
        raise ValueError(f'{len(refs)} refs — o teto util e 2 (NOTAS §5.1)')
    texto = f'{prompt} {MESMO} {SO_UM} {STYLE}' if refs else f'{prompt} {SO_UM} {STYLE}'
    body = {'model': 'agnes-image-2.1-flash', 'prompt': texto,
            'size': '1312x736', 'extra_body': {'response_format': 'url'}}
    if refs:
        body['extra_body']['image'] = refs
    for t in range(1, tentativas + 1):
        try:
            d = _post(IMG_API, body, kind='img', amount=1)   # registra 1 imagem no uso.json
            u = d['data'][0]['url']
            b = urllib.request.urlopen(u, timeout=180).read()
            open(dest, 'wb').write(b)
            import struct
            w, h = struct.unpack('>II', b[16:24])
            print(f'  [{os.path.basename(dest)}] {w}x{h} {len(b)//1024}KB · {len(refs) if refs else 0} refs', flush=True)
            return u
        except SystemExit:
            raise
        except Exception as e:
            print(f'    falha {t}: {str(e)[:80]}', flush=True)
            time.sleep(4 * t)
    return None


def segundos_25(frames):
    """frames (24fps) -> seconds string 4..12 aceito pelo 2.5-flash."""
    return str(int(min(12, max(4, math.ceil(frames / FPS - 0.1)))))   # pra cima (clipe >= fala), com folga de 0,1 s


def gerar_video(dest, kf_a, kf_b, prompt, frames, tentativas=6):
    body = {'model': VIDEO_MODEL,
            'prompt': f'Smooth cARCKHÉtic transition between the keyframes: {prompt}. '
                      f'Natural motion, consistent characters and style, cARCKHÉtic camera.',
            'mode': 'keyframe', 'seconds': segundos_25(frames), 'n': 1,
            'size': '720P', 'aspect_ratio': ASPECT, 'first_frame': kf_a}
    if kf_b:
        body['last_frame'] = kf_b
    seg = int(body['seconds'])
    vid = None
    for t in range(1, tentativas + 1):
        try:
            d = _post(VID_API, body, timeout=300, kind='vid', amount=seg)   # registra SEGUNDOS no uso.json
            vid = d.get('id') or d.get('task_id') or d.get('video_id')
            break
        except SystemExit:
            # _post abortou (todas as chaves estouraram o teto diário) -> para o pipeline
            raise
        except urllib.error.HTTPError as e:
            msg = e.read()[:120].decode(errors='ignore')
            print(f'    HTTP {e.code}: {msg}', flush=True)
            time.sleep(70 if e.code == 429 else 30 * t)   # 429 = rate limit 6/min; 503 = video_queue_full
        except Exception as e:
            print(f'    erro: {str(e)[:80]}', flush=True)
            time.sleep(6 * t)
    nome = os.path.basename(dest)
    if not vid:
        print(f'  ❌ [{nome}] a API nao aceitou o job apos {tentativas} tentativas', flush=True)
        return None
    t0 = time.time()
    while time.time() - t0 < ESPERA_VIDEO:
        try:
            d = _get(VID_GET + vid)
            st = d.get('status')
            if st == 'completed':
                u = (d.get('video_url') or d.get('url') or (d.get('metadata') or {}).get('url')
                     or (d.get('data') or [{}])[0].get('url'))
                if not u:
                    print(f'  ❌ [{nome}] completou sem URL: {json.dumps(d)[:150]}', flush=True)
                    return None
                open(dest, 'wb').write(urllib.request.urlopen(u, timeout=300).read())
                print(f'  [{nome}] {dur(dest):.1f}s', flush=True)
                return dest
            if st == 'failed':
                print(f'  ❌ [{nome}] falhou: {json.dumps(d)[:150]}', flush=True)
                return None
        except Exception:
            pass
        time.sleep(12)
    # Falha SILENCIOSA historica: o job fica in_progress alem do teto e o clipe some do filme.
    print(f'  ❌ [{nome}] timeout de {ESPERA_VIDEO//60}min ainda em processamento '
          f'(video_id={vid}) — rode de novo para retomar so este clipe', flush=True)
    return None


def keyframe(png, url=None):
    """URL publica, ou data URI base64 do PNG local (funciona, apesar da doc dizer que nao)."""
    if url:
        return url
    return 'data:image/png;base64,' + base64.b64encode(open(png, 'rb').read()).decode()


def narrar(dest, texto, voz='bella', ref_dir='/home/nmaldaner/projetos/timesmkt3/media/voice-refs'):
    """TTS local (ARCKHÉvox chatterbox). bella = tom de storytelling."""
    import uuid
    ref = f'{ref_dir}/{voz}.wav'
    cfg = {'text': texto, 'engine': 'chatterbox', 'voice': voz, 'lang': 'pt'}
    b = '----arckhe' + uuid.uuid4().hex
    partes = [f'--{b}\r\nContent-Disposition: form-data; name="config_json"\r\n\r\n{json.dumps(cfg)}\r\n'.encode(),
              f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{voz}.wav"\r\n'
              f'Content-Type: audio/wav\r\n\r\n'.encode() + open(ref, 'rb').read() + b'\r\n',
              f'--{b}--\r\n'.encode()]
    r = urllib.request.Request(f'{VOX}/api/jobs/tts/upload', data=b''.join(partes))
    r.add_header('Content-Type', f'multipart/form-data; boundary={b}')
    j = json.loads(urllib.request.urlopen(r, timeout=120).read())
    jid = j.get('job_id') or j.get('id')
    t0 = time.time()
    while time.time() - t0 < 900:
        d = json.loads(urllib.request.urlopen(f'{VOX}/api/jobs/{jid}', timeout=30).read())
        if d.get('status') in ('completed', 'done', 'finished'):
            open(dest, 'wb').write(urllib.request.urlopen(f'{VOX}/api/jobs/{jid}/audio', timeout=180).read())
            return dur(dest)
        if d.get('status') in ('failed', 'error'):
            return None
        time.sleep(5)
    return None


def frames_para(segundos):
    """Frames @24fps para a duracao; o gerar_video converte em seconds 4..12 (teto do 2.5-flash)."""
    return max(4 * FPS, min(12 * FPS, int(round(segundos * FPS))))


def _sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print('   ffmpeg:', r.stderr[-200:])
    return r.returncode == 0


def montar(D, n_cenas, saida_base, parcial=False):
    """Concatena os clipes; casa cada fala com seu clipe (padding, nunca corta fala).

    ABORTA se faltar clipe: um furo no meio nao pode virar filme entregue como se
    estivesse inteiro (foi o que aconteceu com luna2 — 1 de 4 cenas foi pro Telegram).
    `parcial=True` monta assim mesmo, para inspecao manual.
    """
    faltando = [c for c in range(1, n_cenas + 1)
                if not os.path.exists(f'{D}/video/clipe-{c:02d}.mp4')]
    if faltando:
        alvo = f'{D}/{saida_base}.mp4'
        print(f'  ❌ MONTAGEM ABORTADA — faltam {len(faltando)}/{n_cenas} clipes: '
              + ', '.join(f'cena {c:02d}' for c in faltando), flush=True)
        if not parcial:
            print('     rode de novo para gerar so o que falta (o pipeline e idempotente).', flush=True)
            if os.path.exists(alvo):
                print(f'     {saida_base}.mp4 anterior mantido intacto — NAO foi sobrescrito.', flush=True)
            return None
        print('     parcial=True: montando mesmo assim (nao entregar como final).', flush=True)

    T = f'{D}/tmp'
    os.makedirs(T, exist_ok=True)
    partes = []
    for c in range(1, n_cenas + 1):
        vp, ap = f'{D}/video/clipe-{c:02d}.mp4', f'{D}/narracao/cena-{c:02d}.wav'
        if not os.path.exists(vp):
            continue
        dv = dur(vp)
        out = f'{T}/p{c:02d}.mp4'
        if os.path.exists(ap):
            da = dur(ap)
            alvo = max(dv, da + 0.4)
            ok = _sh(['ffmpeg', '-loglevel', 'error', '-i', vp, '-i', ap, '-filter_complex',
                      f'[0:v]tpad=stop_mode=clone:stop_duration={max(0,alvo-dv):.2f},'
                      f'trim=0:{alvo:.2f},setpts=PTS-STARTPTS[v];'
                      f'[1:a]apad=pad_dur={max(0,alvo-da):.2f},atrim=0:{alvo:.2f},asetpts=PTS-STARTPTS[a]',
                      '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '20',
                      '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-y', out])
        else:
            ok = _sh(['ffmpeg', '-loglevel', 'error', '-i', vp, '-f', 'lavfi',
                      '-i', 'anullsrc=r=44100:cl=stereo', '-shortest', '-c:v', 'copy',
                      '-c:a', 'aac', '-y', out])
        if ok:
            partes.append(out)
    if not partes:
        return None
    lst = f'{T}/lista.txt'
    open(lst, 'w').write('\n'.join(f"file '{p}'" for p in partes))
    final = f'{D}/{saida_base}.mp4'
    _sh(['ffmpeg', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
         '-c:v', 'libx264', '-crf', '27', '-preset', 'slow', '-pix_fmt', 'yuv420p',
         '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', '-y', final])
    mb = os.path.getsize(final) / 1048576
    print(f'>> {saida_base}: {dur(final):.1f}s · {mb:.1f}MB' + ('  ⚠️ >50MB, Telegram recusa' if mb > 50 else ''))
    return final


def enviar_telegram(path, legenda):
    import uuid
    env = {}
    for line in open('/home/nmaldaner/projetos/openpcbotv2/.env'):
        line = line.strip()
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            env[k] = v.strip().strip('"').strip("'")
    TOKEN, CHAT = env.get('TELEGRAM_BOT_TOKEN'), env.get('ALLOWED_CHAT_ID') or env.get('CHAT_ID')
    b = '----tg' + uuid.uuid4().hex
    dados = open(path, 'rb').read()
    p = []
    for k, v in (('chat_id', CHAT), ('caption', legenda), ('supports_streaming', 'true')):
        p.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    p.append(f'--{b}\r\nContent-Disposition: form-data; name="video"; filename="{os.path.basename(path)}"\r\n'
             f'Content-Type: video/mp4\r\n\r\n'.encode() + dados + b'\r\n')
    p.append(f'--{b}--\r\n'.encode())
    r = urllib.request.Request(f'https://api.telegram.org/bot{TOKEN}/sendVideo', data=b''.join(p))
    r.add_header('Content-Type', f'multipart/form-data; boundary={b}')
    try:
        d = json.loads(urllib.request.urlopen(r, timeout=900).read())
        print(f'  {"✅ enviado" if d.get("ok") else "❌"} {os.path.basename(path)} ({len(dados)//1048576}MB)')
        return d.get('ok')
    except Exception as e:
        print(f'  ❌ envio: {str(e)[:150]}')
        return False
