"""Executar somente em ambiente privado com autenticação externa e TLS.
Não publicar na demonstração Vercel. Não enviar dados a modelos externos.
"""
import hmac
import os
import streamlit as st
from siap.acervo_privado import conectar
from siap.knowledge_core import recuperar

st.set_page_config(page_title="Synapsi — Knowledge Core privado",layout="wide")
st.title("Knowledge Core privado")
st.caption("Recuperação lexical de metadados e notas autorais revisadas")
senha=os.environ.get("SYNAPSI_KB_READER_PASSWORD","")
if len(senha)<16:
    st.error("Ambiente privado não configurado.")
    st.stop()
if not st.session_state.get("kb_reader"):
    with st.form("reader_login"):
        entrada=st.text_input("Senha",type="password")
        entrar=st.form_submit_button("Entrar")
    if entrar and hmac.compare_digest(entrada.encode(),senha.encode()):
        st.session_state["kb_reader"]=True
        st.rerun()
    elif entrar:
        st.error("Acesso não autorizado.")
    st.stop()
if st.sidebar.button("Encerrar sessão"):
    st.session_state.clear()
    st.rerun()
st.info("Não inserir dados de casos. Recuperação lexical, não geração de respostas. Anexos originais não são consultados.")
@st.cache_resource
def engine():
    return conectar(escrita=False)
with st.form("consulta"):
    q=st.text_input("Termos metodológicos",max_chars=200)
    n=st.selectbox("Limite de resultados",[3,5,10],index=1)
    buscar=st.form_submit_button("Consultar referências")
if buscar:
    try:
        with engine().connect() as conn:
            rows=recuperar(conn,q,n)
        st.metric("Referências recuperadas",len(rows))
        if not rows:
            st.warning("Nenhuma referência revisada corresponde à consulta. Não há evidência recuperada.")
        for r in rows:
            with st.expander(r["titulo"]):
                st.text(r["autores"]+" · "+r["edicao"])
                st.text("ID: "+r["id"]+" · Revisão: "+r["revisado_em"])
                st.text("Categoria: "+r["categoria"]+" · Relevância lexical: "+str(round(r["relevancia"],4)))
                st.text(r["nota"] or "Sem nota autoral.")
                st.text(r["url"])
        st.caption("Relevância lexical não mede qualidade científica. Revisão não equivale a homologação.")
    except Exception:
        st.error("Consulta indisponível ou inválida. Nenhuma referência foi inventada.")
