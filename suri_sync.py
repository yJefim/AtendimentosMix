"""Busca os atendimentos direto na API da Suri e gera o mesmo CSV que o sistema exporta (Dados.csv),
depois roda o build.py normalmente. Variáveis de ambiente (GitHub Secrets):
  SURI_URL    endpoint do chatbot (Portal > Configurações), com ou sem /api no final
  SURI_TOKEN  token do chatbot (Portal > Configurações)
Opcionais: SURI_START (padrão 2024-12-01), SURI_API (v2 ou v1; padrão v2), SURI_DIAG=1 (só diagnóstico, não gera dados).
Os logs mostram só contagens e tipos de campos, nunca nomes, telefones ou documentos."""
import os, sys, re, csv, json, time, calendar, urllib.request, urllib.error, subprocess, datetime as dt
from collections import Counter
from zoneinfo import ZoneInfo

URL = (os.environ.get('SURI_URL') or '').strip().rstrip('/')
TOKEN = (os.environ.get('SURI_TOKEN') or '').strip()
if not URL or not TOKEN:
    raise SystemExit('Faltam os segredos SURI_URL e/ou SURI_TOKEN (GitHub > Settings > Secrets and variables > Actions).')
if not URL.startswith('http'): URL = 'https://' + URL
if URL.endswith('/api'): URL = URL[:-4]
API = (os.environ.get('SURI_API') or 'v2').strip().lower()
START = dt.date.fromisoformat((os.environ.get('SURI_START') or '2024-12-01').strip())
DIAG = os.environ.get('SURI_DIAG') == '1'
BH = os.environ.get('SURI_BH') != '0'          # useBusinessHours (horário comercial) na v2: ligado por padrão (bate com o relatório da Suri)
TESTBH = os.environ.get('SURI_TEST_BH') == '1'  # compara tempos com e sem horário comercial (só estatísticas)
TZ = ZoneInfo('America/Sao_Paulo')
EP = '/api/v2/attendances' if API == 'v2' else '/api/attendances'

class Falhou(Exception): pass
def call(method, path, body=None, tries=4):
    for k in range(tries):
        req = urllib.request.Request(URL + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={'Authorization': 'Bearer ' + TOKEN, 'Accept': 'application/json', 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=120) as r: return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403): raise SystemExit(f'A Suri recusou o token (HTTP {e.code}). Confira SURI_TOKEN e SURI_URL.')
            if e.code == 404: raise SystemExit(f'Endereço não encontrado (HTTP 404): confira SURI_URL. Chamada: {path}')
            err = f'HTTP {e.code}'
        except Exception as e:
            err = type(e).__name__
        print(f'  tentativa {k+1} falhou ({err}) em {path}'); time.sleep(3 * (k + 1))
    raise Falhou(f'Não consegui chamar {path} depois de {tries} tentativas.')

def months(a, b):
    y, m = a.year, a.month
    while (y, m) <= (b.year, b.month):
        s = dt.date(y, m, 1); e = dt.date(y, m, calendar.monthrange(y, m)[1])
        yield max(s, a), min(e, b)
        m += 1
        if m > 12: y, m = y + 1, 1

today = dt.datetime.now(TZ).date()
recs = []; per = {}
def busca(s, e):
    """Busca [s, e]; se a API estourar o tempo (504), divide o período ao meio até chegar em 1 dia."""
    body = {'startDate': s.isoformat(), 'endDate': e.isoformat(), 'getCurrent': False}
    if API == 'v2': body['useBusinessHours'] = BH
    t0 = time.time()
    try:
        js = call('POST', EP, body, tries=2 if s < e else 4)
    except Falhou:
        if s >= e: raise SystemExit(f'A API não respondeu nem para um único dia ({s}).')
        m = s + (e - s) // 2
        print(f'  {s} a {e}: divide em duas partes')
        return busca(s, m) + busca(m + dt.timedelta(days=1), e)
    if not js.get('success', True) and js.get('error'): raise SystemExit(f'Erro da API em {s}: {js.get("error")}')
    d = js.get('data') or []
    print(f'  {s} a {e}: {len(d)} registros em {time.time()-t0:.0f}s')
    return d
if TESTBH:
    import statistics as ST
    for mes in ('2025-03', '2026-03'):
        y, m = map(int, mes.split('-')); a = dt.date(y, m, 1); b = dt.date(y, m, calendar.monthrange(y, m)[1])
        for flag in (False, True):
            BH = flag
            d = busca(a, b)
            for c in ('waitingTime', 'attendanceTime', 'avgResponseTime', 'totalTime'):
                v = [float(r[c]) for r in d if r.get(c) not in (None, '')]
                print(f'TESTE {mes} BH={flag} {c}: n={len(v)} media={ST.mean(v) if v else 0:.2f} mediana={ST.median(v) if v else 0:.2f} (min)')
    raise SystemExit(0)
for s, e in months(START, today):
    data = busca(s, e)
    per[f'{s:%Y-%m}'] = len(data); recs += data
    print(f'{s:%Y-%m}: {len(data)} registros')
print(f'TOTAL: {len(recs)} registros da API {API}')

# ---------- diagnóstico (sem dados pessoais) ----------
def tipo(v): return type(v).__name__
keys = Counter(); ukeys = Counter()
for r in recs:
    for k, v in r.items(): keys[k] += 1 if v not in (None, '', {}, []) else 0
    for k, v in (r.get('user') or {}).items(): ukeys[k] += 1 if v not in (None, '', {}, []) else 0
print('Campos preenchidos (de %d):' % len(recs), dict(keys))
print('Campos de user preenchidos:', dict(ukeys))
for k in ('status', 'endType', 'surveyGrade', 'isTransferred'):
    print(k, Counter(str(r.get(k)) for r in recs).most_common(10))
print('canais', Counter(((r.get('user') or {}).get('channelName'), (r.get('user') or {}).get('channelType')) for r in recs).most_common(8))
print('protocolos repetidos:', len(recs) - len({r.get('protocol') for r in recs}))
sem_fim = sum(1 for r in recs if not r.get('endDate'))
print('sem endDate:', sem_fim)
if DIAG: raise SystemExit(0)

# ---------- converte para o CSV do sistema ----------
def loc(s):
    if not s: return ''
    try: d = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    except ValueError: return ''
    if d.tzinfo and API == 'v1': d = d.astimezone(TZ)   # v1 devolve em UTC; v2 já devolve no fuso do chatbot
    return d.strftime('%d/%m/%Y %H:%M:%S')
def mn(v): return '' if v in (None, '') else repr(float(v))
ENC = {'Agent': 'Agente', 'Client': 'Cliente', 'Customer': 'Cliente', 'System': 'Sistema', 'Bot': 'Bot'}
CT = {1: 'WhatsApp', 2: 'Webchat', 0: 'Facebook'}
HEAD = ['Status', 'Data de Solicitação', 'Data Inicial', 'Data Final', 'Atendente', 'Cód Vendedor', 'Departamento', 'Nota do Atendimento', 'Tempo de Espera (minutos)', 'Tempo de Atendimento (minutos)', 'Tempo Médio de Resposta (minutos)', 'Tempo total (minutos)', 'Tipo de encerramento', 'Protocolo', 'Motivo', 'Nome', 'Email', 'Número', 'Nome do Canal', 'Gênero', 'Id do Canal', 'Documento de Identificação', 'Empresa', 'Tipo do Canal', 'Observações', 'Primeiro Contato', 'Tags', 'Data última mensagem', 'Remetente última mensagem', 'Número do pedido', 'SKUs', 'Produtos', 'Valor total', 'Status', 'UF', 'Tipo de entrega', 'Tipo de pagamento']
with open('Dados.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f); w.writerow(HEAD)
    for r in recs:
        u = r.get('user') or {}
        g = str(r.get('surveyGrade') or '').strip(); g = g if g in ('1', '2', '3', '4', '5') else ''
        tot = r.get('totalTime')
        if tot is None and r.get('waitingTime') is not None and r.get('attendanceTime') is not None: tot = r['attendanceTime']
        row = ['Finalizado' if r.get('endDate') else 'Sem encerramento', loc(r.get('requestDate')), loc(r.get('startDate')), loc(r.get('endDate')),
               r.get('attendantName') or '', r.get('attendantRegistrationId') or '', r.get('departmentName') or '', g,
               mn(r.get('waitingTime')), mn(r.get('attendanceTime')), mn(r.get('avgResponseTime')), mn(tot),
               ENC.get(r.get('endType'), r.get('endType') or ''), r.get('protocol') or '', r.get('reason') or '', u.get('name') or '', u.get('email') or '',
               re.sub(r'\D', '', u.get('phone') or ''), u.get('channelName') or '', '', u.get('channelId') or '', u.get('identificationDocument') or '', '',
               CT.get(u.get('channelType'), ''), u.get('note') or '', '', '', '', '', '', '', '', '', '', '', '', '']
        w.writerow(row)
print('Dados.csv gerado a partir da API.')
sys.exit(subprocess.call([sys.executable, 'build.py', 'Dados.csv']))
