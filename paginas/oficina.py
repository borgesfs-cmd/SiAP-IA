"""Oficina educacional — planejamento de sessões exclusivamente fictícias."""
import os
import streamlit as st
from siap.ui import exigir_acesso
from siap.oficina import abrir_oficina, MODOS, ATIVIDADES
from sqlalchemy.exc import SQLAlchemyError

exigir_acesso()
st.title("Baterias e sessões")
st.caption("Oficina educacional · somente exercícios fictícios. Não realiza avaliações psicológicas.")
@st.cache_resource
def _abrir(url, exigir_remoto, caminho):
    return abrir_oficina(url=url, exigir_remoto=exigir_remoto, caminho=caminho)

url = os.environ.get("OFICINA_DATABASE_URL")
if not url:
    try:
        url = st.secrets.get("OFICINA_DATABASE_URL")
    except Exception:
        url = None
try:
    db = _abrir(url, os.environ.get("OFICINA_EXIGIR_REMOTO") == "1",
                os.environ.get("OFICINA_SQLITE_PATH", "data/oficina_educacional.db"))
except (ValueError, SQLAlchemyError, OSError):
    st.error("Não foi possível abrir o armazenamento educacional. Verifique a configuração.")
    st.stop()
st.caption("Armazenamento remoto configurado" if url else "Armazenamento local de desenvolvimento; a hospedagem pode apagar os dados.")
preferencia = st.session_state.get("oficina_modo", "Individual")
if st.session_state.pop("oficina_abrir_sessao", False):
    st.session_state["oficina_area"] = "Sessões"
area = st.radio("Área", ["Baterias", "Sessões"], horizontal=True, key="oficina_area", label_visibility="collapsed")
def rotulo(m):
    return f"{m['modo']} · {m['id'][:8]} · {len(m['atividades'])} atividades"

if area == "Baterias":
    with st.expander("＋ Criar bateria", expanded=True):
        with st.form("criar_bateria"):
            modo = st.radio("Modalidade", MODOS, index=MODOS.index(preferencia) if preferencia in MODOS else 0, horizontal=True)
            atividades = st.multiselect("Atividades em ordem de execução", ATIVIDADES)
            if st.form_submit_button("Criar bateria", type="primary"):
                try:
                    db.criar(modo, atividades)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.toast("Modelo educacional criado.")
                    st.rerun()
    modelos = db.modelos()
    if not modelos:
        st.info("Crie um modelo para organizar suas sessões fictícias.")
    for m in modelos:
        with st.container(border=True):
            st.subheader(rotulo(m))
            st.caption("Versão derivada" if m["anterior"] else "Versão inicial")
            st.write(" → ".join(m["atividades"]))
            if st.button("Duplicar", key="dup_"+m["id"]):
                db.duplicar(m["id"])
                st.rerun()
            with st.expander("Criar revisão"):
                with st.form("rev_"+m["id"]):
                    novo = st.multiselect("Sequência revisada", ATIVIDADES, default=m["atividades"])
                    if st.form_submit_button("Salvar nova versão"):
                        try:
                            db.criar(m["modo"], novo, m["id"])
                        except ValueError as exc:
                            st.error(str(exc))
                        else:
                            st.rerun()
if area == "Sessões":
    modalidade = st.radio("Modalidade da sessão", MODOS, index=MODOS.index(preferencia) if preferencia in MODOS else 0, horizontal=True, key="oficina_sessao_modo")
    modelos = [m for m in db.modelos() if m["modo"] == modalidade]
    if modelos:
        with st.expander("＋ Nova sessão fictícia", expanded=True):
            m = st.selectbox("Modelo", modelos, format_func=rotulo)
            quantidade = 1 if m["modo"] == "Individual" else st.number_input("Participantes fictícios", min_value=2, max_value=100, value=10, step=1)
            if st.button("Criar sessão", type="primary"):
                db.sessao(m["id"], int(quantidade))
                st.rerun()
    else:
        st.info("Crie uma bateria educacional para esta modalidade na área Baterias.")
    sessoes = [s for s in db.sessoes() if s["modo"] == modalidade]
    for s in sessoes:
        with st.container(border=True):
            st.subheader(f"{s['modo']} · {s['id'][:8]}")
            st.caption(f"{len(s['participantes'])} participantes fictícios")
            st.progress(len(s["concluidas"])/len(s["atividades"]))
            with st.form("sessao_"+s["id"]):
                concluidas = st.multiselect("Atividades concluídas", s["atividades"], default=s["concluidas"])
                if st.form_submit_button("Salvar andamento"):
                    db.progresso(s["id"], concluidas)
                    st.rerun()
