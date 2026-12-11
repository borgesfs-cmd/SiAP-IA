"""As migrações Alembic devem produzir exatamente o esquema dos modelos."""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from siap.db import criar_engine, migrar
from siap.models import Base


def test_migracoes_correspondem_aos_modelos(url_banco):
    engine = criar_engine(url_banco)
    with engine.connect() as conexao:
        diferencas = compare_metadata(MigrationContext.configure(conexao), Base.metadata)
    engine.dispose()
    assert diferencas == []


def test_migrar_e_idempotente(url_banco):
    engine = criar_engine(url_banco)
    migrar(engine)
    assert "alembic_version" in inspect(engine).get_table_names()
    engine.dispose()


import pytest
from siap.db import database_url, ConfiguracaoBancoInvalida


@pytest.mark.parametrize("url", ["", "sqlite:///data/siap.db", "postgresql://user:pass@example.org/db"])
def test_producao_exige_postgresql_tls(monkeypatch, url):
    monkeypatch.setenv("SIAP_AMBIENTE", "producao")
    monkeypatch.setenv("DATABASE_URL", url)
    with pytest.raises(ConfiguracaoBancoInvalida):
        database_url()


def test_producao_aceita_postgresql_tls(monkeypatch):
    monkeypatch.setenv("SIAP_AMBIENTE", "producao")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@example.org/db?sslmode=require")
    assert database_url().startswith("postgresql+psycopg://")


def test_tipos_documentais_cabem_no_campo_persistido():
    from siap.documentos import MODELOS
    from siap.models import DocumentoPsicologico
    tamanho=DocumentoPsicologico.__table__.c.tipo.type.length
    assert all(len(tipo)<=tamanho for tipo in MODELOS)
    assert len('relatorio_multiprofissional')<=tamanho
