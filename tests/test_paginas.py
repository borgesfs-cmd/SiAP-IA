"""Teste de fumaça: todas as páginas abrem sem erro com banco novo."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent
PAGINAS = ["paginas/dashboard_cientifico.py", "paginas/inicio.py", "paginas/avaliacoes.py", "paginas/documentos.py", "paginas/biblioteca.py", "paginas/qualitativo.py", "paginas/consultor_ia.py", "paginas/chave_api.py", "paginas/paineis.py", "paginas/pesquisa.py", "paginas/catalogo.py", "paginas/baterias.py",
           "paginas/verificacao_satepsi.py", "paginas/finalidades.py", "paginas/auditoria_backup.py"]


@pytest.fixture(autouse=True)
def banco_isolado(monkeypatch, url_banco):
    monkeypatch.setenv("SIAP_AMBIENTE", "teste")
    monkeypatch.setenv("DATABASE_URL", url_banco)
    monkeypatch.chdir(RAIZ)


def autenticar(at):
    at.secrets["APP_PASSWORD"] = "segredo-teste"
    at.run()
    at.text_input[0].input("segredo-teste")
    at.button[0].click().run()


@pytest.mark.parametrize("pagina", PAGINAS)
def test_pagina_abre_pela_navegacao(pagina):
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=30)
    autenticar(at)
    at.switch_page(pagina).run()
    assert not at.exception, at.exception
    assert not any("Acesso bloqueado" in e.value for e in at.error)


def test_panorama_mostra_inventario_bloqueado():
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=30)
    autenticar(at)
    metricas = {m.label: m.value for m in at.metric}
    assert metricas["Testes no catálogo"] == "16"  # 15 testes, 16 versões
    assert metricas["Testes elegíveis"] == "0"


def test_senha_protege_quando_configurada():
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=30)
    at.secrets["APP_PASSWORD"] = "segredo"
    at.run()
    assert not at.metric  # nada exibido antes da senha
    at.text_input[0].input("errada")
    at.button[0].click().run()
    assert at.error and not at.metric
    at.text_input[0].input("segredo")
    at.button[0].click().run()
    assert at.metric


def test_url_invalida_mostra_erro_amigavel(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://...copiado do Neon...?sslmode=require")
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=30)
    autenticar(at)
    assert not at.exception
    assert "Banco de dados não configurado" in at.error[0].value


def test_producao_sem_senha_bloqueia(monkeypatch):
    monkeypatch.setenv("SIAP_AMBIENTE", "producao")
    monkeypatch.delenv("APP_PASSWORD", raising=False)
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=30)
    at.run()
    assert not at.metric
    assert any("APP_PASSWORD" in e.value for e in at.error)
