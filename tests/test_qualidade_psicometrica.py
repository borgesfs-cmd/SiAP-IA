"""Regressões de qualidade psicométrica com dados exclusivamente sintéticos."""
import numpy as np
import pandas as pd
import pytest
from types import SimpleNamespace
from siap import estatistica as es, catalogo


def test_qualidade_distingue_ausencia_invalido_infinito():
    df = pd.DataFrame({"x": [1, None, "inválido", np.inf, 1]})
    q = es.qualidade_dados(df, ["x"]).iloc[0]
    assert (q["Ausentes"], q["Não numéricos"], q["Infinitos"], q["N válido"]) == (1, 1, 1, 2)
    assert q["Sem variabilidade"]
    assert df.iloc[2, 0] == "inválido"


@pytest.mark.parametrize("valor", [np.inf, -np.inf, "inválido"])
def test_itens_recusam_valores_invalidos(valor):
    df = pd.DataFrame({"a": [1, 2, 3, valor], "b": [1, 3, 2, 4]})
    with pytest.raises(catalogo.ErroValidacao):
        es.precisao(df, ["a", "b"])


def test_itens_repetidos_recusados():
    df = pd.DataFrame({"a": [1, 2, 3, 4], "b": [1, 3, 2, 4]})
    with pytest.raises(catalogo.ErroValidacao, match="distintos"):
        es.precisao(df, ["a", "a"])


def test_total_constante_nao_gera_alfa():
    df = pd.DataFrame({"a": [1, 2, 3, 4], "b": [4, 3, 2, 1]})
    with pytest.raises(catalogo.ErroValidacao, match="Escore total"):
        es.precisao(df, ["a", "b"])


def test_afc_recusa_covariancia_singular():
    df = pd.DataFrame({"a": [1, 2, 3, 4, 5], "b": [2, 4, 6, 8, 10], "c": [1, 3, 2, 4, 5]})
    with pytest.raises(catalogo.ErroValidacao, match="singular"):
        es.afc(df, {"F1": ["a", "b", "c"]})


def test_afc_nao_publica_estimativa_sem_convergencia(monkeypatch):
    import scipy.optimize
    monkeypatch.setattr(scipy.optimize, "minimize", lambda *a, **kw: SimpleNamespace(success=False))
    df = pd.DataFrame(np.random.default_rng(7).normal(size=(100, 4)), columns=list("abcd"))
    with pytest.raises(catalogo.ErroValidacao, match="não convergiu"):
        es.afc(df, {"F1": list("abcd")})


def test_descritivas_nao_contam_infinito_como_valor_valido():
    df = pd.DataFrame({"a": [1, np.inf, 3]})
    r = es.descritivas(df, ["a"]).iloc[0]
    assert r["N válido"] == 2
    assert r["Média"] == 2
