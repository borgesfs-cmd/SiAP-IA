"""Regression tests for the isolated educational workflow."""
import pytest
from siap.oficina import Oficina, ATIVIDADES

@pytest.fixture
def db(tmp_path):
    return Oficina(str(tmp_path / "oficina.db"))

def test_persistence(db):
    m=db.criar("Individual", [ATIVIDADES[0]])
    assert Oficina(db.caminho).modelos()[0] == m

def test_version(db):
    m=db.criar("Individual", [ATIVIDADES[0]])
    n=db.duplicar(m["id"])
    assert n["id"] != m["id"] and n["anterior"] == m["id"]
    assert len(db.modelos()) == 2

def test_revision_snapshot(db):
    m=db.criar("Individual", [ATIVIDADES[0]])
    s=db.sessao(m["id"],1)
    db.criar("Individual", [ATIVIDADES[1]], m["id"])
    assert db.sessoes()[0] == s

@pytest.mark.parametrize("modo,atividades", [("inválido",[ATIVIDADES[0]]),("Individual",[]),("Individual",["inválido"]),("Individual",[ATIVIDADES[0]]*2)])
def test_invalid_model(db,modo,atividades):
    with pytest.raises(ValueError):
        db.criar(modo,atividades)

@pytest.mark.parametrize("modo,n", [("Individual",2),("Coletiva",1),("Coletiva",101),("Coletiva",True)])
def test_invalid_count(db,modo,n):
    m=db.criar(modo,[ATIVIDADES[0]])
    with pytest.raises(ValueError):
        db.sessao(m["id"],n)

def test_group_progress(db):
    m=db.criar("Coletiva",list(ATIVIDADES))
    s=db.sessao(m["id"],3)
    assert s["participantes"] == ["SIM-001","SIM-002","SIM-003"]
    db.progresso(s["id"],[ATIVIDADES[0]])
    assert Oficina(db.caminho).sessoes()[0]["concluidas"] == [ATIVIDADES[0]]
    with pytest.raises(ValueError):
        db.progresso(s["id"],["inválido"])

def test_missing_model(db):
    with pytest.raises(ValueError):
        db.sessao("missing",1)
