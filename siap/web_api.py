"""Interface HTTP para os mesmos serviços usados pelo Streamlit.

Sem banco alternativo, sem migrações em requisições e sem credenciais no navegador.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from functools import lru_cache
import hashlib
import base64
import hmac
import json
import math
import os
import secrets
import time
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from sqlalchemy.orm import sessionmaker

from . import avaliacoes as av, baterias, catalogo, documentos as dc, finalidades, fluxo
from .db import database_url, normalizar_url, validar_url
from .models import Avaliacao, DocumentoPsicologico, RegistroAuditoria

PREFIX = "/api/core"
COOKIE = "__Host-synapsi"
COOKIE_KB = "__Host-synapsi-kb"
TTL_KB = 60 * 60
TTL = 8 * 60 * 60
MAX_BODY = 4 * 1024 * 1024
app = FastAPI(title="Synapsi", docs_url=None, redoc_url=None, openapi_url=None)


def teste_aberto():
    """Liberação temporária explícita no servidor; o padrão continua sendo privado."""
    return os.environ.get("SYNAPSI_TESTE_ABERTO") == "1"


def segredo():
    value = os.environ.get("APP_PASSWORD", "")
    if len(value) < 16:
        raise HTTPException(503, "Acesso indisponível: configure APP_PASSWORD com pelo menos 16 caracteres.")
    return value.encode()


def assinar(value):
    return hmac.new(segredo(), value.encode(), hashlib.sha256).hexdigest()


def novo_token():
    body = f"{int(time.time()) + TTL}.{secrets.token_hex(24)}"
    return body + "." + assinar(body)


def autenticar(request):
    if teste_aberto():
        return
    token = request.cookies.get(COOKIE, "")
    try:
        expires, nonce, signature = token.split(".")
        body = expires + "." + nonce
        valid = len(nonce) == 48 and int(time.time()) < int(expires) <= int(time.time()) + TTL + 5
        valid = valid and hmac.compare_digest(signature, assinar(body))
    except (ValueError, TypeError):
        valid = False
    if not valid:
        raise HTTPException(401, "Entre para acessar seu espaço de trabalho.")


@lru_cache(maxsize=1)
def fabrica():
    # A ausência do PostgreSQL/TLS em produção bloqueia o acesso, sem fallback local.
    url = database_url()
    validar_url(url)
    engine = create_engine(normalizar_url(url), pool_pre_ping=True, hide_parameters=True,
                           pool_size=2, max_overflow=1) if not url.startswith("sqlite") else create_engine(
                               url, connect_args={"check_same_thread": False})
    return sessionmaker(engine, expire_on_commit=False)


@contextmanager
def transacao():
    with fabrica().begin() as s:
        # Migrações são aplicadas por scripts/migrar.py, fora de requisições concorrentes.
        revision = s.scalar(text("SELECT version_num FROM alembic_version"))
        if revision not in {"0007", "0008", "0009"}:
            raise HTTPException(503, "Atualização do banco pendente. Execute as migrações da versão publicada.")
        s.info["revisao_banco"] = revision
        yield s


def serializar(value):
    if is_dataclass(value):
        return serializar(asdict(value))
    if isinstance(value, dict):
        return {str(k): serializar(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializar(v) for v in value]
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if hasattr(value, "to_dict"):
        try:
            return serializar(value.reset_index().to_dict(orient="records"))
        except TypeError:
            return serializar(value.to_dict())
    if hasattr(value, "tolist"):
        return serializar(value.tolist())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


async def dados(request, permitidos, obrigatorios=()):
    try:
        body = await request.json()
    except (ValueError, UnicodeError):
        raise HTTPException(400, "Informe um JSON válido.")
    if not isinstance(body, dict) or set(body) - set(permitidos) or set(obrigatorios) - set(body):
        raise HTTPException(422, "Campos inválidos ou obrigatórios ausentes.")
    for key, value in body.items():
        if key in {"finalidade_id", "versao_id", "anterior_id", "idade", "n_fatores", "validade_dias", "aplicacao_id", "limiar", "avaliacao_id"}:
            if value is None and key in {"idade", "anterior_id", "aplicacao_id"}:
                continue
            if type(value) is not int or value < (0 if key == "idade" else 1):
                raise HTTPException(422, "Identificador ou idade inválidos.")
        elif key in {"versoes_ids", "finalidades_ids"}:
            if not isinstance(value, list) or len(value) > 500 or any(type(i) is not int or i < 1 for i in value):
                raise HTTPException(422, "Seleção de versões inválida.")
        elif key == "colunas":
            if not isinstance(value, list) or not value or len(value) > 40 or len(set(map(str, value))) != len(value) or any(not isinstance(v, str) or len(v) > 200 for v in value):
                raise HTTPException(422, "Seleção de colunas inválida.")
        elif key == "itens_desenho":
            if not isinstance(value, list) or not 1 <= len(value) <= 6 or any(
                not isinstance(v, dict) or set(v) != {"anexo_id", "papel"} or type(v["anexo_id"]) is not int or v["anexo_id"] < 1 or
                not isinstance(v["papel"], str) or len(v["papel"]) > 20 for v in value):
                raise HTTPException(422, "Confira a seleção dos desenhos.")
        elif key in {"confirmo_revisao_e_autoria", "aceite", "abrange_todas_finalidades", "confirmo_sem_identificadores", "salvar", "confirmo", "confirmo_sinteticos", "autorizo_envio", "habilitar"}:
            if type(value) is not bool:
                raise HTTPException(422, "Confirmação inválida.")
        elif key == "desenvolvimento":
            if not isinstance(value, dict) or len(value) > 5 or any(not isinstance(v, str) or len(v) > 6000 for v in value.values()):
                raise HTTPException(422, "Desenvolvimento da avaliação inválido.")
        elif key == "secoes":
            if not isinstance(value, dict) or len(value) > 30 or any(not isinstance(v, str) or len(v) > 80000 for v in value.values()):
                raise HTTPException(422, "Seções inválidas.")
        elif not isinstance(value, str) or len(value) > (4100000 if key == "arquivo_base64" else 80000 if key == "texto" else 20000):
            raise HTTPException(422, "Texto inválido ou muito longo.")
    return body


def campos(obj, nomes):
    return {k: getattr(obj, k) for k in nomes.split()}


def avaliacao_json(a):
    from .modelos_demonstracao import PREFIXO
    partes = a.contexto.removeprefix(PREFIXO).split(' · ', 1) if a.contexto.startswith(PREFIXO) else []
    return {**campos(a, "id codigo finalidade_id faixa_etaria idade escolaridade contexto demanda status data_inicio fluxo_entrada"),
            "finalidade": a.finalidade.nome,
            "modelo": {'chave': partes[0], 'titulo': partes[1]} if len(partes) == 2 else None}


def documento_json(s, d):
    from .modelos_demonstracao import PREFIXO
    return {**campos(d, "id codigo tipo status avaliacao_id"),
            "modelo": d.avaliacao.contexto.startswith(PREFIXO),
            "secoes": [campos(sec, "id titulo conteudo") for sec in d.secoes],
            "checagem": serializar(dc.checar(s, d.id))}


@app.middleware("http")
async def proteger(request: Request, call_next):
    try:
        if request.method not in {"GET", "POST"}:
            raise HTTPException(405, "Método indisponível.")
        if request.method == "POST":
            origin = request.headers.get("origin")
            if (origin and urlsplit(origin).netloc != request.headers.get("host")) or request.headers.get("sec-fetch-site") == "cross-site":
                raise HTTPException(403, "Origem da requisição recusada.")
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                raise HTTPException(415, "Envie application/json.")
            # Mede os bytes reais, inclusive quando não há Content-Length.
            body = await request.body()
            if len(body) > MAX_BODY:
                raise HTTPException(413, "Arquivo ou formulário muito grande (máximo 4 MB no envio).")
        if request.url.path not in {PREFIX + "/login", PREFIX + "/health", PREFIX + "/conhecimento/entrar", PREFIX + "/conhecimento/sair"}:
            autenticar(request)
        response = await call_next(request)
    except HTTPException as e:
        response = JSONResponse({"detail": e.detail}, status_code=e.status_code)
    except Exception:
        response = JSONResponse({"detail": "Serviço indisponível. Confira a configuração da implantação."}, status_code=503)
    response.headers.update({"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                             "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"})
    return response


@app.exception_handler(ValueError)
async def erro_validacao(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=422)


@app.exception_handler(IntegrityError)
async def erro_concorrencia(request, exc):
    return JSONResponse({"detail": "Este registro foi atualizado simultaneamente. Recarregue e tente novamente."}, status_code=409)


@app.exception_handler(SQLAlchemyError)
async def erro_banco(request, exc):
    return JSONResponse({"detail": "Banco temporariamente indisponível. Nenhuma alteração foi confirmada."}, status_code=503)


@app.get(PREFIX + "/health")
def health():
    return {"sistema": "Synapsi", "api": "1.0", "nucleo": "siap", "banco": "verificação exige autenticação"}


@app.post(PREFIX + "/login")
async def login(request: Request):
    if teste_aberto():
        # Visitantes de teste não recebem uma sessão que sobreviva ao fim da liberação.
        return JSONResponse({"autenticado": False, "teste_aberto": True})
    body = await dados(request, ["senha"], ["senha"])
    senha = body["senha"]
    if not isinstance(senha, str) or len(senha) > 512 or not hmac.compare_digest(senha.encode(), segredo()):
        raise HTTPException(401, "Senha inválida.")
    response = JSONResponse({"autenticado": True})
    response.set_cookie(COOKIE, novo_token(), max_age=TTL, secure=True, httponly=True, samesite="strict", path="/")
    return response


@app.post(PREFIX + "/logout")
def logout():
    response = JSONResponse({"autenticado": False})
    response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict", path="/")
    response.delete_cookie(COOKIE_KB, secure=True, httponly=True, samesite="strict", path="/")
    return response


@app.get(PREFIX + "/bootstrap")
def bootstrap():
    with transacao() as s:
        return {"sistema": "Synapsi", "teste_aberto": teste_aberto(), "revisao_banco": s.info["revisao_banco"], "persistencia": "PostgreSQL" if s.bind.dialect.name == "postgresql" else "SQLite de testes",
                "finalidades": [campos(f, "id nome descricao") for f in finalidades.listar_finalidades(s, True)],
                "faixas": av.FAIXAS_ETARIAS, "escolaridades": av.ESCOLARIDADES,
                "tipos_registro": av.TIPOS_REGISTRO, "modalidades": av.MODALIDADES,
                "categorias": catalogo.CATEGORIAS,
                "tipos_documento": [{"tipo": m.tipo, "titulo": m.titulo, "descricao": m.descricao} for m in [dc.MODELOS[t] for t in ("declaracao", "atestado", "relatorio", "relatorio_multiprofissional", "laudo", "parecer")]]}


@app.get(PREFIX + "/catalogo")
def catalogo_get():
    with transacao() as s:
        return serializar(catalogo.listar_catalogo(s))


@app.post(PREFIX + "/catalogo")
async def catalogo_post(request: Request):
    body = await dados(request, ["nome", "sigla", "categoria", "construto", "nome_versao"], ["nome", "categoria", "nome_versao"])
    version = body.pop("nome_versao")
    if not version.strip():
        raise HTTPException(422, "Informe a versão do instrumento.")
    with transacao() as s:
        instrument = catalogo.criar_instrumento(s, **body, versoes=[version])
        return {"id": instrument.id}


@app.post(PREFIX + "/catalogo/{id}/verificacoes")
async def verificacao_post(id: int, request: Request):
    body = await dados(request, ["status", "data_consulta", "fonte", "validade_dias", "condicoes",
        "abrange_todas_finalidades", "finalidades_ids", "arquivo_base64", "evidencia_nome", "evidencia_tipo"],
        ["status", "data_consulta", "fonte", "validade_dias", "abrange_todas_finalidades", "finalidades_ids"])
    body["data_consulta"] = date.fromisoformat(body["data_consulta"])
    encoded = body.pop("arquivo_base64", "")
    if encoded:
        try:
            body["evidencia"] = base64.b64decode(encoded, validate=True)
        except ValueError:
            raise HTTPException(422, "Arquivo de evidência inválido.")
        if len(body["evidencia"]) > 1000000:
            raise HTTPException(413, "A evidência deve ter até 1 MB nesta interface.")
    with transacao() as s:
        v = catalogo.registrar_verificacao(s, id, **body)
        return {"id": v.id, "status": v.status}


@app.get(PREFIX + "/avaliacoes")
def avaliacoes_get():
    with transacao() as s:
        return serializar([avaliacao_json(a) for a in av.listar_avaliacoes(s)])


@app.post(PREFIX + "/avaliacoes")
async def avaliacoes_post(request: Request):
    body = await dados(request, ["finalidade_id", "finalidade_livre", "faixa_etaria", "data_inicio", "idade", "escolaridade", "contexto", "demanda"],
                       ["faixa_etaria", "data_inicio"])
    body["data_inicio"] = date.fromisoformat(body["data_inicio"])
    with transacao() as s:
        livre = body.pop("finalidade_livre", "").strip()
        if bool(body.get("finalidade_id")) == bool(livre):
            raise HTTPException(422, "Selecione uma finalidade ou descreva outra.")
        if livre:
            body["finalidade_id"] = finalidades.obter_ou_criar_personalizada(s, livre).id
        # Serializa a geração sequencial do código entre instâncias HTTP e Streamlit.
        if s.bind.dialect.name == "postgresql":
            s.execute(text("LOCK TABLE avaliacoes IN SHARE ROW EXCLUSIVE MODE"))
        return serializar(avaliacao_json(av.criar_avaliacao(s, **body)))


@app.post(PREFIX + "/espacos")
async def espacos_post(request: Request):
    body = await dados(request, ["entrada", "finalidade_livre"], ["entrada"])
    with transacao() as s:
        if s.bind.dialect.name == "postgresql":
            s.execute(text("LOCK TABLE avaliacoes IN SHARE ROW EXCLUSIVE MODE"))
        return serializar(avaliacao_json(fluxo.criar_espaco(s, **body)))


@app.post(PREFIX + "/avaliacoes/{id}/status")
async def avaliacao_status(id: int, request: Request):
    body = await dados(request, ['status'], ['status'])
    with transacao() as s:
        return avaliacao_json(av.alterar_status(s, id, body['status']))


@app.get(PREFIX + "/avaliacoes/{id}")
def avaliacao_get(id: int):
    with transacao() as s:
        a = av._avaliacao(s, id, exigir_em_andamento=False)
        progress = fluxo.calcular(a.demanda, a.registros, [x.resultados for x in a.aplicacoes], [d.status for d in dc.listar_documentos(s, id)])
        from . import arquivos_avaliacao as arq
        anexos = arq.listar(s, id)
        pendencias = progress.pendencias if a.fluxo_entrada == "avaliacao" else []
        if a.fluxo_entrada in {"correcao", "correcao_documento"} and not (anexos or a.registros or a.aplicacoes):
            pendencias.append("Anexe um material ou registre o resultado da correção.")
        if a.fluxo_entrada in {"correcao_documento", "revisao_documento"} and not dc.listar_documentos(s, id):
            pendencias.append("Crie ou importe um documento para revisão.")
        return serializar({**avaliacao_json(a), "pendencias": pendencias,
            "anexos": [campos(x, "id categoria descricao tipo extensao tamanho sha256 aplicacao_id criado_em") for x in anexos],
            "registros": [campos(r, "id tipo data conteudo") for r in a.registros],
            "aplicacoes": [{**campos(ap, "id data_aplicacao modalidade"), "versao": ap.versao.rotulo,
                "resultados": [campos(r, "id medida escore_bruto escore_padrao percentil classificacao referencia") for r in ap.resultados]} for ap in a.aplicacoes],
            "opcoes": [asdict(v) for v in av.opcoes_de_versao(s, id)],
            "documentos": [documento_json(s, d) for d in dc.listar_documentos(s, id)]})


def decodificar_arquivo(body):
    from .arquivos_avaliacao import LIMITE
    try:
        content = base64.b64decode(body["arquivo_base64"], validate=True)
    except ValueError:
        raise HTTPException(422, "Arquivo inválido.")
    if not content or len(content) > LIMITE:
        raise HTTPException(413, "Use um arquivo de até 3 MB.")
    return content


@app.post(PREFIX + "/avaliacoes/{id}/anexos")
async def anexo_post(id: int, request: Request):
    from . import arquivos_avaliacao as arq
    body = await dados(request, ["nome_arquivo", "arquivo_base64", "categoria", "descricao", "aplicacao_id", "versao_id", "texto", "confirmo_sem_identificadores"],
                       ["nome_arquivo", "arquivo_base64", "categoria", "confirmo_sem_identificadores"])
    content = decodificar_arquivo(body)
    body.pop("arquivo_base64")
    with transacao() as s:
        a = arq.anexar(s, id, conteudo=content, **body)
        return {"id": a.id, "sha256": a.sha256, "tamanho": a.tamanho}


@app.get(PREFIX + "/anexos/{id}/arquivo")
def anexo_get(id: int):
    from . import arquivos_avaliacao as arq
    with transacao() as s:
        a = arq.carregar(s, id)
        content, mime, ext = a.conteudo, a.tipo, a.extensao
    return Response(content, media_type=mime, headers={"Content-Disposition": f'attachment; filename="Synapsi_anexo_{id}{ext}"',
                    "Content-Security-Policy": "default-src 'none'; sandbox"})


@app.post(PREFIX + "/documentos/importar/previa")
async def documento_previa(request: Request):
    from .arquivos_avaliacao import extrair_texto
    from pathlib import PurePath
    body = await dados(request, ["nome_arquivo", "arquivo_base64"], ["nome_arquivo", "arquivo_base64"])
    content = decodificar_arquivo(body)
    texto = extrair_texto(content, PurePath(body["nome_arquivo"]).suffix.lower())
    return {"texto": texto, "exige_transcricao": not bool(texto), "salvo": False,
            "aviso": "Revise o texto, substitua identificações por marcadores e confira a extração. PDF digitalizado pode exigir transcrição manual. A formatação original não é preservada."}


@app.post(PREFIX + "/avaliacoes/{id}/documentos/importar")
async def documento_importar(id: int, request: Request):
    from . import arquivos_avaliacao as arq
    body = await dados(request, ["tipo", "texto", "confirmo_sem_identificadores"], ["tipo", "texto", "confirmo_sem_identificadores"])
    with transacao() as s:
        return documento_json(s, arq.importar_documento(s, id, **body))


@app.post(PREFIX + "/avaliacoes/{id}/correcoes")
async def correcao_avulsa(id: int, request: Request):
    body = await dados(request, ["instrumento", "resultado", "referencia"], ["instrumento", "resultado", "referencia"])
    if any(not v.strip() or len(v) > 6000 for v in body.values()):
        raise HTTPException(422, "Informe instrumento, resultado e referência da correção.")
    texto = f'Registro de correção / resultado informado\nInstrumento: {body["instrumento"]}\nResultado: {body["resultado"]}\nReferência: {body["referencia"]}'
    with transacao() as s:
        r = av.adicionar_registro(s, id, tipo="Outro", data=catalogo.hoje(), conteudo=texto)
        catalogo.auditar(s, "registrar_correcao_avulsa", "registro_avaliacao", r.id, avaliacao_id=id)
        return {"id": r.id}


@app.post(PREFIX + "/avaliacoes/{id}/registros")
async def registros_post(id: int, request: Request):
    body = await dados(request, ["tipo", "data", "conteudo"], ["tipo", "data", "conteudo"])
    body["data"] = date.fromisoformat(body["data"])
    with transacao() as s:
        r = av.adicionar_registro(s, id, **body)
        return {"id": r.id}


@app.post(PREFIX + "/avaliacoes/{id}/aplicacoes")
async def aplicacoes_post(id: int, request: Request):
    body = await dados(request, ["versao_id", "data_aplicacao", "modalidade", "observacoes"], ["versao_id", "data_aplicacao", "modalidade"])
    body["data_aplicacao"] = date.fromisoformat(body["data_aplicacao"])
    with transacao() as s:
        return {"id": av.registrar_aplicacao(s, id, **body).id}


@app.post(PREFIX + "/aplicacoes/{id}/resultados")
async def resultados_post(id: int, request: Request):
    body = await dados(request, av._CAMPOS_RESULTADO, ["medida", "referencia"])
    with transacao() as s:
        return {"id": av.adicionar_resultado(s, id, **body).id}


@app.get(PREFIX + "/baterias")
def baterias_get():
    with transacao() as s:
        return [{**campos(b, "id nome descricao revisao"), "versoes_ids": [i.versao_id for i in b.itens],
                 "itens": [i.versao.rotulo for i in b.itens]} for b in baterias.listar(s)]


@app.post(PREFIX + "/baterias")
async def baterias_post(request: Request):
    body = await dados(request, ["nome", "descricao", "versoes_ids", "anterior_id"], ["nome", "versoes_ids"])
    with transacao() as s:
        b = baterias.salvar(s, **body)
        return {"id": b.id, "revisao": b.revisao}


@app.get(PREFIX + "/documentos")
def documentos_get():
    with transacao() as s:
        return [campos(d, "id codigo tipo status avaliacao_id") for d in dc.listar_documentos(s)]


@app.post(PREFIX + "/avaliacoes/{id}/documentos")
async def documentos_post(id: int, request: Request):
    body = await dados(request, ["tipo"], ["tipo"])
    if body["tipo"] not in dc.MODELOS:
        raise HTTPException(422, "Tipo de documento inválido.")
    with transacao() as s:
        return documento_json(s, dc.criar_documento(s, id, body["tipo"]))


@app.get(PREFIX + "/documentos/{id}")
def documento_get(id: int):
    with transacao() as s:
        return documento_json(s, dc._documento(s, id))


@app.post(PREFIX + "/documentos/{id}/secoes")
async def secoes_post(id: int, request: Request):
    body = await dados(request, ["secoes"], ["secoes"])
    if not isinstance(body["secoes"], dict):
        raise HTTPException(422, "Seções inválidas.")
    with transacao() as s:
        d = dc._documento(s, id)
        allowed = {sec.id for sec in d.secoes}
        content = {int(k): v for k, v in body["secoes"].items()}
        if set(content) - allowed or any(not isinstance(v, str) for v in content.values()):
            raise HTTPException(422, "Seção não pertence ao documento.")
        return documento_json(s, dc.salvar_secoes(s, id, content))


@app.post(PREFIX + "/documentos/{id}/revisar")
def revisar(id: int):
    with transacao() as s:
        return documento_json(s, dc.marcar_revisado(s, id))


@app.post(PREFIX + "/documentos/{id}/aprovar")
async def aprovar(id: int, request: Request):
    body = await dados(request, ["confirmo_revisao_e_autoria"], ["confirmo_revisao_e_autoria"])
    if body["confirmo_revisao_e_autoria"] is not True:
        raise HTTPException(422, "Confirme a revisão integral e autoria técnica.")
    with transacao() as s:
        return documento_json(s, dc.aprovar(s, id, confirmo_revisao_e_autoria=True))


@app.post(PREFIX + "/documentos/{id}/emitir")
def emitir(id: int):
    with transacao() as s:
        return documento_json(s, dc.emitir(s, id))


@app.post(PREFIX + "/documentos/{id}/exportar")
async def exportar(id: int, request: Request):
    body = await dados(request, ["formato", "aceite"], ["formato", "aceite"])
    if body["aceite"] is not True or body["formato"] not in {"docx", "pdf"}:
        raise HTTPException(422, "Confirme a responsabilidade profissional e o formato.")
    from .exportar_docx import documento_psicologico
    from .render import para_docx, para_pdf
    with transacao() as s:
        content, final = dc.conteudo_para_exportar(s, id)
    doc = documento_psicologico(content, final=final)
    # Identificação permanece como marcador para preenchimento no arquivo final.
    result = para_docx(doc) if body["formato"] == "docx" else para_pdf(doc)
    mime = "application/pdf" if body["formato"] == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return Response(result, media_type=mime, headers={"Content-Disposition": f'attachment; filename="Synapsi_documento_{id}.{body["formato"]}"'})


@app.get(PREFIX + "/perfil")
def perfil_get():
    with transacao() as s:
        return campos(dc.obter_perfil(s), "nome crp titulacao cidade_uf")


@app.post(PREFIX + "/perfil")
async def perfil_post(request: Request):
    body = await dados(request, ["nome", "crp", "titulacao", "cidade_uf"], ["nome", "crp"])
    with transacao() as s:
        return campos(dc.salvar_perfil(s, **body), "nome crp titulacao cidade_uf")


@app.get(PREFIX + "/auditoria")
def auditoria_get():
    with transacao() as s:
        return serializar([campos(r, "id acao entidade entidade_id quando") for r in catalogo.listar_auditoria(s, 100)])


@app.get(PREFIX + "/pesquisa")
def pesquisa_get():
    from . import pesquisa
    with transacao() as s:
        return serializar([campos(c, "id nome descricao n_linhas n_colunas criado_em") for c in pesquisa.listar(s)])


@app.post(PREFIX + "/pesquisa")
async def pesquisa_post(request: Request):
    from . import pesquisa
    body = await dados(request, ["nome", "nome_arquivo", "arquivo_base64"], ["nome", "nome_arquivo", "arquivo_base64"])
    if not body["nome_arquivo"].lower().endswith((".csv", ".xlsx")):
        raise HTTPException(422, "Importe um arquivo CSV ou XLSX.")
    try:
        content = base64.b64decode(body["arquivo_base64"], validate=True)
    except ValueError:
        raise HTTPException(422, "Arquivo inválido.")
    if len(content) > 1000000:
        raise HTTPException(413, "Use um arquivo de até 1 MB nesta interface.")
    with transacao() as s:
        c = pesquisa.importar(s, nome=body["nome"], conteudo=content, nome_arquivo=body["nome_arquivo"])
        return {"id": c.id, "linhas": c.n_linhas, "colunas": c.n_colunas}


@app.get(PREFIX + "/pesquisa/{id}")
def conjunto_get(id: int):
    from . import pesquisa, estatistica as es
    with transacao() as s:
        df = pesquisa.carregar(s, id)
        return {"id": id, "n": len(df), "colunas": es.colunas_numericas(df)}


@app.post(PREFIX + "/pesquisa/{id}/analisar")
async def analisar(id: int, request: Request):
    from . import pesquisa, estatistica as es
    body = await dados(request, ["metodo", "colunas", "n_fatores"], ["metodo", "colunas"])
    if body["metodo"] not in {"descritivas", "precisao", "afe"}:
        raise HTTPException(422, "Método inválido.")
    with transacao() as s:
        df = pesquisa.carregar(s, id)
    columns = body["colunas"]
    if any(c not in es.colunas_numericas(df) for c in columns) or len(df) > 10000:
        raise HTTPException(422, "Selecione colunas numéricas; limite de 10.000 linhas por análise web.")
    quality = es.qualidade_dados(df, columns)
    if body["metodo"] == "descritivas":
        result = es.descritivas(df, columns)
    elif body["metodo"] == "precisao":
        result = es.precisao(df, columns)
    else:
        if len(columns) > 20 or not 1 <= body.get("n_fatores", 1) < len(columns):
            raise HTTPException(422, "AFE web: até 20 colunas e menos fatores que colunas.")
        result = es.afe(df, columns, n_fatores=body.get("n_fatores", 1))
    return {"origem": "Calculado pelo núcleo Python siap.estatistica", "metodo": body["metodo"],
            "qualidade": serializar(quality), "resultado": serializar(result)}


@app.get(PREFIX + '/avaliacoes/{id}/dashboard')
def dashboard_get(id: int):
    from . import apoio_resultados as apoio
    with transacao() as s:
        return apoio.dashboard(s, id)


@app.post(PREFIX + '/avaliacoes/{id}/apoio/calcular')
async def apoio_calcular(id: int, request: Request):
    from . import apoio_resultados as apoio
    campos = ['metodo', 'respostas', 'instrumento', 'medida', 'referencia', 'gabarito', 'inversos', 'minimo', 'maximo']
    body = await dados(request, campos + ['salvar', 'confirmo'], campos[:5])
    gravar, confirmado = body.pop('salvar', False), body.pop('confirmo', False)
    with transacao() as s:
        av._avaliacao(s, id)
        resultado = apoio.calcular(s, **body)
        registro = apoio.salvar(s, id, resultado, confirmo=confirmado) if gravar else None
        return {'resultado': resultado, 'registro_id': registro.id if registro else None}


@app.post(PREFIX + '/avaliacoes/{id}/apoio/desenhos')
async def apoio_desenhos(id: int, request: Request):
    from . import apoio_resultados as apoio
    body = await dados(request, ['itens_desenho', 'limiar', 'salvar', 'confirmo'], ['itens_desenho'])
    itens = body.pop('itens_desenho')
    gravar, confirmado = body.pop('salvar', False), body.pop('confirmo', False)
    with transacao() as s:
        resultado = apoio.integrar_desenhos(s, id, itens=itens, **body)
        registro = apoio.salvar(s, id, resultado, confirmo=confirmado) if gravar else None
        return {'resultado': resultado, 'registro_id': registro.id if registro else None}


@app.post(PREFIX + '/avaliacoes/{id}/apoio/integracao')
async def apoio_integracao(id: int, request: Request):
    from . import apoio_resultados as apoio
    campos = ['demanda', 'hipotese', 'evidencias', 'divergencias', 'alternativas', 'limites', 'conduta', 'referencia']
    body = await dados(request, campos + ['confirmo', 'desenvolvimento'], campos + ['confirmo'])
    confirmado = body.pop('confirmo')
    with transacao() as s:
        resultado = apoio.integracao_profissional(s, id, **body)
        registro = apoio.salvar(s, id, resultado, confirmo=confirmado)
        return {'resultado': resultado, 'registro_id': registro.id}


def autenticar_acervo(request):
    """Audiência própria. A liberação de testes jamais libera o conteúdo privado."""
    token=request.cookies.get(COOKIE_KB,'')
    try:
        expires,nonce,signature=token.split('.')
        body=f'kb.{expires}.{nonce}'
        valid=len(nonce)==48 and int(time.time()) < int(expires) <= int(time.time())+TTL_KB+5
        valid=valid and hmac.compare_digest(signature,assinar(body))
    except (ValueError,TypeError):
        valid=False
    if not valid:
        raise HTTPException(401,'Entre na área privada do acervo para consultar as fontes.')


@app.post(PREFIX+'/conhecimento/entrar')
async def conhecimento_entrar(request: Request):
    body=await dados(request,['senha'],['senha'])
    if len(body['senha'])>512 or not hmac.compare_digest(body['senha'].encode(),segredo()):
        raise HTTPException(401,'Senha inválida para o acervo privado.')
    expires,nonce=int(time.time())+TTL_KB,secrets.token_hex(24)
    signature=assinar(f'kb.{expires}.{nonce}')
    response=JSONResponse({'acervo_autenticado':True})
    response.set_cookie(COOKIE_KB,f'{expires}.{nonce}.{signature}',max_age=TTL_KB,secure=True,httponly=True,samesite='strict',path='/')
    return response


@app.post(PREFIX+'/conhecimento/sair')
def conhecimento_sair():
    response=JSONResponse({'acervo_autenticado':False})
    response.delete_cookie(COOKIE_KB,secure=True,httponly=True,samesite='strict',path='/')
    return response


@app.get(PREFIX+'/conhecimento/status')
def conhecimento_status(request: Request):
    autenticar_acervo(request)
    from . import consultoria_acervo as ca, ia
    with transacao() as s:
        disponivel,motivo=ia.situacao(s)
    try:
        fichas=[f for r in ca.ler_fontes() if (f:=ca.ficha_valida(r))]
    except ValueError as exc:
        return {'motivo_acervo':str(exc),'conectado':False,'fichas_revisadas':0,'dominios':ca.DOMINIOS,
                'gerativo_disponivel':False,'motivo_ia':'Conecte primeiro o acervo privado.'}
    return {'conectado':True,'fichas_revisadas':len(fichas),'dominios':ca.DOMINIOS,
            'gerativo_disponivel':disponivel,'motivo_ia':motivo,
            'aviso':'Revisão editorial/metodológica não é homologação clínica; fontes pendentes e arquivos originais não são consultados.'}


@app.post(PREFIX+'/conhecimento/consultar')
async def conhecimento_consultar(request: Request):
    autenticar_acervo(request)
    from . import consultoria_acervo as ca
    body=await dados(request,['avaliacao_id','pergunta','dominio','modo','confirmo_sinteticos','autorizo_envio'],
                     ['avaliacao_id','pergunta','dominio','confirmo_sinteticos'])
    id=body.pop('avaliacao_id')
    with transacao() as s:
        return ca.consultar(s,id,**body)


@app.post(PREFIX+'/conhecimento/ia/configurar')
async def conhecimento_ia_configurar(request: Request):
    autenticar_acervo(request)
    from . import ia, segredos
    body=await dados(request,['chave_api','habilitar','confirmo_sinteticos','autorizo_envio'],['habilitar'])
    if type(body['habilitar']) is not bool:
        raise HTTPException(422,'Informe se deseja habilitar a síntese generativa.')
    with transacao() as s:
        if body['habilitar']:
            if body.get('confirmo_sinteticos') is not True or body.get('autorizo_envio') is not True:
                raise HTTPException(422,'Confirme os dados fictícios e o consentimento para uso da API externa.')
            chave=body.get('chave_api','').strip()
            if chave:
                if not 20 <= len(chave) <= 512:
                    raise HTTPException(422,'Confira a chave da API; ela não será exibida nem incluída nos registros.')
                ia.testar_chave(chave)
                segredos.salvar(s,segredos.CHAVE_ANTHROPIC,chave)
            if not ia.chave_api(s):
                raise HTTPException(422,'Configure uma chave válida da API do Claude para habilitar a síntese generativa.')
        ia.definir_consentimento(s,body['habilitar'])
    return {'habilitada':body['habilitar'],'chave_exibida':False}
