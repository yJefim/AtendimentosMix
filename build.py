"""Gera data.enc.json (dados criptografados) a partir de dados.csv.
Uso: pip install cryptography ; python build.py [dados.csv]
Aceita (1) a tabela Dados completa exportada do modelo ou (2) a consulta agregada (consulta.dax).
Pede usuários e senhas (as senhas NÃO são gravadas em lugar nenhum).
Para remover alguém: rode de novo sem esse usuário (a chave dos dados muda)."""
import re, io, os, csv, json, sys, base64, hashlib, getpass, secrets, unicodedata, datetime as dt
from collections import defaultdict
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
IT = 600000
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
RAW = {'datainicial':'d','atendente':'t','notadoatendimento':'N','nps':'P','nome':'M','sistemas':'S','motivo':'O'}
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
path = sys.argv[1] if len(sys.argv) > 1 else 'dados.csv'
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
tnames, trows, hraw = {}, [], []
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
elif set('dtapx54321') <= set(filter(None, agg_cols)):
    print('Formato: consulta agregada')
    for r in rd:
        if not any(r): continue
        d = dict(zip(agg_cols, r)); iso = day(d['d'])
        if not iso: ign += 1; continue
        if ATENDENTES and d['t'].strip() not in ATENDENTES: continue
        rows.append([iso, d['t'].strip()] + [num(d[k]) for k in 'apx54321'] + [SO(d.get('S')), SO(d.get('O'))])
elif set('dtNPM') <= set(filter(None, raw_cols)):
    print('Formato: tabela Dados completa (agregando por dia e atendente)')
    acc = defaultdict(lambda: [0] * 8)
    for r in rd:
        if not any(r): continue
        d = dict(zip(raw_cols, r)); iso = day(d.get('d', ''))
        t = d.get('t', '').strip()
        if not iso or not t: ign += 1; continue
        if ATENDENTES and t not in ATENDENTES: continue
        a = acc[(iso, t, SO(d.get('S')), SO(d.get('O')))]
        if d.get('M', '').strip(): a[0] += 1
        nps = d.get('P', '').strip().lower()
        a[1] += nps == 'promotor'; a[2] += nps == 'detrator'
        n = d.get('N', '').strip()
        if n.replace('.0', '') in '12345' and n: a[3 + 5 - int(n.replace('.0', ''))] += 1
    rows = [[i, t] + v + [so, mo] for (i, t, so, mo), v in sorted(acc.items())]
else:
    raise SystemExit(f'Não reconheci as colunas. Preciso de: Data Inicial, Atendente, Nota do Atendimento, NPS, Nome.\nCabeçalho encontrado: {cab}')
if not rows: raise SystemExit('Nenhuma linha válida (confira os nomes em ATENDENTES no topo do build.py).')
nomes = sorted({r[1] for r in rows})
print(f'{len(rows)} linhas | {min(r[0] for r in rows)} a {max(r[0] for r in rows)} | {len(nomes)} atendentes: {", ".join(nomes)}' + (f' | {ign} linhas ignoradas' if ign else ''))
print(f'{len({r[10] for r in rows})} sistemas | {len({r[11] for r in rows})} motivos encontrados')
if {r[10] for r in rows} == {'(Em branco)'}: print('ATENÇÃO: nenhum Sistema/Motivo no arquivo. Use a tabela Dados completa (com as colunas Sistemas e Motivo), não a consulta agregada.')
users = {}
print('\nCadastro de acessos. A senha NÃO aparece enquanto você digita (é normal).')
while True:
    u = input('\nUsuário (Enter em branco = terminar): ').strip().lower()
    if not u: break
    if u in users: print(f'"{u}" já foi cadastrado. Informe outro nome.'); continue
    p = getpass.getpass('Senha (mínimo 10 caracteres): ')
    if len(p) < 10: print('Senha curta demais. Tente de novo.'); continue
    if getpass.getpass('Repita a senha: ') != p: print('As senhas não conferem. Tente de novo.'); continue
    users[u] = p
    print(f'OK: "{u}" cadastrado. Digite outro usuário ou pressione Enter para terminar.')
if not users: raise SystemExit('Nenhum usuário informado.')
# --- tempos (TME/TMA/TMR) opcional: tempos.csv gerado por consulta_tempos.dax ---
tpath = sys.argv[2] if len(sys.argv) > 2 else 'tempos.csv'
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
elif not trows:
    print('Aviso: tempos.csv não encontrado, a aba Tempos ficará sem dados (use consulta_unica.dax).')
# --- horários opcional: horarios.csv gerado por consulta_horarios.dax ---
hpath = sys.argv[3] if len(sys.argv) > 3 else 'horarios.csv'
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
print(f'Visão Geral/Curvas: {len(rows)} linhas   |   Tempos: {len(trows)} linhas   |   Horários: {len(hraw)} linhas')
if not hraw: print('ATENÇÃO: sem dados de HORÁRIOS. A aba Horários ficará vazia. Use o dados.csv gerado pela consulta_unica.dax (precisa ter a coluna Tipo).')
if not trows: print('ATENÇÃO: sem dados de TEMPOS. A aba Tempos ficará vazia. Use o dados.csv gerado pela consulta_unica.dax (precisa ter a coluna Tipo).')
print()
K, iv = secrets.token_bytes(32), secrets.token_bytes(12)
dims = [{}, {}, {}, {}]
ix = lambda k, v: dims[k].setdefault(v, len(dims[k]))
enc = [[r[0], ix(0, r[1])] + r[2:10] + [ix(1, r[10]), ix(2, r[11])] for r in rows]
henc = [[r[0], ix(0, r[1]), ix(3, r[2]), ix(2, r[3]), r[4], r[5], r[6]] for r in hraw]
payload = {'t': list(dims[0]), 's': list(dims[1]), 'm': list(dims[2]), 'r': enc}
if trows: payload['ta'] = list(tnames); payload['tp'] = trows
if henc: payload['hr'] = henc; payload['st'] = list(dims[3])
ct = AESGCM(K).encrypt(iv, json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode('utf-8'), None)
out = {'it': IT, 'u': {}, 'i': b64(iv), 'c': b64(ct)}
for u, p in users.items():
    s, i = secrets.token_bytes(16), secrets.token_bytes(12)
    k = PBKDF2HMAC(hashes.SHA256(), 32, s, IT).derive(p.encode())
    out['u'][hashlib.sha256(u.encode()).hexdigest()[:16]] = {'s': b64(s), 'i': b64(i), 'w': b64(AESGCM(k).encrypt(i, K, None))}
json.dump(out, open('data.enc.json', 'w'))
print('OK: data.enc.json gerado para', len(users), 'usuário(s). NÃO envie o dados.csv ao GitHub.')
