"""Contratos HTTP: proteção, transação, persistência compartilhada e regras clínicas."""
from datetime import date
import json
import base64

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from siap import catalogo, finalidades
from siap.db import criar_engine, fabrica_sessoes
from siap.inventario import carregar_inventario_inicial
from siap.models import Avaliacao, RegistroAuditoria, BateriaPesquisa
from siap import web_api as web

SENHA = "senha-exclusiva-de-teste-1234"


@pytest.fixture
def client(monkeypatch, url_banco):
    monkeypatch.setenv("DATABASE_URL", url_banco)
    monkeypatch.setenv("APP_PASSWORD", SENHA)
    engine = criar_engine(url_banco)
    with fabrica_sessoes(engine).begin() as s:
        finalidades.carregar_finalidades_padrao(s)
        carregar_inventario_inicial(s)
    web.fabrica.cache_clear()
    with TestClient(web.app, base_url="https://testserver") as c:
        yield c
    if web.fabrica.cache_info().currsize:
        web.fabrica().kw["bind"].dispose()
    web.fabrica.cache_clear()
    engine.dispose()


def entrar(c):
    r = c.post("/api/core/login", json={"senha": SENHA})
    assert r.status_code == 200
    assert all(x in r.headers["set-cookie"].lower() for x in ["httponly", "secure", "samesite=strict"])


def criar(c):
    b = c.get("/api/core/bootstrap").json()
    r = c.post("/api/core/avaliacoes", json={"finalidade_id": b["finalidades"][0]["id"],
        "faixa_etaria": "Adulto", "data_inicio": catalogo.hoje().isoformat(), "demanda": "Demanda fictícia"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_api_fechada_sem_senha_e_cookie(client, monkeypatch):
    assert client.get("/api/core/health").status_code == 200
    assert client.get("/api/core/avaliacoes").status_code == 401
    assert client.post("/api/core/login", json={"senha": "errada"}).status_code == 401
    monkeypatch.delenv("APP_PASSWORD")
    assert client.post("/api/core/login", json={"senha": SENHA}).status_code == 503


def test_cookie_invalido_e_troca_de_senha_invalidam_sessao(client, monkeypatch):
    entrar(client)
    assert client.get("/api/core/bootstrap").status_code == 200
    monkeypatch.setenv("APP_PASSWORD", SENHA + "-nova")
    assert client.get("/api/core/bootstrap").status_code == 401
    client.cookies.clear()
    client.cookies.set(web.COOKIE, "9999999999.falso.falso")
    assert client.get("/api/core/avaliacoes").status_code == 401


def test_csrf_tipo_de_conteudo_e_corpo_grande(client):
    assert client.post("/api/core/login", json={"senha": SENHA}, headers={"Origin": "https://hostil.example"}).status_code == 403
    assert client.post("/api/core/login", content="senha=qualquer").status_code == 415
    assert client.post("/api/core/login", content=b"x" * (web.MAX_BODY + 1), headers={"Content-Type": "application/json"}).status_code == 413


def test_avaliacao_compartilha_banco_e_recusa_identificadores(client):
    entrar(client)
    id = criar(client)
    with web.fabrica().begin() as s:
        assert s.get(Avaliacao, id).codigo.startswith("AV-")
        assert s.scalar(select(RegistroAuditoria).where(RegistroAuditoria.acao == "criar_avaliacao"))
    body = {"tipo": "Entrevista", "data": catalogo.hoje().isoformat(), "conteudo": "CPF 123.456.789-00"}
    assert client.post(f"/api/core/avaliacoes/{id}/registros", json=body).status_code == 422
    body["conteudo"] = "Relato fictício para teste de persistência."
    assert client.post(f"/api/core/avaliacoes/{id}/registros", json=body).status_code == 200
    assert len(client.get(f"/api/core/avaliacoes/{id}").json()["registros"]) == 1
    client.post("/api/core/logout", json={})
    assert client.get("/api/core/avaliacoes").status_code == 401
    entrar(client)
    assert client.get("/api/core/avaliacoes").json()[0]["id"] == id


def test_bateria_revisoes_e_bloqueio_satepsi(client):
    entrar(client)
    id = criar(client)
    catalog = client.get("/api/core/catalogo").json()
    vid = catalog[0]["versao_id"]
    body = {"nome": "Coleção fictícia", "versoes_ids": [vid]}
    r = client.post("/api/core/baterias", json=body)
    assert r.status_code == 200
    assert client.post("/api/core/baterias", json=body).status_code == 422
    body["anterior_id"] = r.json()["id"]
    assert client.post("/api/core/baterias", json=body).json()["revisao"] == 2
    assert len(client.get("/api/core/baterias").json()) == 2
    r = client.post(f"/api/core/avaliacoes/{id}/aplicacoes", json={"versao_id": vid,
        "data_aplicacao": catalogo.hoje().isoformat(), "modalidade": "Coletiva presencial"})
    assert r.status_code == 422 and "bloqueado" in r.json()["detail"].lower()


@pytest.mark.parametrize("body", [None, [], {"senha": {}}, {"senha": SENHA, "admin": True}])
def test_entrada_malformada_nao_vira_erro_interno(client, body):
    r = client.post("/api/core/login", content=json.dumps(body), headers={"Content-Type": "application/json"})
    assert r.status_code in {400, 422}


def test_documento_rascunho_nao_emite_sem_revisao(client):
    entrar(client)
    id = criar(client)
    r = client.post(f"/api/core/avaliacoes/{id}/documentos", json={"tipo": "laudo"})
    assert r.status_code == 200, r.text
    doc = r.json()
    assert doc["status"] == "rascunho"
    assert client.post(f'/api/core/documentos/{doc["id"]}/emitir', json={}).status_code == 422
    assert client.post(f'/api/core/documentos/{doc["id"]}/aprovar', json={"confirmo_revisao_e_autoria": "sim"}).status_code == 422
    assert client.post(f'/api/core/documentos/{doc["id"]}/exportar', json={"formato": "docx", "aceite": False}).status_code == 422
    download = client.post(f'/api/core/documentos/{doc["id"]}/exportar', json={"formato": "docx", "aceite": True})
    assert download.status_code == 200 and download.content.startswith(b"PK")
    assert client.get("/api/core/auditoria").status_code == 200


def test_edicao_nao_aceita_secao_de_outro_documento(client):
    entrar(client)
    id = criar(client)
    a = client.post(f"/api/core/avaliacoes/{id}/documentos", json={"tipo": "laudo"}).json()
    b = client.post(f"/api/core/avaliacoes/{id}/documentos", json={"tipo": "relatorio"}).json()
    r = client.post(f'/api/core/documentos/{a["id"]}/secoes', json={"secoes": {str(b["secoes"][0]["id"]): "Texto fictício"}})
    assert r.status_code == 422


def test_pesquisa_importa_calcula_e_bloqueia_identificadores(client):
    entrar(client)
    content = b"i1,i2\n1,2\n2,4\n3,6\n4,8\n"
    r = client.post("/api/core/pesquisa", json={"nome": "Ficticio", "nome_arquivo": "ficticio.csv",
        "arquivo_base64": base64.b64encode(content).decode()})
    assert r.status_code == 200, r.text
    id = r.json()["id"]
    assert client.get(f"/api/core/pesquisa/{id}").json()["colunas"] == ["i1", "i2"]
    r = client.post(f"/api/core/pesquisa/{id}/analisar", json={"metodo": "descritivas", "colunas": ["i1", "i2"]})
    assert r.status_code == 200, r.text
    rows = r.json()["resultado"]
    assert rows[0]["Média"] == 2.5 and rows[1]["Média"] == 5
    assert "Python" in r.json()["origem"]
    r = client.post(f"/api/core/pesquisa/{id}/analisar", json={"metodo": "afe", "colunas": ["i1", "i2"]})
    assert r.status_code == 422  # matriz singular: não retorna estimativas aparentando validade
    bad = b"email,i1\nteste@example.com,1\n"
    r = client.post("/api/core/pesquisa", json={"nome": "Identificadores", "nome_arquivo": "ficticio.csv",
        "arquivo_base64": base64.b64encode(bad).decode()})
    assert r.status_code == 422


def test_catalogo_e_verificacao_por_finalidade(client):
    entrar(client)
    r = client.post("/api/core/catalogo", json={"nome": "Instrumento fictício para contrato HTTP",
        "categoria": "Outros", "nome_versao": "Versão fictícia"})
    assert r.status_code == 200
    item = next(x for x in client.get("/api/core/catalogo").json() if "contrato HTTP" in x["instrumento"])
    assert item["situacao"]["liberado"] is False
    b = client.get("/api/core/bootstrap").json()
    body = {"status": "favoravel", "data_consulta": catalogo.hoje().isoformat(), "fonte": "Fonte fictícia de teste",
        "validade_dias": 30, "abrange_todas_finalidades": False, "finalidades_ids": [b["finalidades"][0]["id"]]}
    endpoint = f'/api/core/catalogo/{item["versao_id"]}/verificacoes'
    assert client.post(endpoint, json=body).status_code == 422
    body.update(arquivo_base64=base64.b64encode(b"evidencia estritamente ficticia").decode(),
                evidencia_nome="teste.pdf", evidencia_tipo="application/pdf")
    assert client.post(endpoint, json=body).status_code == 200
    id = criar(client)
    r = client.get(f"/api/core/avaliacoes/{id}")
    option = next(v for v in r.json()["opcoes"] if v["versao_id"] == item["versao_id"])
    assert option["situacao"]["liberado"] is True


def test_finalidade_outra_e_transacao_sem_orfaos(client):
    entrar(client)
    body = {"faixa_etaria": "Adulto", "data_inicio": catalogo.hoje().isoformat(), "finalidade_livre": "Finalidade fictícia descrita"}
    a = client.post("/api/core/avaliacoes", json=body)
    assert a.status_code == 200 and a.json()["finalidade"] == body["finalidade_livre"]
    b = client.post("/api/core/avaliacoes", json=body)
    assert b.json()["finalidade_id"] == a.json()["finalidade_id"]
    body.update(finalidade_livre="Não deve persistir", faixa_etaria="perfil inválido")
    assert client.post("/api/core/avaliacoes", json=body).status_code == 422
    assert "Não deve persistir" not in [f["nome"] for f in client.get("/api/core/bootstrap").json()["finalidades"]]


@pytest.mark.parametrize("entrada", ["correcao", "correcao_documento", "revisao_documento"])
def test_espaco_direto_sem_pendencias_de_avaliacao_completa(client, entrada):
    entrar(client)
    r = client.post("/api/core/espacos", json={"entrada": entrada})
    assert r.status_code == 200
    id = r.json()["id"]
    detail = client.get(f"/api/core/avaliacoes/{id}").json()
    assert detail["fluxo_entrada"] == entrada
    assert not any("entrevista" in p.lower() or "Demanda" in p for p in detail["pendencias"])
    if entrada != "revisao_documento":
        assert client.post(f"/api/core/avaliacoes/{id}/correcoes", json={"instrumento": "Material fictício", "resultado": "Anotação profissional de teste", "referencia": "Fonte fictícia para teste"}).status_code == 200
    assert client.post(f"/api/core/avaliacoes/{id}/documentos", json={"tipo": "declaracao"}).status_code == 200


def test_upload_privado_download_e_importacao_em_duas_etapas(client):
    from test_arquivos_avaliacao import png, docx
    entrar(client)
    id = client.post("/api/core/espacos", json={"entrada": "correcao_documento"}).json()["id"]
    body = {"nome_arquivo": "desenho.png", "arquivo_base64": base64.b64encode(png()).decode(), "categoria": "desenho", "confirmo_sem_identificadores": False}
    url = f"/api/core/avaliacoes/{id}/anexos"
    assert client.post(url, json=body).status_code == 422
    body["confirmo_sem_identificadores"] = True
    r = client.post(url, json=body)
    assert r.status_code == 200, r.text
    anexo = r.json()["id"]
    download = client.get(f"/api/core/anexos/{anexo}/arquivo")
    assert download.status_code == 200 and download.content.startswith(b"\x89PNG")
    assert download.headers["cache-control"] == "no-store"
    assert "attachment" in download.headers["content-disposition"]
    original = {"nome_arquivo": "relatorio.docx", "arquivo_base64": base64.b64encode(docx()).decode()}
    before = client.get("/api/core/documentos").json()
    preview = client.post("/api/core/documentos/importar/previa", json=original)
    assert preview.status_code == 200 and preview.json()["salvo"] is False
    assert client.get("/api/core/documentos").json() == before
    imported = client.post(f"/api/core/avaliacoes/{id}/documentos/importar", json={"tipo": "relatorio", "texto": preview.json()["texto"], "confirmo_sem_identificadores": True})
    assert imported.status_code == 200 and imported.json()["status"] == "rascunho"
    client.post("/api/core/logout", json={})
    assert client.get(f"/api/core/anexos/{anexo}/arquivo").status_code == 401


def test_liberacao_temporaria_sem_senha_e_retorno_ao_acesso_privado(client, monkeypatch):
    assert client.get("/api/core/bootstrap").status_code == 401
    monkeypatch.setenv("SYNAPSI_TESTE_ABERTO", "1")
    r = client.get("/api/core/bootstrap")
    assert r.status_code == 200 and r.json()["teste_aberto"] is True
    login = client.post("/api/core/login", json={"senha": "qualquer texto"})
    assert login.status_code == 200 and "set-cookie" not in login.headers
    work = client.post("/api/core/espacos", json={"entrada": "correcao"})
    assert work.status_code == 200
    id = work.json()["id"]
    assert client.get(f"/api/core/avaliacoes/{id}").status_code == 200
    monkeypatch.delenv("SYNAPSI_TESTE_ABERTO")
    assert client.get(f"/api/core/avaliacoes/{id}").status_code == 401
    entrar(client)
    assert client.get(f"/api/core/avaliacoes/{id}").status_code == 200


def test_cliente_nao_habilita_modo_publico_por_url_ou_cookie(client):
    client.cookies.set("SYNAPSI_TESTE_ABERTO", "1")
    assert client.get("/api/core/bootstrap?SYNAPSI_TESTE_ABERTO=1").status_code == 401


def test_api_audio_e_transcricao_do_inquerito_vinculados_ao_htp(client):
    from tests.test_arquivos_avaliacao import wav, docx
    entrar(client)
    id = criar(client)
    versao = next(v for v in client.get('/api/core/catalogo').json() if v['sigla'] == 'HTP')['versao_id']
    base = {'categoria':'inquerito_audio', 'nome_arquivo':'inquerito.wav',
            'arquivo_base64':base64.b64encode(wav()).decode(), 'versao_id':versao,
            'confirmo_sem_identificadores':True}
    r = client.post(f'/api/core/avaliacoes/{id}/anexos', json=base)
    assert r.status_code == 200, r.text
    audio = client.get(f"/api/core/anexos/{r.json()['id']}/arquivo")
    assert audio.content == wav() and audio.headers['content-type'].startswith('audio/wav')
    base.update(categoria='inquerito_transcricao', nome_arquivo='inquerito.docx',
                arquivo_base64=base64.b64encode(docx()).decode(), texto='Resposta fictícia revisada.')
    r = client.post(f'/api/core/avaliacoes/{id}/anexos', json=base)
    assert r.status_code == 200, r.text
    caso = client.get(f'/api/core/avaliacoes/{id}').json()
    assert len(caso['anexos']) == 2
    assert all('HTP' in x['descricao'] for x in caso['anexos'])
    assert len(caso['registros']) == 1 and 'Resposta fictícia revisada.' in caso['registros'][0]['conteudo']
    before = len(caso['anexos'])
    base['texto'] = 'pessoa@example.com'
    assert client.post(f'/api/core/avaliacoes/{id}/anexos', json=base).status_code == 422
    assert len(client.get(f'/api/core/avaliacoes/{id}').json()['anexos']) == before


def test_dashboard_calculo_visual_e_integracao_http(client):
    from tests.test_apoio_resultados import figura
    entrar(client)
    id=criar(client)
    data={'metodo':'soma','respostas':'1;2;3','instrumento':'Exercício fictício',
          'medida':'Medida fictícia','referencia':'Regra sintética própria'}
    preview=client.post(f'/api/core/avaliacoes/{id}/apoio/calcular',json=data)
    assert preview.status_code==200 and preview.json()['resultado']['valor']==6
    assert preview.json()['registro_id'] is None
    assert client.get(f'/api/core/avaliacoes/{id}/dashboard').json()['metricas']['medidas']==0
    assert client.post(f'/api/core/avaliacoes/{id}/apoio/calcular',json=data|{'salvar':True}).status_code==422
    r=client.post(f'/api/core/avaliacoes/{id}/apoio/calcular',json=data|{'salvar':True,'confirmo':True})
    assert r.status_code==200 and r.json()['registro_id']
    dash=client.get(f'/api/core/avaliacoes/{id}/dashboard').json()
    assert dash['metricas']['medidas']==1 and dash['linhas'][0]['percentil'] is None
    content={'nome_arquivo':'desenho.png','arquivo_base64':base64.b64encode(figura()).decode(),
             'categoria':'desenho','confirmo_sem_identificadores':True}
    x=client.post(f'/api/core/avaliacoes/{id}/anexos',json=content).json()['id']
    body={'itens_desenho':[{'anexo_id':x,'papel':'casa'}]}
    r=client.post(f'/api/core/avaliacoes/{id}/apoio/desenhos',json=body)
    assert r.status_code==200 and r.json()['resultado']['itens'][0]['caixa_pct']==[20,30,61,71]
    assert client.post(f'/api/core/avaliacoes/{id}/apoio/desenhos',json=body|{'salvar':True,'confirmo':True}).status_code==200
    body['itens_desenho'][0]['papel']=['casa']
    assert client.post(f'/api/core/avaliacoes/{id}/apoio/desenhos',json=body).status_code==422
    campos=dict.fromkeys(['demanda','hipotese','evidencias','divergencias','alternativas','limites','conduta','referencia'],'Texto autoral fictício.')
    assert client.post(f'/api/core/avaliacoes/{id}/apoio/integracao',json=campos|{'confirmo':True}).status_code==200
    assert len(client.get(f'/api/core/avaliacoes/{id}/dashboard').json()['evidencias'])==3
    padrao = client.get(f'/api/core/avaliacoes/{id}/dashboard').json()['padrao_avaliativo']
    desenvolvimento = {x['campo']: 'Dados fictícios; etapa desenvolvida para revisão.' for x in padrao}
    r = client.post(f'/api/core/avaliacoes/{id}/apoio/integracao', json=campos | {'confirmo': True, 'desenvolvimento': desenvolvimento})
    assert r.status_code == 200 and r.json()['resultado']['desenvolvimento'] == desenvolvimento
    assert client.post(f'/api/core/avaliacoes/{id}/apoio/integracao', json=campos | {'confirmo': True, 'desenvolvimento': {}}).status_code == 422
    client.cookies.clear()
    assert client.get(f'/api/core/avaliacoes/{id}/dashboard').status_code==401


def test_acervo_privado_nao_e_liberado_pelo_modo_publico(client,monkeypatch):
    from siap import consultoria_acervo as ca
    from tests.test_consultoria_acervo import fonte
    monkeypatch.setenv('SYNAPSI_TESTE_ABERTO','1')
    monkeypatch.setattr(ca,'ler_fontes',lambda:[fonte()])
    assert client.get('/api/core/bootstrap').status_code==200
    assert client.get('/api/core/conhecimento/status').status_code==401
    assert client.post('/api/core/conhecimento/consultar',json={}).status_code==401
    # O login normal em testes abertos não cria audiência para o acervo.
    assert client.post('/api/core/login',json={'senha':SENHA}).status_code==200
    assert client.get('/api/core/conhecimento/status').status_code==401
    assert client.post('/api/core/conhecimento/entrar',json={'senha':'incorreta'}).status_code==401
    r=client.post('/api/core/conhecimento/entrar',json={'senha':SENHA})
    assert r.status_code==200
    assert all(x in r.headers['set-cookie'].lower() for x in ['httponly','secure','samesite=strict'])
    assert client.get('/api/core/conhecimento/status').json()['fichas_revisadas']==1
    id=client.post('/api/core/espacos',json={'entrada':'correcao'}).json()['id']
    q={'avaliacao_id':id,'pergunta':'Como interpretar percentis?', 'dominio':'psicometria','confirmo_sinteticos':True}
    d=client.post('/api/core/conhecimento/consultar',json=q)
    assert d.status_code==200,d.text
    assert d.json()['fontes'][0]['id']=='F1' and not d.json()['salvo_no_caso']
    assert client.get(f'/api/core/avaliacoes/{id}').json()['registros']==[]
    assert client.post('/api/core/conhecimento/consultar',json=q|{'confirmo_sinteticos':'true'}).status_code==422
    assert client.post('/api/core/conhecimento/consultar',json=q|{'modo':'generativo','autorizo_envio':False}).status_code==422
    assert client.post('/api/core/conhecimento/sair',json={}).status_code==200
    assert client.get('/api/core/conhecimento/status').status_code==401
    assert client.get('/api/core/bootstrap').status_code==200


def test_cookie_do_app_nao_autoriza_acervo_e_troca_senha_revoga(client,monkeypatch):
    from siap import consultoria_acervo as ca
    monkeypatch.setattr(ca,'ler_fontes',lambda:[])
    entrar(client)
    client.cookies.set(web.COOKIE_KB,client.cookies.get(web.COOKIE),domain='testserver.local',path='/')
    assert client.get('/api/core/conhecimento/status').status_code==401
    client.post('/api/core/conhecimento/entrar',json={'senha':SENHA})
    assert client.get('/api/core/conhecimento/status').status_code==200
    monkeypatch.setenv('APP_PASSWORD','outra-senha-administrativa-123456')
    assert client.get('/api/core/conhecimento/status').status_code==401


def test_configuracao_ia_privada_exige_consentimento_cifra_chave_e_nao_expoe(client,monkeypatch):
    from siap import ia,segredos
    from siap.models import SegredoCifrado
    monkeypatch.setenv('SYNAPSI_TESTE_ABERTO','1')
    seen=[]
    monkeypatch.setattr(ia,'testar_chave',lambda chave:seen.append(chave) or 'Modelo de teste')
    segredo_teste='chave-falsa-exclusiva-do-teste-123456789'
    body={'habilitar':True,'chave_api':segredo_teste,'confirmo_sinteticos':True,'autorizo_envio':True}
    assert client.post('/api/core/conhecimento/ia/configurar',json=body).status_code==401
    client.post('/api/core/conhecimento/entrar',json={'senha':SENHA})
    assert client.post('/api/core/conhecimento/ia/configurar',json=body|{'autorizo_envio':False}).status_code==422
    assert not seen
    r=client.post('/api/core/conhecimento/ia/configurar',json=body)
    assert r.status_code==200 and segredo_teste not in r.text and seen==[segredo_teste]
    with web.fabrica().begin() as s:
        row=s.get(SegredoCifrado,segredos.CHAVE_ANTHROPIC)
        assert segredo_teste not in row.cifrado
        assert segredos.ler(s,segredos.CHAVE_ANTHROPIC)==segredo_teste
        logs=' '.join(x.detalhes for x in s.scalars(select(RegistroAuditoria)))
        assert segredo_teste not in logs
    assert client.post('/api/core/conhecimento/ia/configurar',json={'habilitar':False}).status_code==200
