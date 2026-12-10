"""Regressões de segurança: dados exclusivamente sintéticos."""

from types import SimpleNamespace

import pandas as pd
import pytest

from siap import backup, catalogo, estatistica, finalidades, ui


@pytest.mark.parametrize("senha", [None, "", "   ", 123])
def test_acesso_bloqueado_sem_configuracao(monkeypatch, senha):
    class AcessoBloqueado(Exception):
        pass

    def parar():
        raise AcessoBloqueado()

    estado = {"_autenticado": True}
    erros = []
    monkeypatch.setattr(ui, "_segredo", lambda chave: senha)
    monkeypatch.setattr(ui, "st", SimpleNamespace(
        session_state=estado, error=erros.append, stop=parar,
    ))
    with pytest.raises(AcessoBloqueado):
        ui.exigir_acesso()
    assert "_autenticado" not in estado
    assert erros


def test_importacao_verifica_linhas_alem_da_500():
    df = pd.DataFrame({"observacao": ["texto sintetico"] * 500 + ["teste@example.invalid"]})
    with pytest.raises(catalogo.ErroValidacao):
        estatistica.verificar_anonimizacao(df)


def test_importacao_verifica_identificador_numerico():
    df = pd.DataFrame({"variavel": [12345678909]})
    with pytest.raises(catalogo.ErroValidacao):
        estatistica.verificar_anonimizacao(df)


def test_importacao_aceita_base_sintetica_sem_identificadores():
    df = pd.DataFrame({"codigo": ["P1", "P2"], "item1": [1, 2]})
    estatistica.verificar_anonimizacao(df)


def test_backup_incompleto_nao_substitui_banco(fabrica):
    with fabrica.begin() as s:
        finalidades.carregar_finalidades_padrao(s)
        antes = catalogo.exportar_backup(s, registrar=False)
        incompleto = dict(antes)
        incompleto.pop("avaliacoes")
        with pytest.raises(catalogo.ErroValidacao, match="avaliacoes"):
            backup.restaurar(s, incompleto)
        depois = catalogo.exportar_backup(s, registrar=False)
        assert depois["finalidades"] == antes["finalidades"]


def test_backup_recusa_registro_sem_campos_antes_de_apagar(fabrica):
    with fabrica.begin() as s:
        finalidades.carregar_finalidades_padrao(s)
        antes = catalogo.exportar_backup(s, registrar=False)
        incompleto = dict(antes)
        incompleto["finalidades"] = [{"id": 1}]
        with pytest.raises(catalogo.ErroValidacao, match="Registro incompleto"):
            backup.restaurar(s, incompleto)
        assert catalogo.exportar_backup(s, registrar=False)["finalidades"] == antes["finalidades"]
