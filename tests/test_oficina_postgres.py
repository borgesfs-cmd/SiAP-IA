"""Integration tests against a disposable CI PostgreSQL database."""
import os
import pytest
from sqlalchemy.engine import make_url
from sqlalchemy import text
from siap.oficina import abrir_oficina, Oficina, ATIVIDADES

def test_local_backend(tmp_path):
    db = abrir_oficina(caminho=str(tmp_path / "test.db"))
    assert isinstance(db, Oficina)

def test_required_remote_refuses_fallback(tmp_path):
    p = tmp_path / "no.db"
    with pytest.raises(ValueError):
        abrir_oficina(caminho=str(p), exigir_remoto=True)
    assert not p.exists()

def test_invalid_remote_refuses_fallback(tmp_path):
    p = tmp_path / "no.db"
    with pytest.raises(ValueError):
        abrir_oficina(url="sqlite:///not_allowed.db", caminho=str(p))
    assert not p.exists()

def test_remote_connection_failure_refuses_fallback(monkeypatch,tmp_path):
    import siap.oficina as modulo
    def fail(url):
        raise RuntimeError("connection failed")
    monkeypatch.setattr(modulo,"OficinaPostgres",fail)
    p = tmp_path / "no.db"
    with pytest.raises(RuntimeError):
        abrir_oficina(url="postgresql://localhost/test",caminho=str(p))
    assert not p.exists()

def test_postgres_roundtrip():
    url = os.environ.get("OFICINA_CI_TEST_URL")
    if not url:
        pytest.skip("Disposable PostgreSQL service unavailable")
    parsed = make_url(url)
    assert parsed.host in ("localhost","127.0.0.1")
    assert parsed.database == "oficina_ci"
    first = abrir_oficina(url=url, exigir_remoto=True)
    try:
        m = first.criar("Coletiva", list(ATIVIDADES))
        revision = first.duplicar(m["id"])
        s = first.sessao(m["id"], 4)
        first.progresso(s["id"], [ATIVIDADES[0]])
        second = abrir_oficina(url=url, exigir_remoto=True)
        try:
            assert next(x for x in second.modelos() if x["id"] == revision["id"])["anterior"] == m["id"]
            restored = next(x for x in second.sessoes() if x["id"] == s["id"])
            assert restored["participantes"] == ["SIM-001","SIM-002","SIM-003","SIM-004"]
            assert restored["concluidas"] == [ATIVIDADES[0]]
            with pytest.raises(ValueError):
                second.progresso(s["id"], ["invalid"])
        finally:
            second.engine.dispose()
    finally:
        first.engine.dispose()
