"""Biblioteca de coleções de pesquisa e versões salvas."""
import streamlit as st
from sqlalchemy import select
from siap import baterias, catalogo
from siap.models import VersaoInstrumento
from siap.ui import iniciar_pagina, transacao, executar, rodape

iniciar_pagina("Baterias", "Organize referências do catálogo em coleções de pesquisa reutilizáveis.", "📚",
    ["Crie uma coleção.", "Consulte as revisões salvas.", "Para alterar, crie uma nova revisão."])
st.info("Coleções bibliográficas para pesquisa e organização do acervo. Não autorizam aplicação, não selecionam instrumentos para casos e não substituem a verificação de conformidade.")
with transacao() as s:
    salvas = [(b.id, b.nome, b.revisao, b.descricao,
               [(i.versao_id, i.versao.rotulo) for i in b.itens]) for b in baterias.listar(s)]
    opcoes = {v.id: v.rotulo for v in s.scalars(select(VersaoInstrumento).order_by(VersaoInstrumento.id))}
nova, biblioteca = st.tabs(["Nova bateria", "Baterias salvas"])
with nova:
    with st.form("nova_bateria"):
        nome = st.text_input("Nome", max_chars=120)
        descricao = st.text_area("Descrição de pesquisa", max_chars=4000)
        ids = st.multiselect("Referências do catálogo", list(opcoes), format_func=opcoes.get)
        if st.form_submit_button("Salvar coleção", type="primary"):
            executar(lambda s: baterias.salvar(s, nome=nome, descricao=descricao, versoes_ids=ids), "Coleção salva.")
with biblioteca:
    if not salvas:
        st.caption("Nenhuma coleção cadastrada.")
    ultimas = {}
    for bid, nome, rev, descricao, itens in salvas:
        ultimas.setdefault(nome.casefold(), rev)
        with st.expander(f"{nome} — revisão {rev}", expanded=False):
            st.write(descricao or "Sem descrição.")
            for ordem, (_, rotulo) in enumerate(itens, 1):
                st.write(f"{ordem}. {rotulo}")
            if rev == ultimas[nome.casefold()]:
                with st.form(f"revisar_{bid}"):
                    nova_descricao = st.text_area("Descrição", descricao, max_chars=4000)
                    novos_ids = st.multiselect("Referências", list(opcoes), default=[i for i, _ in itens], format_func=opcoes.get)
                    if st.form_submit_button("Salvar nova revisão"):
                        executar(lambda s: baterias.salvar(s, nome=nome, descricao=nova_descricao,
                            versoes_ids=novos_ids, anterior_id=bid), "Nova revisão salva; histórico preservado.")
rodape()
