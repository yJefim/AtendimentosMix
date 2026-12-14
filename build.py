"""Gera data.enc.json (dados criptografados) a partir de dados.csv.
Uso: pip install cryptography ; python build.py [dados.csv]
Aceita (0) o Dados.csv ORIGINAL do seu sistema (recomendado: tudo é calculado aqui, sem Power BI/DAX),
(1) a tabela Dados exportada do modelo, (2) a consulta agregada (consulta.dax) ou (3) a consulta_unica.dax.
Usuários ficam em usuarios.json (só no seu PC, NÃO suba ao GitHub): cadastre uma vez e rode sempre sem digitar nada.
  python build.py                  gera o site com os usuários já cadastrados (pergunta só no 1º uso)
  python build.py --add            cadastra/troca a senha de usuários e gera
  python build.py --listar         lista os usuários
  python build.py --remover nome   remove um usuário e gera (a chave dos dados é trocada a cada geração)"""
import re, io, os, csv, json, sys, base64, hashlib, getpass, secrets, unicodedata, datetime as dt, gzip
from collections import defaultdict
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
IT = 600000
MINPW = 4
_a = sys.argv[1:]; FL, POS, _i = {}, [], 0
while _i < len(_a):
    if _a[_i] in ('--add', '--listar'): FL[_a[_i]] = True
    elif _a[_i] == '--remover' and _i + 1 < len(_a): FL['--remover'] = _a[_i + 1].strip().lower(); _i += 1
    else: POS.append(_a[_i])
    _i += 1
UF = 'usuarios.json'
def load_users():
    return json.load(open(UF, encoding='utf-8')) if os.path.exists(UF) else {}
DIA_FINAL = os.environ.get('BUILD_DIA_FINAL') == '1'  # usado pela integração com a API da Suri
ATENDENTES = {'Arnaldo', 'Jeferson', 'Wendel', 'Jonathan', 'Jackson', 'Eliabe', 'Mayanne', 'Ruan', 'Fabio'}  # None = todos
b64 = lambda x: base64.b64encode(x).decode()
def key(h):
    h = h.strip().lstrip('\ufeff').strip('"')
    if '[' in h: h = h[h.rfind('[')+1:h.rfind(']')]
    h = unicodedata.normalize('NFKD', h).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]', '', h)
AGG = {'datainicial':'d','data':'d','atendente':'t','atendimentos':'a','promotores':'p','detratores':'x',
       'nota5':'5','nota4':'4','nota3':'3','nota2':'2','nota1':'1','sistemas':'S','motivo':'O'}
SO = lambda v: (v or '').strip() or '(Em branco)'
RAW = {'datainicial':'d','datadesolicitacao':'ds','atendente':'t','notadoatendimento':'N','nps':'P','nome':'M','sistemas':'S','motivo':'O',
       'departamento':'D','status':'st','protocolo':'pr','numero':'nu','documentodeidentificacao':'doc','observacoes':'obs','primeirocontato':'pc','dataultimamensagem':'um','remetenteultimamensagem':'ru','tempototalminutos':'tt','tipodeencerramento':'te','datafinal':'df','nomedocanal':'ch','horasolic':'hs','horaatend':'ha',
       'tempodeesperaminutos':'e','tempodeatendimentominutos':'A','tempomedioderespostaminutos':'r'}
def minseg(v):  # '17.5' ou '17,5' (minutos, com decimais) -> segundos
    v = v.strip()
    if ',' in v: v = v.replace('.', '').replace(',', '.')
    return float(v) * 60
def dtm(s):  # 'dd/mm/aaaa hh:mm:ss' -> 'aaaa-mm-dd hh:mm:ss'
    s = (s or '').strip(); i = day(s)
    if not i: return ''
    m = re.search(r'(\d{1,2}):(\d{2})(?::(\d{2}))?', s)
    return i + (' %02d:%s:%s' % (int(m.group(1)), m.group(2), m.group(3) or '00') if m else '')
def segs(v):
    v = (v or '').strip()
    return round(minseg(v)) if v else None
def hora(s):
    m = re.search(r'(?:^|[ T])(\d{1,2}):\d{2}', (s or '').strip()); return int(m.group(1)) if m else -1
def prop(t):  # Atendente: 1ª palavra, Primeira Maiúscula (igual ao Power Query)
    return (t.strip().split(' ')[0]).title() if t.strip() else ''
MESES = {'janeiro':1,'fevereiro':2,'marco':3,'abril':4,'maio':5,'junho':6,'julho':7,'agosto':8,'setembro':9,'outubro':10,'novembro':11,'dezembro':12}
def day(s):
    m = re.search(r'(\d{1,2}) de (\w+) de (\d{4})', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
    if m and m.group(2) in MESES: return dt.date(int(m.group(3)), MESES[m.group(2)], int(m.group(1))).isoformat()
    s = s.strip()[:19]
    for f in ('%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%d/%m/%Y', '%d/%m/%Y %H:%M:%S', '%m/%d/%Y %H:%M:%S'):
        try: return dt.datetime.strptime(s, f).date().isoformat()
        except ValueError: pass
    return None
def num(v):
    v = (v or '').strip()
    if ',' in v: v = v.replace('.', '').replace(',', '.')
    return int(float(v)) if v else 0
if '--listar' in FL:
    U0 = load_users(); print('Usuários cadastrados:', ', '.join(sorted(v['n'] for v in U0.values())) or '(nenhum)'); raise SystemExit
path = POS[0] if POS else ('Dados.csv' if os.path.exists('Dados.csv') and not os.path.exists('dados.csv') else 'dados.csv')
if not os.path.exists(path):
    raise SystemExit(f'Arquivo "{path}" não encontrado em {os.getcwd()}.')
txt = open(path, encoding='utf-8-sig').read()
head = txt.splitlines()[0] if txt.strip() else ''
dia = max(',;\t', key=lambda c: head.count(c))
if head.count(dia) == 0: raise SystemExit(f'Não achei separador na 1ª linha: {head[:200]!r}')
rd = csv.reader(io.StringIO(txt, newline=''), delimiter=dia)
cab = next(rd)
ks = [key(h) for h in cab]
agg_cols = [AGG.get(k) for k in ks]; raw_cols = [RAW.get(k) for k in ks]
rows, ign = [], 0
tnames, trows, hraw, tdaily, crow, reg = {}, [], [], [], [], []
def hh(v):
    try: return int(float((v or '').strip()))
    except ValueError: return -1
CMB = {'tipo': 'T', 'data': 'd', 'atendente': 't', 'sistema': 'S', 'setor': 'D', 'motivo': 'O', 'horasolic': 'hs', 'horaatend': 'ha', 'atendimentos': 'a', 'promotores': 'p', 'detratores': 'x',
       'nota5': '5', 'nota4': '4', 'nota3': '3', 'nota2': '2', 'nota1': '1', 'finalizados': 'f', 'tmeseg': 'e', 'tmaseg': 'A', 'tmrseg': 'r'}
if 'tipo' in ks:
    print('Formato: arquivo único (Tipo D = atendimentos, Tipo T = tempos)')
    cc = [CMB.get(k) for k in ks]
    acc, hac = defaultdict(lambda: [0] * 8), defaultdict(int)
    sec = lambda v: None if not (v or '').strip() or float(v.strip().replace(',', '.')) < 0 else int(float(v.strip().replace(',', '.')))
    for r in rd:
        if not any(r): continue
        d = dict(zip(cc, r)); iso = day(d.get('d', '')); tp = d.get('T', '').strip().upper(); t = d.get('t', '').strip()
        if tp == 'D':
            if not iso or not t: ign += 1; continue
            if ATENDENTES and t not in ATENDENTES: continue
            nums = [num(d[k]) for k in 'apx54321']
            a = acc[(iso, t, SO(d['S']), SO(d['O']))]
            for i, v in enumerate(nums): a[i] += v
            hac[(iso, t, SO(d['D']), SO(d['O']), hh(d['hs']), hh(d['ha']))] += nums[0]
        elif tp == 'T' and iso and t:
            trows.append([iso[:7], tnames.setdefault(t, len(tnames)), num(d['f']), sec(d['e']), sec(d['A']), sec(d['r'])])
    rows = [[i, t] + v + [s, o] for (i, t, s, o), v in sorted(acc.items())]
    hraw = [[i, t, st, mo, h1, h2, n] for (i, t, st, mo, h1, h2), n in sorted(hac.items())]
    print(f'{len(trows)} linhas de tempos | {len(hraw)} linhas de horários')
    if hraw and not any(r[4] >= 0 or r[5] >= 0 for r in hraw):
        print('ATENÇÃO: as colunas HoraSolic/HoraAtend do dados.csv vieram VAZIAS. Confira se o CSV foi gerado pela consulta_unica.dax inteira (cabeçalho começa com Tipo).'); hraw = []
elif set('dtapx54321') <= set(filter(None, agg_cols)):
    print('Formato: consulta agregada')
    for r in rd:
        if not any(r): continue
        d = dict(zip(agg_cols, r)); iso = day(d['d'])
        if not iso: ign += 1; continue
        if ATENDENTES and d['t'].strip() not in ATENDENTES: continue
        rows.append([iso, d['t'].strip()] + [num(d[k]) for k in 'apx54321'] + [SO(d.get('S')), SO(d.get('O'))])
elif {'d', 't', 'N', 'M'} <= set(filter(None, raw_cols)):
    print('Formato: Dados.csv bruto / tabela Dados (tudo calculado aqui)')
    acc, hac = defaultdict(lambda: [0] * 8), defaultdict(int)
    cac = defaultdict(lambda: [0, 0, 0, 0])  # por (dia, atendente, cliente): atend., avaliados, positivas, negativas
    tdd = defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0])  # f, soma e, n e, soma A, n A, soma r, n r
    webchat = semdata = 0
    for r in rd:
        if not any(r): continue
        d = {}
        for _c, _v in zip(raw_cols, r):
            if _c and _c not in d: d[_c] = _v   # colunas repetidas (ex.: Status 2x): vale a 1ª
        iso = day(d.get('df') or '') if DIA_FINAL else None   # API Suri: etapa encerrada conta no dia do encerramento (igual ao painel da Suri)
        iso = iso or day(d.get('d', ''))
        t = prop(d.get('t', ''))
        if not iso or not t: ign += 1; continue
        if (d.get('ds') or '').strip() and not day(d['ds']): semdata += 1; continue
        if (d.get('ch') or '').strip().lower() == 'webchat': webchat += 1; continue
        if ATENDENTES and t not in ATENDENTES: continue
        mot = (d.get('O') or '').strip()
        sis = (d.get('S') or '').strip() if d.get('S') is not None and 'S' in raw_cols else (mot.split(' - ')[0].strip() if ' - ' in mot else '')
        sis = sis.replace('Varejo Fácil', 'VarejoFácil')
        a = acc[(iso, t, SO(sis), SO(mot))]
        cnt = 1 if (d.get('M') or '').strip() or DIA_FINAL else 0   # API Suri: conta mesmo sem nome do contato (igual ao painel da Suri)
        a[0] += cnt
        n = (d.get('N') or '').strip().replace('.0', '')
        if n in ('4', '5'): a[1] += 1
        elif n in ('1', '2', '3'): a[2] += 1
        if n in ('1', '2', '3', '4', '5'): a[3 + 5 - int(n)] += 1
        nome = ' '.join((d.get('M') or '').split())
        em = (d.get('em') or '').strip()
        reg.append([(d.get('pr') or '').strip(), dtm(d.get('ds')), dtm(d.get('d')), dtm(d.get('df')), t, (d.get('D') or '').strip(), n if n in ('1', '2', '3', '4', '5') else '',
                    segs(d.get('e')), segs(d.get('A')), segs(d.get('r')), segs(d.get('tt')), (d.get('st') or '').strip(), mot, nome, re.sub(r'\D', '', d.get('nu') or ''),
                    ' '.join((d.get('doc') or '').split()), ' '.join((d.get('obs') or '').split())[:160], dtm(d.get('pc')), dtm(d.get('um')), (d.get('ru') or '').strip(), (d.get('te') or '').strip()])
        if nome:
            c = cac[(iso, t, nome)]; c[0] += 1
            if n in ('1', '2', '3', '4', '5'): c[1] += 1
            if n in ('4', '5'): c[2] += 1
            elif n in ('1', '2', '3'): c[3] += 1
        hs = hh(d['hs']) if d.get('hs') not in (None, '') else hora(d.get('ds'))
        ha = hh(d['ha']) if d.get('ha') not in (None, '') else hora(d.get('d'))
        hac[(iso, t, SO(d.get('D')), SO(mot), hs, ha)] += cnt
        if (d.get('st') or '').strip().lower() == 'finalizado':
            x = tdd[(iso, t)]; x[0] += 1
            for k, (iv, ic) in {'e': (1, 2), 'A': (3, 4), 'r': (5, 6)}.items():
                v = (d.get(k) or '').strip()
                if v: x[iv] += minseg(v); x[ic] += 1
    rows = [[i, t] + v + [so, mo] for (i, t, so, mo), v in sorted(acc.items())]
    hraw = [[i, t, st, mo, h1, h2, n] for (i, t, st, mo, h1, h2), n in sorted(hac.items())]
    crow = [[i, t, nm] + v for (i, t, nm), v in sorted(cac.items())]
    print(f'{len(crow)} linhas dia x atendente x cliente | {len({r[2] for r in crow})} clientes')
    tmm = defaultdict(lambda: [0] * 7)  # reserva: mensal por atendente calculado dos próprios atendimentos (usado se não houver tempos.csv)
    for (_i, _t), _x in tdd.items():
        _m = tmm[(_i[:7], _t)]
        for _k in range(7): _m[_k] += _x[_k]
    tfb = [[i[0], i[1], x[0], round(x[1] / x[2]) if x[2] else None, round(x[3] / x[4]) if x[4] else None, round(x[5] / x[6]) if x[6] else None] for i, x in sorted(tmm.items())]
    tdaily = [[i, t, x[0], round(x[1] / x[2]) if x[2] else None, round(x[3] / x[4]) if x[4] else None, round(x[5] / x[6]) if x[6] else None] for (i, t), x in sorted(tdd.items())]
    print(f'{len(tdaily)} dias x atendente com tempos | {len(hraw)} linhas de horários' + (f' | {webchat} linhas Webchat ignoradas' if webchat else '') + (f' | {semdata} sem data de solicitação ignoradas' if semdata else ''))
    if not any(r[4] is not None for r in tdaily): print('ATENÇÃO: o arquivo não tem as colunas de tempo (Tempo de Espera/Atendimento/Resposta) ou a coluna Status. A aba Tempos não terá variação diária.'); tdaily = []
    if hraw and not any(r[4] >= 0 or r[5] >= 0 for r in hraw): print('ATENÇÃO: não achei Hora de solicitação/atendimento (confira Data de Solicitação e Data Inicial com horário).'); hraw = []
else:
    raise SystemExit(f'Não reconheci as colunas. Preciso de: Data Inicial, Atendente, Nota do Atendimento, NPS, Nome.\nCabeçalho encontrado: {cab}')
if not rows: raise SystemExit('Nenhuma linha válida (confira os nomes em ATENDENTES no topo do build.py).')
nomes = sorted({r[1] for r in rows})
print(f'{len(rows)} linhas | {min(r[0] for r in rows)} a {max(r[0] for r in rows)} | {len(nomes)} atendentes: {", ".join(nomes)}' + (f' | {ign} linhas ignoradas' if ign else ''))
print(f'{len({r[10] for r in rows})} sistemas | {len({r[11] for r in rows})} motivos encontrados')
if {r[10] for r in rows} == {'(Em branco)'}: print('ATENÇÃO: nenhum Sistema/Motivo no arquivo. Use a tabela Dados completa (com as colunas Sistemas e Motivo), não a consulta agregada.')
U = load_users()
if '--remover' in FL:
    nm = FL['--remover']; uid = hashlib.sha256(nm.encode()).hexdigest()[:16]
    if uid in U: del U[uid]; print(f'Usuário "{nm}" removido.')
    else: print(f'Usuário "{nm}" não existe.')
def add_user(u, p):
    s = secrets.token_bytes(16); k = PBKDF2HMAC(hashes.SHA256(), 32, s, IT).derive(p.encode())
    U[hashlib.sha256(u.encode()).hexdigest()[:16]] = {'n': u, 's': b64(s), 'd': b64(k)}
if '--add' in FL or not U:
    print('\nCadastro de acessos (a senha NÃO aparece enquanto você digita). Mínimo de %d caracteres.' % MINPW)
    while True:
        u = input('\nUsuário (Enter em branco = terminar): ').strip().lower()
        if not u: break
        p = getpass.getpass(f'Senha (mínimo {MINPW} caracteres): ')
        if len(p) < MINPW: print('Senha curta demais. Tente de novo.'); continue
        if getpass.getpass('Repita a senha: ') != p: print('As senhas não conferem. Tente de novo.'); continue
        add_user(u, p); print(f'OK: "{u}" ' + 'salvo' + '. Digite outro usuário ou pressione Enter para terminar.')
json.dump(U, open(UF, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
if not U: raise SystemExit('Nenhum usuário cadastrado.')
users = U
# --- tempos (TME/TMA/TMR) opcional: tempos.csv gerado por consulta_tempos.dax ---
tpath = POS[1] if len(POS) > 1 else 'tempos.csv'
if not trows and os.path.exists(tpath):
    tx = open(tpath, encoding='utf-8-sig').read()
    td = max(',;\t', key=lambda c: tx.splitlines()[0].count(c))
    r2 = csv.reader(io.StringIO(tx, newline=''), delimiter=td)
    M2 = {'mes': 'm', 'atendente': 't', 'agente': 't', 'finalizados': 'f', 'tmeseg': 'e', 'tmaseg': 'a', 'tmrseg': 'r'}
    h2 = [M2.get(key(h)) for h in next(r2)]
    if not set('mtfear') <= set(filter(None, h2)): raise SystemExit(f'tempos.csv: colunas não reconhecidas. Preciso de Mes, Atendente, Finalizados, TME_seg, TMA_seg, TMR_seg. Encontrei: {h2}')
    sec = lambda v: None if not (v or '').strip() else int(float(v.strip().replace(',', '.')))
    for r in r2:
        if not any(r): continue
        d = dict(zip(h2, r)); iso = day(d['m'])
        if not iso: continue
        trows.append([iso[:7], tnames.setdefault(d['t'].strip(), len(tnames)), num(d['f']), sec(d['e']), sec(d['a']), sec(d['r'])])
    print(f'{len(trows)} linhas de tempos | {len(tnames)} atendentes | {min(r[0] for r in trows)} a {max(r[0] for r in trows)}')
elif not trows and not tdaily:
    print('Aviso: tempos.csv não encontrado, a aba Tempos ficará sem dados (use consulta_unica.dax).')
# --- horários opcional: horarios.csv gerado por consulta_horarios.dax ---
hpath = POS[2] if len(POS) > 2 else 'horarios.csv'
if not hraw and os.path.exists(hpath):
    hx = open(hpath, encoding='utf-8-sig').read()
    hd = max(',;\t', key=lambda c: hx.splitlines()[0].count(c))
    r3 = csv.reader(io.StringIO(hx, newline=''), delimiter=hd)
    M3 = {'datainicial': 'd', 'data': 'd', 'atendente': 't', 'departamento': 's', 'setor': 's', 'motivo': 'o', 'horasolic': 'hs', 'horasolicitacao': 'hs', 'horaatend': 'ha', 'horaatendido': 'ha', 'atendimentos': 'n'}
    h3 = [M3.get(key(h)) for h in next(r3)]
    if not {'d', 't', 's', 'o', 'hs', 'ha', 'n'} <= set(filter(None, h3)): raise SystemExit(f'horarios.csv: colunas não reconhecidas ({h3}). Use consulta_horarios.dax.')
    def hh(v):
        try: return int(float((v or '').strip()))
        except ValueError: return -1
    for r in r3:
        if not any(r): continue
        d = dict(zip(h3, r)); iso = day(d['d'])
        if not iso or (ATENDENTES and d['t'].strip() not in ATENDENTES): continue
        hraw.append([iso, d['t'].strip(), SO(d['s']), SO(d['o']), hh(d['hs']), hh(d['ha']), num(d['n'])])
    print(f'{len(hraw)} linhas de horários | {len({r[2] for r in hraw})} setores | {min(r[0] for r in hraw)} a {max(r[0] for r in hraw)}')
elif not hraw:
    print('Aviso: horarios.csv não encontrado, a aba Horários ficará sem dados (use consulta_unica.dax).')
print('\n=== RESUMO DO QUE ENTROU NO SITE ===')
print(f'Visão Geral/Curvas: {len(rows)} linhas   |   Tempos: {len(trows)} mensais + {len(tdaily)} diários   |   Horários: {len(hraw)} linhas')
if not hraw: print('ATENÇÃO: sem dados de HORÁRIOS. A aba Horários ficará vazia. Use o dados.csv gerado pela consulta_unica.dax (precisa ter a coluna Tipo).')
if not trows and not tdaily: print('ATENÇÃO: sem dados de TEMPOS. A aba Tempos ficará vazia. Use o dados.csv gerado pela consulta_unica.dax (precisa ter a coluna Tipo).')
print()
K, iv = secrets.token_bytes(32), secrets.token_bytes(12)
dims = [{}, {}, {}, {}]
ix = lambda k, v: dims[k].setdefault(v, len(dims[k]))
enc = [[r[0], ix(0, r[1])] + r[2:10] + [ix(1, r[10]), ix(2, r[11])] for r in rows]
henc = [[r[0], ix(0, r[1]), ix(3, r[2]), ix(2, r[3]), r[4], r[5], r[6]] for r in hraw]
if tdaily:
    full = {n.split(' ')[0].title(): n for n in tnames}
    tdenc = [[r[0], tnames.setdefault(full.get(r[1], r[1]), len(tnames))] + r[2:] for r in tdaily]
if tdaily and not trows and 'tfb' in globals():
    trows = [[r[0], tnames.setdefault(full.get(r[1], r[1]), len(tnames))] + r[2:] for r in tfb]
    print(f'tempos.csv ausente: {len(trows)} linhas mensais calculadas dos atendimentos (TME/TMA/TMR podem diferir alguns segundos da tabela oficial).')
cn = {}
cenc = [[r[0], cn.setdefault(r[2], len(cn)), ix(0, r[1])] + r[3:] for r in crow]
payload = {'t': list(dims[0]), 's': list(dims[1]), 'm': list(dims[2]), 'r': enc}
if trows: payload['tp'] = trows
if trows or tdaily: payload['ta'] = list(tnames)
if tdaily: payload['td'] = tdenc
if reg:
    civ = secrets.token_bytes(12)
    cb = gzip.compress(json.dumps(reg, separators=(',', ':'), ensure_ascii=False).encode('utf-8'), 9)
    json.dump({'i': b64(civ), 'c': b64(AESGCM(K).encrypt(civ, cb, None)), 'z': 1}, open('consulta.enc.json', 'w'), separators=(',', ':'))
    print(f'consulta.enc.json: {len(reg)} atendimentos ({os.path.getsize("consulta.enc.json") // 1024} KB)')
elif os.path.exists('consulta.enc.json'): print('ATENÇÃO: este CSV não permite a aba Consulta; o consulta.enc.json antigo NÃO combina com o novo data.enc.json (apague-o).')
if cenc: payload['cl'] = cenc; payload['cn'] = list(cn)
if henc: payload['hr'] = henc; payload['st'] = list(dims[3])
ct = AESGCM(K).encrypt(iv, json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode('utf-8'), None)
out = {'it': IT, 'u': {}, 'i': b64(iv), 'c': b64(ct)}
for uid, v in users.items():
    i = secrets.token_bytes(12)
    out['u'][uid] = {'s': v['s'], 'i': b64(i), 'w': b64(AESGCM(base64.b64decode(v['d'])).encrypt(i, K, None))}
json.dump(out, open('data.enc.json', 'w'))
print('OK: data.enc.json gerado para', len(users), 'usuário(s):', ', '.join(sorted(v['n'] for v in users.values())), '\nSuba index.html e data.enc.json ao GitHub. NÃO envie CSV nem usuarios.json.')
