from sqlalchemy import select
import pytest
from siap import baterias, catalogo, backup
from siap.models import BateriaPesquisa


def referencias(s):
    a = catalogo.criar_instrumento(s, nome="Referência sintética A", categoria="Atenção")
    b = catalogo.criar_instrumento(s, nome="Referência sintética B", categoria="Atenção")
    return a.versoes[0].id, b.versoes[0].id


def test_colecoes_persistem_e_revisoes_preservam_historico(fabrica):
    with fabrica.begin() as s:
        a, b = referencias(s)
        primeira = baterias.salvar(s, nome="Pesquisa piloto", versoes_ids=[a, b])
        baterias.salvar(s, nome="Pesquisa piloto", anterior_id=primeira.id, versoes_ids=[b])
    with fabrica.begin() as s:
        registros = baterias.listar(s)
        assert [x.revisao for x in registros] == [2, 1]
        assert [i.versao_id for i in registros[1].itens] == [a, b]
        assert [i.versao_id for i in registros[0].itens] == [b]
        assert len(catalogo.exportar_backup(s, registrar=False)["baterias_pesquisa"]) == 2


def test_colecao_recusa_referencias_invalidas_e_duplicadas(fabrica):
    with fabrica.begin() as s:
        a, _ = referencias(s)
        for ids in ([], [a, a], [999999]):
            with pytest.raises(catalogo.ErroValidacao):
                baterias.salvar(s, nome="Piloto", versoes_ids=ids)
        assert not list(s.scalars(select(BateriaPesquisa)))


def test_revisao_antiga_e_nome_duplicado_sao_recusados(fabrica):
    with fabrica.begin() as s:
        a, _ = referencias(s)
        primeira = baterias.salvar(s, nome="Piloto", versoes_ids=[a])
        baterias.salvar(s, nome="Piloto", anterior_id=primeira.id, versoes_ids=[a])
        with pytest.raises(catalogo.ErroValidacao):
            baterias.salvar(s, nome="PILOTO", versoes_ids=[a])
        with pytest.raises(catalogo.ErroValidacao):
            baterias.salvar(s, nome="Piloto", anterior_id=primeira.id, versoes_ids=[a])


def test_backup_preserva_colecoes(fabrica):
    with fabrica.begin() as s:
        a, b = referencias(s)
        baterias.salvar(s, nome="Piloto", versoes_ids=[a, b])
        dados = catalogo.exportar_backup(s, registrar=False)
        backup.restaurar(s, dados)
    with fabrica.begin() as s:
        assert [i.versao_id for i in baterias.listar(s)[0].itens] == [a, b]
