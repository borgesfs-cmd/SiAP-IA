"""Functional tests with isolated synthetic educational data."""
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from siap.oficina import Oficina, ATIVIDADES

RAIZ = Path(__file__).resolve().parent.parent

@pytest.fixture
def ambiente(monkeypatch, tmp_path):
    caminho = str(tmp_path / "oficina.db")
    monkeypatch.setenv("OFICINA_SQLITE_PATH", caminho)
    monkeypatch.delenv("OFICINA_DATABASE_URL", raising=False)
    monkeypatch.delenv("OFICINA_EXIGIR_REMOTO", raising=False)
    monkeypatch.chdir(RAIZ)
    monkeypatch.setenv("APP_PASSWORD", "segredo-teste")
    return caminho

def abrir(at):
    at.run()
    at.text_input[0].input("segredo-teste")
    at.button[0].click().run()
    return at

def botao(at, label):
    return next(x for x in at.button if x.label == label)

def test_criar_bateria_interface(ambiente):
    at = abrir(AppTest.from_file(str(RAIZ / "paginas/oficina.py")))
    assert not at.exception
    next(x for x in at.multiselect if x.label == "Atividades em ordem de execução").set_value([ATIVIDADES[0]])
    botao(at, "Criar bateria").click().run()
    assert not at.exception
    assert len(Oficina(ambiente).modelos()) == 1

@pytest.mark.parametrize("modo,n",[("Individual",1),("Coletiva",4)])
def test_sessao_e_andamento(ambiente,modo,n):
    db = Oficina(ambiente)
    db.criar(modo,list(ATIVIDADES))
    at = AppTest.from_file(str(RAIZ / "paginas/oficina.py"))
    at.session_state["oficina_modo"] = modo
    at.session_state["oficina_abrir_sessao"] = True
    abrir(at)
    assert not at.exception
    if modo == "Coletiva":
        next(x for x in at.number_input if x.label == "Participantes fictícios").set_value(n).run()
    botao(at,"Criar sessão").click().run()
    assert not at.exception
    assert len(db.sessoes()) == 1
    assert len(db.sessoes()[0]["participantes"]) == n
    next(x for x in at.multiselect if x.label == "Atividades concluídas").set_value([ATIVIDADES[0]])
    botao(at,"Salvar andamento").click().run()
    assert not at.exception
    assert db.sessoes()[0]["concluidas"] == [ATIVIDADES[0]]

def test_bloqueio_sem_configuracao_remota(ambiente,monkeypatch):
    monkeypatch.setenv("OFICINA_EXIGIR_REMOTO","1")
    at = abrir(AppTest.from_file(str(RAIZ / "paginas/oficina.py")))
    assert not at.exception
    assert at.error
    assert not Path(ambiente).exists()
