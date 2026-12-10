"""Coleções de referências do catálogo para pesquisa e organização, sem indicação de uso."""
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from . import avaliacoes as av
from .catalogo import ErroValidacao, auditar
from .models import BateriaPesquisa, ItemBateriaPesquisa, VersaoInstrumento


def listar(s):
    return list(s.scalars(select(BateriaPesquisa)
        .options(selectinload(BateriaPesquisa.itens)
                 .selectinload(ItemBateriaPesquisa.versao)
                 .selectinload(VersaoInstrumento.instrumento))
        .order_by(BateriaPesquisa.nome_chave, BateriaPesquisa.revisao.desc())))


def salvar(s, *, nome, descricao="", versoes_ids, anterior_id=None):
    nome, descricao = nome.strip(), descricao.strip()
    if not nome or len(nome) > 120 or len(descricao) > 4000:
        raise ErroValidacao("Informe um nome de até 120 caracteres e descrição de até 4000.")
    av.verificar_sem_identificadores(nome, descricao)
    ids = list(versoes_ids)
    if not ids or len(ids) != len(set(ids)):
        raise ErroValidacao("Selecione referências distintas.")
    if any(s.get(VersaoInstrumento, i) is None for i in ids):
        raise ErroValidacao("Versão de instrumento não encontrada.")
    chave = nome.casefold()
    ultima = s.scalar(select(func.max(BateriaPesquisa.revisao))
                      .where(BateriaPesquisa.nome_chave == chave)) or 0
    if anterior_id is None:
        if ultima:
            raise ErroValidacao("Já existe uma coleção com esse nome; crie uma revisão.")
    else:
        anterior = s.get(BateriaPesquisa, anterior_id)
        if anterior is None or anterior.nome_chave != chave or anterior.revisao != ultima:
            raise ErroValidacao("Selecione a revisão mais recente da mesma coleção.")
    b = BateriaPesquisa(nome=nome, nome_chave=chave, revisao=ultima + 1, descricao=descricao)
    s.add(b)
    s.flush()
    for ordem, vid in enumerate(ids, 1):
        s.add(ItemBateriaPesquisa(bateria_id=b.id, versao_id=vid, ordem=ordem))
    s.flush()
    auditar(s, "salvar_bateria_pesquisa", "bateria_pesquisa", b.id,
            revisao=b.revisao, quantidade=len(ids), anterior_id=anterior_id)
    return b
