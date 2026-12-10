"""Acervo de fontes gerais e notas autorais. Sem dados de casos ou decisões clínicas."""
from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

CATEGORIAS = {"norma", "bibliografia", "manual_referencia", "metodologia", "material_proprio"}
DIREITOS = {"metadados", "proprio", "dominio_publico", "licenca_autorizada"}
LIMITE = 5 * 1024 * 1024
EXTENSOES = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".txt": "text/plain"}


def conectar(escrita: bool = False):
    """Falha fechada: não usa DATABASE_URL operacional nem fallback local."""
    chave = "SYNAPSI_KB_ADMIN_URL" if escrita else "SYNAPSI_KB_READ_URL"
    url = os.environ.get(chave, "")
    if not url:
        raise RuntimeError(f"Configure {chave} no ambiente privado.")
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    try:
        parsed = make_url(url)
        if parsed.drivername != "postgresql+psycopg" or not parsed.host or parsed.query.get("sslmode") != "verify-full":
            raise ValueError()
    except Exception:
        raise RuntimeError("Conexão PostgreSQL privada com TLS verify-full obrigatória.") from None
    # O libpq distribuído em wheels pode não localizar o repositório de CAs do host.
    # Mantém verify-full e usa uma cadeia explícita para as CAs públicas.
    connect_args = {}
    if parsed.query.get("sslrootcert") in {None, "system"}:
        import certifi
        connect_args["sslrootcert"] = certifi.where()
    return create_engine(url, pool_pre_ping=True, hide_parameters=True, connect_args=connect_args)


def validar(titulo, categoria, direitos, notas="", url="", arquivo=None, autorizacao=False):
    if not titulo.strip() or len(titulo) > 300 or categoria not in CATEGORIAS or direitos not in DIREITOS:
        raise ValueError("Metadados inválidos.")
    if len(notas) > 20000:
        raise ValueError("Notas autorais acima do limite.")
    if url and (urlsplit(url).scheme != "https" or not urlsplit(url).hostname or urlsplit(url).username):
        raise ValueError("Informe uma URL HTTPS válida, sem credenciais.")
    if not autorizacao:
        raise ValueError("Confirme direitos de uso e ausência de dados pessoais ou conteúdo restrito.")
    if arquivo is not None:
        if direitos == "metadados" or categoria == "manual_referencia":
            raise ValueError("Manuais de testes e fontes sem autorização: apenas referência bibliográfica.")
        ext = Path(arquivo[0]).suffix.lower()
        dados = arquivo[1]
        if ext not in EXTENSOES or not 0 < len(dados) <= LIMITE:
            raise ValueError("Anexo inválido ou acima de 5 MB.")
        if ext == ".pdf" and not dados.startswith(b"%PDF-"):
            raise ValueError("Assinatura de PDF incompatível.")
        if ext == ".docx" and not dados.startswith(b"PK\x03\x04"):
            raise ValueError("Contêiner DOCX incompatível.")
        if ext == ".txt":
            dados.decode("utf-8", errors="strict")
    return True


def cadastrar(conn, *, titulo, autores="", edicao="", categoria, direitos, notas="", url="", arquivo=None, autorizacao=False):
    validar(titulo, categoria, direitos, notas, url, arquivo, autorizacao)
    fid = uuid.uuid4()
    conn.execute(text("""INSERT INTO synapsi_kb.fontes
        (id,titulo,autores,edicao,categoria,direitos,notas,url)
        VALUES (:id,:titulo,:autores,:edicao,:categoria,:direitos,:notas,:url)"""),
        dict(id=fid,titulo=titulo.strip(),autores=autores,edicao=edicao,categoria=categoria,direitos=direitos,notas=notas,url=url))
    if arquivo:
        nome, dados = arquivo
        conn.execute(text("""INSERT INTO synapsi_kb.anexos
            (fonte_id,nome,tipo,sha256,conteudo) VALUES (:id,:nome,:tipo,:hash,:dados)"""),
            dict(id=fid,nome=Path(nome).name,tipo=EXTENSOES[Path(nome).suffix.lower()],hash=hashlib.sha256(dados).hexdigest(),dados=dados))
    conn.execute(text("INSERT INTO synapsi_kb.eventos (id,fonte_id,acao) VALUES (:id,:f,'cadastro')"),dict(id=uuid.uuid4(),f=fid))
    return fid


def revisar(conn, fonte_id, confirmado=False):
    if not confirmado:
        raise ValueError("Confirme conferência de procedência, direitos e notas autorais.")
    r=conn.execute(text("UPDATE synapsi_kb.fontes SET estado='revisado',revisado_em=now() WHERE id=:f AND estado='pendente'"),dict(f=fonte_id))
    if r.rowcount != 1:
        raise ValueError("Fonte não está pendente.")
    conn.execute(text("INSERT INTO synapsi_kb.eventos (id,fonte_id,acao) VALUES (:id,:f,'revisao')"),dict(id=uuid.uuid4(),f=fonte_id))


def buscar(conn, termo, limite=5):
    """Busca lexical local de referências revisadas, não execução de instruções nem RAG generativo."""
    termo=termo.strip()
    if len(termo)<2 or len(termo)>200 or not 1 <= limite <= 20:
        raise ValueError("Consulta inválida.")
    return conn.execute(text("""SELECT id,titulo,autores,edicao,categoria,url,notas,revisado_em
        FROM synapsi_kb.referencias_revisadas
        WHERE strpos(lower(titulo || ' ' || autores || ' ' || notas),lower(:q))>0
        ORDER BY revisado_em DESC, id LIMIT :n"""),dict(q=termo,n=limite)).mappings().all()
