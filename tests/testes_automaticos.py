#!/usr/bin/env python3
"""
Testes automáticos do atendimento bugWare (WF01 a WF03, mais o painel do WF06).

O script simula clientes mandando mensagens para o webhook do WF01, espera o n8n
processar, e confere (1) a resposta que o bot gerou, lida na execução pela API do
n8n, (2) a etapa da conversa e os leads gravados no Postgres.

As mensagens usam números FALSOS (prefixo 55001119..., DDD 00 não existe), então nada
chega a pessoas reais: o envio final à Evolution falha de propósito, e isso é esperado.
Os dados de teste são apagados no início e no fim.

Pré-requisitos
  1. WF01, WF02, WF03 (e WF04 para os testes de IA) importados e PUBLICADOS.
  2. Chave da API do n8n: Settings > n8n API > Create an API key.
  3. Docker rodando (o script consulta o Postgres por 'docker exec').

Uso
  export N8N_API_KEY='cole-a-chave-aqui'
  python3 tests/testes_automaticos.py               # roda tudo
  python3 tests/testes_automaticos.py s4 s9         # roda só alguns cenários
  python3 tests/testes_automaticos.py --limpar      # só apaga os dados de teste

Variáveis opcionais: N8N_URL (padrão http://localhost:5678), PG_CONTAINER
(bugware_postgres), PG_USER (postgres), PG_DB (bugware_db), TIMEOUT (90, em segundos).

Cenário S13 DESATIVA o WF03 por alguns segundos e o reativa no final (mesmo se falhar).
Não rode com clientes reais conversando. O S12 envia também um e-mail de falha ao
Comercial (teste do HTTP 400).

Atenção: cada lead de teste dispara o e-mail do WF03 ao Comercial (nome "Auto Teste")
e chamadas ao Gemini. São poucos, mas avise o Comercial.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

N8N = os.getenv('N8N_URL', 'http://localhost:5678').rstrip('/')
KEY = os.getenv('N8N_API_KEY', '')
PG_CONTAINER = os.getenv('PG_CONTAINER', 'bugware_postgres')
PG_USER = os.getenv('PG_USER', 'postgres')
PG_DB = os.getenv('PG_DB', 'bugware_db')
TIMEOUT = int(os.getenv('TIMEOUT', '90'))
PREFIX = '55001119'            # DDD 00 não existe: nenhum destinatário real
PUSH_NAME = 'Auto Teste'
QUEM_ID = '1JE2zEgOu5NlnqXZIVh1eHDe8LxI8Qa3j'
PDF_IDS = {'sites': '1RY5AfFS8I00bOngFkhnBpBm51F4vCG3s', 'app': '1px5B0PVRACmAWNlgThilMQCqFAJdkWij',
           'planilhas': '1EyTUSsg1TSYOwI1wKdB79Q4AIreJOzgb'}

# ----------------------------------------------------------------------------- utilidades
resultados = []   # (cenario, nome, status, detalhe)  status: OK | FALHA | AVISO
cenario_atual = ''


def http(method, url, body=None, headers=None, timeout=30):
    data = json.dumps(body).encode() if body is not None else None
    h = {'Content-Type': 'application/json'}
    h.update(headers or {})
    rq = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(rq, timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')
    except Exception as e:  # rede
        return 0, str(e)


def api(path):
    st, txt = http('GET', N8N + '/api/v1' + path, headers={'X-N8N-API-KEY': KEY})
    if st != 200:
        raise SystemExit('ERRO na API do n8n (%s) em %s: %s\nConfira N8N_API_KEY e N8N_URL.' % (st, path, txt[:200]))
    return json.loads(txt)


def api_post(path):
    st, txt = http('POST', N8N + '/api/v1' + path, headers={'X-N8N-API-KEY': KEY})
    if st not in (200, 201):
        raise SystemExit('ERRO ao chamar POST %s (%s): %s' % (path, st, txt[:200]))
    return txt


def psql(sql, ignorar_erro=False):
    p = subprocess.run(['docker', 'exec', PG_CONTAINER, 'psql', '-U', PG_USER, '-d', PG_DB, '-tA', '-F', '|', '-c', sql],
                       capture_output=True, text=True)
    if p.returncode != 0 and not ignorar_erro:
        raise SystemExit('ERRO no Postgres (container %s): %s' % (PG_CONTAINER, p.stderr.strip()[:300]))
    return p.stdout.strip()


def flatted_parse(text):
    """A API do n8n pode devolver a execução no formato 'flatted'."""
    arr = json.loads(text)
    memo = {}

    def res(i):
        if i in memo:
            return memo[i]
        v = arr[i]
        if isinstance(v, dict):
            out = memo[i] = {}
            for k, x in v.items():
                out[k] = res(int(x)) if isinstance(x, str) else x
            return out
        if isinstance(v, list):
            out = memo[i] = []
            for x in v:
                out.append(res(int(x)) if isinstance(x, str) else x)
            return out
        return v
    return res(0)


def run_data(ex):
    d = ex.get('data')
    if isinstance(d, str):
        d = flatted_parse(d)
    return ((d or {}).get('resultData') or {}).get('runData') or {}


def saida(rd, no, i=0):
    """JSON do primeiro item de saída de um nó (ou None se o nó não rodou)."""
    try:
        return rd[no][i]['data']['main'][0][0]['json']
    except (KeyError, IndexError, TypeError):
        return None


def check(nome, ok, detalhe=''):
    resultados.append((cenario_atual, nome, 'OK' if ok else 'FALHA', '' if ok else detalhe))
    print('   %s %s%s' % ('✔' if ok else '✘', nome, '' if ok else '  → ' + detalhe))
    return ok


def aviso(nome, detalhe):
    resultados.append((cenario_atual, nome, 'AVISO', detalhe))
    print('   ! %s  → %s' % (nome, detalhe))


# ----------------------------------------------------------------------------- ambiente
wf = {}
ultimo = {}
contador = [0]


def preparar():
    if not KEY:
        raise SystemExit('Defina N8N_API_KEY (Settings > n8n API no n8n). Veja o topo deste arquivo.')
    lista = api('/workflows?limit=250')['data']
    for w in lista:
        for pref in ('WF01', 'WF02', 'WF03', 'WF04', 'WF06'):
            if w['name'].upper().startswith(pref):
                wf[pref] = w
    for pref in ('WF01', 'WF02', 'WF03'):
        if pref not in wf:
            raise SystemExit('Workflow %s não encontrado no n8n (o nome deve começar com %s).' % (pref, pref))
        if not wf[pref].get('active'):
            raise SystemExit('Workflow %s está inativo. Publique-o antes de testar.' % pref)
    for pref in ('WF01', 'WF03'):
        ultimo[pref] = maior_execucao(pref)
    print('Workflows: ' + ', '.join('%s=%s' % (k, v['id']) for k, v in wf.items()))


def maior_execucao(pref):
    d = api('/executions?workflowId=%s&limit=1' % wf[pref]['id'])['data']
    return int(d[0]['id']) if d else 0


def limpar():
    psql("DELETE FROM public.leads WHERE telefone LIKE '%s%%'" % PREFIX)
    psql("DELETE FROM public.conversas_sessao WHERE telefone LIKE '%s%%'" % PREFIX)
    psql("DELETE FROM public.n8n_chat_histories WHERE session_id LIKE '%s%%'" % PREFIX, ignorar_erro=True)


def telefone(n):
    return '%s%05d' % (PREFIX, n)


# ----------------------------------------------------------------------------- envio e leitura
class Resposta:
    def __init__(self, ex=None):
        self.ex = ex
        rd = run_data(ex) if ex else {}
        out = saida(rd, 'Execute Workflow - Chamar Triagem')
        self.rodou = out is not None            # False = bot ficou em silêncio
        out = out or {}
        self.texto = out.get('responseText') or ''
        self.media = out.get('mediaUrl') or ''
        self.arquivo = out.get('mediaFileName') or ''
        self.status = (ex or {}).get('status', '')


def esperar_execucao(pref, msg_id, jid):
    limite = time.time() + TIMEOUT
    vistos = set()
    while time.time() < limite:
        lista = api('/executions?workflowId=%s&limit=15' % wf[pref]['id'])['data']
        for e in sorted(lista, key=lambda x: int(x['id'])):
            eid = int(e['id'])
            if eid <= ultimo[pref] or (eid, e.get('status')) in vistos:
                continue
            ex = api('/executions/%d?includeData=true' % eid)
            rd = run_data(ex)
            w = saida(rd, 'Webhook - Receber Mensagem Evolution') or {}
            key = (((w.get('body') or {}).get('data') or {}).get('key')) or {}
            if key.get('id') == msg_id and key.get('remoteJid') == jid:
                if ex.get('status') in ('running', 'new', 'waiting'):
                    vistos.add((eid, e.get('status')))
                    continue
                ultimo[pref] = max(ultimo[pref], eid)
                return ex
            vistos.add((eid, e.get('status')))
        time.sleep(1.5)
    return None


def dizer(tel, texto, do_vendedor=False):
    """Simula uma mensagem do cliente (ou do vendedor, se do_vendedor) e devolve a resposta do bot."""
    contador[0] += 1
    msg_id = 'AUTOTEST-%d-%d' % (int(time.time()), contador[0])
    jid = tel + '@s.whatsapp.net'
    payload = {'event': 'messages.upsert', 'instance': 'bugware_atendimento', 'data': {
        'key': {'remoteJid': jid, 'fromMe': bool(do_vendedor), 'id': msg_id},
        'pushName': PUSH_NAME, 'messageType': 'conversation',
        'message': {'conversation': texto}, 'messageTimestamp': int(time.time())}}
    st, txt = http('POST', N8N + '/webhook/evolution-messages', payload)
    if st != 200:
        raise SystemExit('Webhook do WF01 respondeu %s: %s\nO WF01 está publicado? A URL é /webhook/evolution-messages.' % (st, txt[:200]))
    ex = esperar_execucao('WF01', msg_id, jid)
    if ex is None:
        if do_vendedor:       # comando do vendedor: a execução existe, mas pode não ter casado; segue
            return Resposta(None)
        raise SystemExit('Nenhuma execução do WF01 apareceu em %ds para "%s". As execuções estão sendo salvas? O WF01 está publicado?' % (TIMEOUT, texto))
    time.sleep(1.0)  # dá tempo de o Postgres gravar o estado
    r = Resposta(ex)
    resumo = r.texto.replace('\n', ' ⏎ ')[:90] if r.rodou else '(bot em silêncio)'
    print('   %s %-34s → %s%s' % ('🛈' if not do_vendedor else '👤', ('vendedor: ' if do_vendedor else '') + repr(texto)[:34], resumo, '  [+PDF]' if r.media else ''))
    return r


def etapa(tel):
    return psql("SELECT etapa_atual FROM public.conversas_sessao WHERE telefone='%s'" % tel)


def dados(tel):
    j = psql("SELECT dados_temporarios FROM public.conversas_sessao WHERE telefone='%s'" % tel)
    return json.loads(j) if j else {}


def leads(tel):
    linhas = psql("SELECT nome, empresa, interesse FROM public.leads WHERE telefone='%s' ORDER BY id" % tel)
    return [tuple(l.split('|')) for l in linhas.splitlines() if l]


def sem_ia_fixa(r, marcas):
    """True se o texto NÃO parece o texto fixo de fallback (ou seja, a IA respondeu)."""
    return r.rodou and not any(m in r.texto for m in marcas)


FALLBACK_SAUDACAO = ['Bem-vindo(a) à Bugware']
FALLBACK_LIVRE = ['Não entendi sua resposta', 'Desculpe, não consegui responder agora']


def execucao_wf03(tel):
    """Espera a execução do WF03 para este telefone e devolve (resumo_ia, rodou_email, email_com_erro)."""
    limite = time.time() + TIMEOUT
    while time.time() < limite:
        lista = api('/executions?workflowId=%s&limit=15' % wf['WF03']['id'])['data']
        for e in sorted(lista, key=lambda x: int(x['id'])):
            eid = int(e['id'])
            if eid <= ultimo['WF03']:
                continue
            ex = api('/executions/%d?includeData=true' % eid)
            rd = run_data(ex)
            w = saida(rd, 'Receber Lead') or {}
            if str(((w.get('body') or {}).get('telefone'))) == tel:
                if ex.get('status') in ('running', 'new', 'waiting'):
                    break
                ultimo['WF03'] = max(ultimo['WF03'], eid)
                ia = saida(rd, 'Resumo Executivo com IA') or {}
                mail = rd.get('Notificar Lead Qualificado')
                erro = bool(mail and mail[0].get('error'))
                return (ia.get('text') or '').strip(), bool(mail), erro
        time.sleep(1.5)
    return None, False, False


def conferir_wf03(tel, esperado_no_resumo=None):
    resumo, rodou_email, erro = execucao_wf03(tel)
    if resumo is None and not rodou_email:
        check('WF03 executou para este lead', False, 'nenhuma execução do WF03 em %ds' % TIMEOUT)
        return ''
    check('WF03: resumo de IA gerado (3 linhas)', bool(resumo), 'o nó "Resumo Executivo com IA" não devolveu texto (credencial do Gemini no WF03?)')
    if resumo:
        n = len([l for l in resumo.splitlines() if l.strip()])
        if n != 3:
            aviso('Resumo com %d linhas (esperado 3)' % n, resumo[:160])
        print('      resumo: ' + resumo.replace('\n', ' ⏎ ')[:200])
        if esperado_no_resumo and not re.search(esperado_no_resumo, resumo, re.I):
            aviso('Resumo não cita a conversa com a IA', 'esperava algo como /%s/' % esperado_no_resumo)
    check('WF03: e-mail ao Comercial disparado', rodou_email, 'o nó "Notificar Lead Qualificado" não rodou')
    if rodou_email and erro:
        aviso('E-mail com erro de envio', 'confira o SMTP e os campos TROCAR_AQUI no WF03')
    return resumo


def cadastro_basico(tel, nome='Auto Teste', empresa='Acme Teste'):
    dizer(tel, 'menu')
    dizer(tel, '2')
    dizer(tel, nome)
    return dizer(tel, empresa)


# ----------------------------------------------------------------------------- cenários
def s1():
    """Boas-vindas (IA), Quem somos e menu sem repetir a opção 1."""
    t = telefone(1)
    r = dizer(t, 'oi')
    check('Saudação responde e cria a sessão (INICIO)', r.rodou and etapa(t) == 'INICIO', 'etapa=%r' % etapa(t))
    check('Saudação traz o menu com 5 opções', '5️⃣' in r.texto and 'Quem somos' in r.texto, r.texto[:120])
    check('Saudação gerada pela IA (não é o texto fixo)', sem_ia_fixa(r, FALLBACK_SAUDACAO), 'caiu no texto fixo: WF04/credencial do Gemini?')
    r = dizer(t, '1')
    check('Opção 1 envia o PDF de Quem somos', QUEM_ID in r.media, 'mediaUrl=%r' % r.media)
    check('Opção 1 NÃO se repete na lista "outras opções"', '1️⃣' not in r.texto and '2️⃣ Conhecer' in r.texto and '5️⃣' in r.texto, r.texto[-160:])
    check('Continua no menu (INICIO)', etapa(t) == 'INICIO', etapa(t))


def s2():
    """SAIR encerra, bot fica em silêncio, 'oi' reativa."""
    t = telefone(2)
    dizer(t, 'menu')
    r = dizer(t, '5')
    check('Opção 5 encerra (ENCERRADO) e se despede', etapa(t) == 'ENCERRADO' and 'Encerrei' in r.texto, 'etapa=%r' % etapa(t))
    r = dizer(t, 'quero um site')
    check('Depois de SAIR o bot fica em silêncio', not r.rodou and etapa(t) == 'ENCERRADO', 'respondeu: %r' % r.texto[:80])
    r = dizer(t, 'oi')
    check('"oi" reativa o bot', r.rodou and etapa(t) == 'INICIO' and '5️⃣' in r.texto, 'etapa=%r' % etapa(t))
    dizer(t, '2'); dizer(t, 'Auto Teste')
    r = dizer(t, 'sair')
    check('"sair" funciona no meio do cadastro e limpa os dados', etapa(t) == 'ENCERRADO' and dados(t) == {}, 'etapa=%r dados=%r' % (etapa(t), dados(t)))


def s3():
    """Texto livre no menu, pedido de especialista, pausa do bot."""
    t = telefone(3)
    dizer(t, 'menu')
    r = dizer(t, 'quem somos')
    check('Texto livre "quem somos" abre a opção 1', QUEM_ID in r.media, r.texto[:100])
    r = dizer(t, 'quero falar com um atendente')
    check('Texto livre "atendente" abre a opção 4 (TRANSBORDO_HUMANO)', etapa(t) == 'TRANSBORDO_HUMANO', 'etapa=%r' % etapa(t))
    l = leads(t)
    check('Pedido de especialista gera lead "Falar com especialista"', len(l) == 1 and l[0][2] == 'Falar com especialista' and l[0][1] == 'Não informado', 'leads=%r' % l)
    r = dizer(t, 'oi')
    check('Bot fica em silêncio durante o atendimento humano', not r.rodou, 'respondeu: %r' % r.texto[:80])
    r = dizer(t, 'menu')
    check('"menu" tira o bot da pausa', r.rodou and etapa(t) == 'INICIO', 'etapa=%r' % etapa(t))
    conferir_wf03(t)


def s4():
    """Cadastro completo com Pessoa física, correções e confirmação."""
    t = telefone(4)
    dizer(t, 'menu')
    r = dizer(t, '2')
    check('Opção 2 pergunta o nome', etapa(t) == 'AGUARDANDO_NOME', etapa(t))
    r = dizer(t, 'Auto Teste')
    check('Pergunta da empresa traz as dicas', 'Pessoa física' in r.texto and 'Prefiro não declarar' in r.texto, r.texto[-200:])
    r = dizer(t, 'Não tenho')
    check('"Não tenho" é aceito como Pessoa física', dados(t).get('empresa') == 'Pessoa física' and etapa(t) == 'AGUARDANDO_INTERESSE', 'dados=%r' % dados(t))
    r = dizer(t, '3')
    check('Mostra a confirmação antes de gravar', etapa(t) == 'CONFIRMANDO_DADOS' and 'Confira seus dados' in r.texto and 'Pessoa física' in r.texto, r.texto[:100])
    check('Lead ainda NÃO foi gravado', leads(t) == [], 'leads=%r' % leads(t))
    r = dizer(t, '2'); check('Corrigir nome', etapa(t) == 'CORRIGINDO_NOME', etapa(t))
    r = dizer(t, 'Maria Teste')
    check('Nome corrigido aparece na confirmação', etapa(t) == 'CONFIRMANDO_DADOS' and 'Maria Teste' in r.texto, r.texto[:100])
    dizer(t, '3')
    r = dizer(t, 'Prefiro não declarar')
    check('Empresa corrigida para "Não declarada"', 'Não declarada' in r.texto and etapa(t) == 'CONFIRMANDO_DADOS', r.texto[:120])
    dizer(t, '4')
    r = dizer(t, '5')
    check('Interesse corrigido (Automatização de Planilhas)', 'Automatização de Planilhas' in r.texto, r.texto[:140])
    r = dizer(t, 'talvez')
    check('Resposta inválida na confirmação repete a tela', etapa(t) == 'CONFIRMANDO_DADOS' and r.texto.startswith('Não entendi'), r.texto[:80])
    r = dizer(t, '1')
    check('Confirmar finaliza (FINALIZADO)', etapa(t) == 'FINALIZADO' and 'Recebemos seus dados' in r.texto, 'etapa=%r' % etapa(t))
    check('Envia o PDF do serviço escolhido', PDF_IDS['planilhas'] in r.media, 'mediaUrl=%r' % r.media)
    l = leads(t)
    check('Lead gravado UMA vez com os dados corrigidos', l == [('Maria Teste', 'Não declarada', 'Automatização de Planilhas')], 'leads=%r' % l)
    conferir_wf03(t)


def s5():
    """Texto livre "aplicativos móveis" pré-seleciona o serviço; voltar e opção inválida na correção."""
    t = telefone(5)
    dizer(t, 'menu')
    r = dizer(t, 'aplicativos móveis')
    check('"aplicativos móveis" inicia o cadastro', etapa(t) == 'AGUARDANDO_NOME', 'etapa=%r' % etapa(t))
    dizer(t, 'Ana Teste')
    r = dizer(t, 'Acme Teste')
    check('Pula a pergunta de interesse e vai à confirmação', etapa(t) == 'CONFIRMANDO_DADOS' and 'Aplicativos Móveis' in r.texto and 'Qual serviço' not in r.texto, r.texto[:140])
    dizer(t, '3')
    r = dizer(t, 'voltar')
    check('"voltar" cancela a correção sem alterar', etapa(t) == 'CONFIRMANDO_DADOS' and 'Acme Teste' in r.texto, r.texto[:120])
    dizer(t, '4')
    r = dizer(t, '99')
    check('Opção inválida na correção de interesse repete a lista', etapa(t) == 'CORRIGINDO_INTERESSE', 'etapa=%r' % etapa(t))
    dizer(t, 'voltar')
    r = dizer(t, 'sim')
    check('"sim" confirma e envia o PDF de aplicativos', etapa(t) == 'FINALIZADO' and PDF_IDS['app'] in r.media, 'etapa=%r media=%r' % (etapa(t), r.media))
    check('Lead gravado com Aplicativos Móveis', leads(t) == [('Ana Teste', 'Acme Teste', 'Aplicativos Móveis')], 'leads=%r' % leads(t))


def s6():
    """Opção Outros: frase própria, sem PDF."""
    t = telefone(6)
    cadastro_basico(t, 'Beto Teste', 'Pessoa física')
    dizer(t, '6')
    r = dizer(t, '1')
    check('"Outros" mostra a frase própria', 'Conte para a nossa equipe' in r.texto, r.texto[:160])
    check('"Outros" não envia PDF', r.media == '', 'mediaUrl=%r' % r.media)
    check('Lead "Outros" gravado', leads(t) == [('Beto Teste', 'Pessoa física', 'Outros')], 'leads=%r' % leads(t))


def s7():
    """FAQ: respostas oficiais do site (sem IA)."""
    t = telefone(7)
    dizer(t, 'menu')
    r = dizer(t, '3')
    check('Opção 3 abre a lista de dúvidas', etapa(t) == 'DUVIDAS_FAQ' and '8️⃣ Outra pergunta' in r.texto, r.texto[:100])
    trechos = ['empresa júnior de tecnologia', 'associação civil sem fins lucrativos', 'Fomentar o aprendizado', 'treinamentos e workshops',
               'cronograma que atenda', 'suporte contínuo e manutenção', 'cotação detalhada']
    for i, trecho in enumerate(trechos, 1):
        r = dizer(t, str(i))
        check('FAQ %d traz o texto oficial do site' % i, trecho in r.texto, r.texto[:100])
    r = dizer(t, '9')
    check('FAQ: número inválido repete a lista', etapa(t) == 'DUVIDAS_FAQ' and r.texto.startswith('Não entendi'), r.texto[:80])
    check('FAQ: cada resposta termina orientando escolher outro número ou MENU', 'MENU' in dizer(t, '2').texto and 'MENU' in dizer(t, '5').texto, 'orientação ausente')
    r = dizer(t, 'menu')
    check('FAQ: MENU volta ao menu (INICIO, 5 opções)', etapa(t) == 'INICIO' and '5️⃣' in r.texto, 'etapa=%r' % etapa(t))


def s8():
    """IA no texto livre e no modo assistente (opção 8); número inválido não usa IA."""
    t = telefone(8)
    dizer(t, 'menu')
    r = dizer(t, 'quais serviços vocês oferecem?')
    check('Pergunta livre no menu é respondida pela IA', sem_ia_fixa(r, FALLBACK_LIVRE), 'texto fixo: WF04/Gemini falhou')
    check('Resposta da IA traz o menu no rodapé', '1️⃣ Quem somos' in r.texto and '5️⃣' in r.texto, r.texto[-150:])
    check('Continua no menu (INICIO)', etapa(t) == 'INICIO', etapa(t))
    r = dizer(t, '9')
    check('Número inválido: "Não entendi", sem IA', r.texto.startswith('Não entendi') and 'Quem somos' in r.texto, r.texto[:80])
    dizer(t, '3'); dizer(t, '8')
    check('Opção 8 entra no modo assistente', etapa(t) == 'DUVIDAS_IA', etapa(t))
    r = dizer(t, 'Vocês fazem automação para clínica odontológica?')
    check('Modo assistente: IA responde', sem_ia_fixa(r, FALLBACK_LIVRE), 'texto fixo: WF04/Gemini falhou')
    check('Rodapé do modo assistente', 'MENU' in r.texto, r.texto[-120:])
    r = dizer(t, 'falar com especialista')
    check('Atalho em texto leva ao especialista (e grava lead)', etapa(t) == 'TRANSBORDO_HUMANO' and len(leads(t)) == 1, 'etapa=%r leads=%r' % (etapa(t), leads(t)))


def s9():
    """Resumo de 3 linhas com IA usando a conversa com o assistente."""
    t = telefone(9)
    dizer(t, 'menu'); dizer(t, '3'); dizer(t, '8')
    dizer(t, 'Vocês atendem clínicas odontológicas? Preciso de um sistema de agendamento.')
    r = dizer(t, '2')
    check('Do modo assistente, "2" inicia o cadastro', etapa(t) == 'AGUARDANDO_NOME', etapa(t))
    dizer(t, 'Carla Teste'); dizer(t, 'Clínica Teste'); dizer(t, '2')
    r = dizer(t, '1')
    check('Cadastro confirmado', etapa(t) == 'FINALIZADO' and len(leads(t)) == 1, 'etapa=%r' % etapa(t))
    conferir_wf03(t, r'cl[ií]nica|odont|agendamento')


def s10():
    """Vendedor assume e devolve a conversa."""
    t = telefone(10)
    dizer(t, 'menu')
    dizer(t, '#assumir', do_vendedor=True)
    time.sleep(2)
    check('#assumir pausa o bot (TRANSBORDO_HUMANO)', etapa(t) == 'TRANSBORDO_HUMANO', 'etapa=%r' % etapa(t))
    r = dizer(t, 'Oi, tem alguém aí?')
    check('Bot fica em silêncio depois do #assumir', not r.rodou, 'respondeu: %r' % r.texto[:80])
    dizer(t, '#devolver', do_vendedor=True)
    time.sleep(2)
    check('#devolver reativa (INICIO)', etapa(t) == 'INICIO', 'etapa=%r' % etapa(t))
    r = dizer(t, 'menu')
    check('Bot volta a responder', r.rodou, 'sem resposta')
    # número que nunca falou com o bot
    t2 = telefone(11)
    dizer(t2, '#assumir', do_vendedor=True)
    time.sleep(2)
    check('#assumir funciona até para número novo', etapa(t2) == 'TRANSBORDO_HUMANO', 'etapa=%r' % etapa(t2))


def s11():
    """Painel do WF06."""
    st, html = http('GET', N8N + '/webhook/dashboard')
    if st == 404:
        aviso('Painel não testado', 'WF06 não está publicado (404). Publique para testar.')
        return
    check('Painel responde 200 com HTML', st == 200 and '<html' in html.lower(), 'status=%s' % st)
    check('Painel traz as seções principais', all(s in html for s in ['Conversas atendidas', 'Leads captados', 'Taxa de conversão', 'Últimos leads']), 'seções ausentes')
    check('Painel não expõe número completo de teste', PREFIX not in html, 'número de teste apareceu inteiro')


def s12():
    """WF03 responde ao chamador: 200 com leadId (lead válido) e 400 (dados inválidos)."""
    t = telefone(12)
    st, txt = http('POST', N8N + '/webhook/lead', {'nome': 'Auto Teste', 'telefone': t, 'empresa': 'Acme Teste', 'interesse': 'Sites e Landing Pages'})
    if st == 404:
        aviso('WF03 não testado', 'POST /webhook/lead deu 404: WF03 não está publicado.')
        return
    try:
        corpo = json.loads(txt)
    except ValueError:
        corpo = {}
    check('Lead válido → HTTP 200', st == 200, 'status=%s corpo=%s' % (st, txt[:120]))
    check('Corpo traz ok:true e leadId numérico', corpo.get('ok') is True and str(corpo.get('leadId', '')).isdigit(), 'corpo=%s' % txt[:120])
    check('Lead foi gravado no banco', len(leads(t)) == 1, 'leads=%r' % leads(t))
    execucao_wf03(t)   # espera o WF03 terminar (e-mail + resumo) antes do próximo passo
    t2 = telefone(13)
    st, txt = http('POST', N8N + '/webhook/lead', {'nome': '', 'telefone': t2, 'empresa': '', 'interesse': ''})
    try:
        corpo = json.loads(txt)
    except ValueError:
        corpo = {}
    check('Dados inválidos (nome vazio) → HTTP 400', st == 400, 'status=%s corpo=%s' % (st, txt[:120]))
    check('Corpo traz ok:false', corpo.get('ok') is False, 'corpo=%s' % txt[:120])
    check('Nenhum lead gravado para dados inválidos', leads(t2) == [], 'leads=%r' % leads(t2))


def s13():
    """Falha na gravação: com o WF03 fora do ar o cliente NÃO recebe falsa confirmação; ao voltar, funciona."""
    t = telefone(14)
    dizer(t, 'menu'); dizer(t, '2'); dizer(t, 'Auto Teste'); dizer(t, 'Acme Teste')
    dizer(t, '1')   # Sites e Landing Pages -> confirmação
    check('Chegou na confirmação', etapa(t) == 'CONFIRMANDO_DADOS', etapa(t))
    wid = wf['WF03']['id']
    api_post('/workflows/%s/deactivate' % wid)
    try:
        time.sleep(2)
        r = dizer(t, '1')
        check('Com WF03 fora do ar: cliente recebe aviso de problema', 'problema' in r.texto.lower(), r.texto[:120])
        check('Sem falsa confirmação ("Recebemos seus dados")', 'Recebemos seus dados' not in r.texto, r.texto[:120])
        check('Sem PDF enviado', not r.media, 'mediaUrl=%r' % r.media)
        check('Etapa voltou para CONFIRMANDO_DADOS', etapa(t) == 'CONFIRMANDO_DADOS', etapa(t))
        check('Nenhum lead gravado', leads(t) == [], 'leads=%r' % leads(t))
        t2 = telefone(15)
        dizer(t2, 'menu')
        r = dizer(t2, '4')
        check('Especialista com WF03 fora do ar: aviso de problema', 'problema' in r.texto.lower() or 'não consegui' in r.texto.lower(), r.texto[:120])
        check('Especialista: etapa volta para INICIO (bot não fica mudo)', etapa(t2) == 'INICIO', etapa(t2))
    finally:
        api_post('/workflows/%s/activate' % wid)
        time.sleep(3)
    r = dizer(t, '1')
    check('WF03 de volta: confirmar de novo finaliza', etapa(t) == 'FINALIZADO' and 'Recebemos seus dados' in r.texto, 'etapa=%r' % etapa(t))
    check('Lead gravado uma única vez', len(leads(t)) == 1, 'leads=%r' % leads(t))
    conferir_wf03(t)


SERVICOS_TESTE = {   # nº no menu: (nome gravado em leads.interesse, id do PDF no Drive, texto digitado no lugar do número)
    1: ('Sites e Landing Pages', '1RY5AfFS8I00bOngFkhnBpBm51F4vCG3s', None),
    2: ('Sistemas Web Personalizados', '10zMlDW3hT7clZUMYcPWoMQK18n83rRjB', None),
    3: ('Aplicativos Móveis', '1px5B0PVRACmAWNlgThilMQCqFAJdkWij', 'aplicativos móveis'),
    4: ('Automação de Processos', '1Vb7r6Gc8dxvoeFejESo1Jkh0u-E--A9n', None),
    5: ('Automatização de Planilhas', '1EyTUSsg1TSYOwI1wKdB79Q4AIreJOzgb', 'planilhas'),
}


def s14():
    """Os 5 serviços: texto, PDF certo e nome gravado (3 pelo número, 2 digitando o nome)."""
    for n, (nome, pdf_id, digitado) in SERVICOS_TESTE.items():
        t = telefone(20 + n)
        dizer(t, 'menu'); dizer(t, '2'); dizer(t, 'Auto Teste'); dizer(t, 'Acme Teste')
        r = dizer(t, digitado or str(n))
        check('Serviço %d (%s): %s' % (n, nome, 'digitado "%s"' % digitado if digitado else 'pelo número'), etapa(t) == 'CONFIRMANDO_DADOS' and nome in r.texto, r.texto[:120])
        r = dizer(t, '1')
        check('Serviço %d: texto do serviço + "Recebemos seus dados"' % n, 'Recebemos seus dados' in r.texto and nome in r.texto and 'Conheça mais' in r.texto, r.texto[:120])
        check('Serviço %d: envia o PDF certo' % n, pdf_id in r.media and r.arquivo.endswith('.pdf'), 'mediaUrl=%r arquivo=%r' % (r.media, r.arquivo))
        check('Serviço %d: gravado com o nome oficial' % n, leads(t) == [('Auto Teste', 'Acme Teste', nome)], 'leads=%r' % leads(t))
    t = telefone(26)
    dizer(t, 'menu'); dizer(t, '2'); dizer(t, 'Auto Teste'); dizer(t, 'Acme Teste')
    r = dizer(t, 'xyz')
    check('Interesse fora da lista: pede um número de 1 a 6', etapa(t) == 'AGUARDANDO_INTERESSE' and 'Não encontrei' in r.texto, r.texto[:100])


def s15():
    """MENU/0 em qualquer etapa, atalhos do modo assistente, mensagem após o cadastro e IA sem preço/prazo."""
    t = telefone(27)
    dizer(t, 'menu'); dizer(t, '2'); dizer(t, 'Auto Teste')
    r = dizer(t, 'menu')
    check('MENU no meio do cadastro: INICIO e dados apagados', etapa(t) == 'INICIO' and dados(t) == {} and '5️⃣' in r.texto, 'etapa=%r dados=%r' % (etapa(t), dados(t)))
    dizer(t, '2'); dizer(t, 'Auto Teste')
    r = dizer(t, '0')
    check('"0" no meio do cadastro: INICIO e dados apagados', etapa(t) == 'INICIO' and dados(t) == {}, 'etapa=%r dados=%r' % (etapa(t), dados(t)))
    dizer(t, '3')
    r = dizer(t, 'MENU')
    check('MENU na lista de dúvidas: INICIO', etapa(t) == 'INICIO' and '5️⃣' in r.texto, 'etapa=%r' % etapa(t))
    dizer(t, '3'); dizer(t, '8')
    r = dizer(t, 'menu')
    check('MENU no modo assistente: INICIO', etapa(t) == 'INICIO' and '5️⃣' in r.texto, 'etapa=%r' % etapa(t))
    # atalhos dentro do modo assistente
    dizer(t, '3'); dizer(t, '8')
    r = dizer(t, '1')
    check('Modo assistente: "1" envia Quem somos', QUEM_ID in r.media, 'mediaUrl=%r' % r.media)
    dizer(t, '3'); dizer(t, '8')
    r = dizer(t, '3')
    check('Modo assistente: "3" abre as dúvidas frequentes', etapa(t) == 'DUVIDAS_FAQ', 'etapa=%r' % etapa(t))
    # IA: não inventa preço nem prazo
    dizer(t, '8')
    r = dizer(t, 'quanto custa um site?')
    check('IA responde sobre preço (não cai no texto fixo)', sem_ia_fixa(r, FALLBACK_LIVRE), 'texto fixo: WF04/Gemini falhou')
    check('IA não inventa valor (sem R$)', 'R$' not in r.texto, r.texto[:160])
    r = dizer(t, 'em quantos dias fica pronto?')
    check('IA não inventa prazo (sem "N dias/semanas/meses")', not re.search(r'\d+\s*(dias|semanas|meses)', r.texto, re.I), r.texto[:160])
    # memória da conversa
    dizer(t, 'vocês fazem aplicativo?')
    r = dizer(t, 'e quanto tempo leva?')
    if not re.search(r'aplicativ|app|mobile|celular', r.texto, re.I):
        aviso('IA não citou "aplicativo" na 2ª resposta (memória)', r.texto[:160])
    else:
        check('Memória: 2ª resposta entende que a pergunta é sobre aplicativos', True)
    # depois do cadastro
    t2 = telefone(28)
    cadastro_basico(t2, 'Auto Teste', 'Acme Teste')
    dizer(t2, '1')
    dizer(t2, '1')
    check('Cadastro concluído (FINALIZADO)', etapa(t2) == 'FINALIZADO' and len(leads(t2)) == 1, 'etapa=%r' % etapa(t2))
    r = dizer(t2, 'quando vão me ligar?')
    check('Mensagem após o cadastro: IA responde (não cai no texto fixo)', sem_ia_fixa(r, ['Já recebemos os seus dados']), 'texto fixo: WF04/Gemini falhou')
    check('Após o cadastro: segue FINALIZADO e NENHUM segundo lead', etapa(t2) == 'FINALIZADO' and len(leads(t2)) == 1, 'etapa=%r leads=%r' % (etapa(t2), leads(t2)))
    r = dizer(t2, '0')
    check('"0" depois de finalizar: INICIO e dados apagados', etapa(t2) == 'INICIO' and dados(t2) == {}, 'etapa=%r' % etapa(t2))
    execucao_wf03(t2)


CENARIOS = {'s1': s1, 's2': s2, 's3': s3, 's4': s4, 's5': s5, 's6': s6, 's7': s7, 's8': s8, 's9': s9, 's10': s10, 's11': s11, 's12': s12, 's13': s13, 's14': s14, 's15': s15}


def main():
    global cenario_atual
    args = [a.lower() for a in sys.argv[1:]]
    if '--limpar' in args:
        limpar()
        print('Dados de teste apagados.')
        return
    escolhidos = [a for a in args if a in CENARIOS] or list(CENARIOS)
    preparar()
    limpar()
    inicio = time.time()
    try:
        for nome in escolhidos:
            cenario_atual = nome
            print('\n== %s · %s' % (nome.upper(), (CENARIOS[nome].__doc__ or '').strip()))
            CENARIOS[nome]()
    finally:
        limpar()
    ok = sum(1 for r in resultados if r[2] == 'OK')
    falhas = [r for r in resultados if r[2] == 'FALHA']
    avisos = [r for r in resultados if r[2] == 'AVISO']
    print('\n==== RESUMO: %d verificações · %d OK · %d FALHAS · %d avisos · %.0f s ====' % (len(resultados), ok, len(falhas), len(avisos), time.time() - inicio))
    for r in falhas:
        print('  ✘ [%s] %s → %s' % (r[0], r[1], r[3]))
    for r in avisos:
        print('  ! [%s] %s → %s' % (r[0], r[1], r[3]))
    nome_arq = 'relatorio_testes_automaticos.md'
    with open(nome_arq, 'w', encoding='utf-8') as f:
        f.write('# Relatório dos testes automáticos\n\nExecutado em %s · %d verificações · %d OK · %d falhas · %d avisos\n\n' % (
            datetime.now().strftime('%d/%m/%Y %H:%M'), len(resultados), ok, len(falhas), len(avisos)))
        f.write('| Cenário | Verificação | Resultado | Detalhe |\n|---|---|---|---|\n')
        for c, n, s, d in resultados:
            f.write('| %s | %s | %s | %s |\n' % (c.upper(), n, {'OK': '✅ OK', 'FALHA': '❌ FALHA', 'AVISO': '⚠️ AVISO'}[s], d.replace('|', '/').replace('\n', ' ')))
    print('Relatório salvo em %s' % nome_arq)
    sys.exit(1 if falhas else 0)


if __name__ == '__main__':
    main()
