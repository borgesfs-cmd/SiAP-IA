"""Área de trabalho: ações prioritárias e detalhes sob demanda."""
import streamlit as st
from siap import inicio
from siap.ui import exigir_acesso, transacao, rodape, data_br

exigir_acesso()
with transacao() as s:
    r = inicio.resumo(s)
st.title("Área de trabalho")
st.caption("Organização, continuidade e acesso rápido aos recursos.")
msg=st.session_state.pop("_mensagem_ok", None)
if msg:
    st.toast(msg)
a,b=st.columns(2)
with a:
    with st.container(border=True):
        st.subheader("Individual")
        st.caption("Planejar um exercício fictício individual.")
        if st.button("Nova sessão individual", type="primary", use_container_width=True):
            st.session_state["oficina_modo"]="Individual"
            st.session_state["oficina_abrir_sessao"]=True
            st.session_state.pop("oficina_sessao_modo", None)
            st.switch_page("paginas/oficina.py")
with b:
    with st.container(border=True):
        st.subheader("Coletiva")
        st.caption("Organizar participantes fictícios em grupo.")
        if st.button("Nova sessão coletiva", type="primary", use_container_width=True):
            st.session_state["oficina_modo"]="Coletiva"
            st.session_state["oficina_abrir_sessao"]=True
            st.session_state.pop("oficina_sessao_modo", None)
            st.switch_page("paginas/oficina.py")
if st.button("＋ Criar bateria educacional", use_container_width=True):
    st.session_state["oficina_area"]="Baterias"
    st.session_state.pop("oficina_abrir_sessao", None)
    st.switch_page("paginas/oficina.py")
st.divider()
st.subheader("Acesso aos módulos existentes")
c,d,e=st.columns(3)
c.page_link("paginas/avaliacoes.py", label="Avaliações")
d.page_link("paginas/documentos.py", label="Documentos")
e.page_link("paginas/biblioteca.py", label="Biblioteca")
m1,m2,m3=st.columns(3)
m1.metric("Avaliações em andamento",r.avaliacoes_andamento)
m2.metric("Documentos pendentes",r.documentos_pendentes)
m3.metric("Testes no catálogo",r.versoes_total)
with st.expander("Avisos e conformidade", expanded=bool(r.avisos)):
    st.metric("Testes elegíveis", r.versoes_elegiveis)
    for aviso in r.avisos:
        st.write(aviso.texto)
        st.page_link(aviso.pagina,label="Consultar")
    if not r.avisos:
        st.caption("Nenhum aviso registrado.")
with st.expander("Primeiros passos e atividade recente"):
    st.progress(r.progresso)
    for p in r.passos:
        st.write(p.titulo)
        if not p.feito:
            st.page_link(p.pagina,label="Abrir")
    for at in r.atividades:
        st.text(f"{at.texto} · {data_br(at.quando)}")
rodape()
