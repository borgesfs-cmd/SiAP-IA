"""Central administrativa independente. Executar apenas em ambiente privado."""
import hmac
import os
import uuid
import streamlit as st
from sqlalchemy import text
from siap.acervo_privado import conectar, cadastrar, revisar, LIMITE, CATEGORIAS, DIREITOS

st.set_page_config(page_title="Synapsi Knowledge Core", layout="wide")
st.title("Synapsi Knowledge Core")
st.caption("Administração privada de referências científicas e normativas")
senha=os.environ.get("SYNAPSI_KB_ADMIN_PASSWORD","")
if len(senha)<16:
    st.error("Ambiente administrativo ainda não configurado.")
    st.stop()
if not st.session_state.get("kb_admin"):
    with st.form("login_kb"):
        entrada=st.text_input("Senha administrativa",type="password")
        entrar=st.form_submit_button("Entrar")
    if entrar and hmac.compare_digest(entrada.encode(),senha.encode()):
        st.session_state["kb_admin"]=True
        st.rerun()
    elif entrar:
        st.error("Acesso não autorizado.")
    st.stop()
if st.sidebar.button("Encerrar sessão"):
    st.session_state.clear()
    st.rerun()

@st.cache_resource
def engine():
    return conectar(escrita=True)

try:
    db=engine()
    with db.connect() as conn:
        if conn.execute(text("SELECT current_database()")).scalar_one()!="synapsi_knowledge":
            raise RuntimeError("Banco incorreto")
        rows=conn.execute(text("""SELECT id,titulo,autores,edicao,categoria,direitos,estado,criado_em
            FROM synapsi_kb.fontes ORDER BY criado_em DESC LIMIT 200""")).mappings().all()
except Exception:
    st.error("Conexão privada indisponível. Confira a configuração no servidor.")
    st.stop()

st.info("Somente materiais próprios, de domínio público ou expressamente autorizados. Manuais de testes: apenas referência bibliográfica, sem protocolos, itens ou chaves. Não incluir dados de casos.")
c1,c2,c3=st.columns(3)
c1.metric("Fontes listadas",len(rows))
c2.metric("Pendentes na lista",sum(r["estado"]=="pendente" for r in rows))
c3.metric("Revisadas na lista",sum(r["estado"]=="revisado" for r in rows))
tab1,tab2=st.tabs(["Cadastrar fonte","Fila de revisão"])
with tab1:
    with st.form("cadastro",clear_on_submit=True):
        titulo=st.text_input("Título",max_chars=300)
        autores=st.text_input("Autores",max_chars=500)
        edicao=st.text_input("Ano / edição",max_chars=100)
        categoria=st.selectbox("Categoria",sorted(CATEGORIAS))
        direitos=st.selectbox("Direitos de uso",["metadados","proprio","dominio_publico","licenca_autorizada"])
        url=st.text_input("Referência HTTPS",max_chars=2000)
        notas=st.text_area("Notas autorais (sem transcrever material protegido)",max_chars=20000)
        anexo=st.file_uploader("Anexo autorizado opcional (até 5 MB)",type=["pdf","docx","txt"])
        ok=st.checkbox("Confirmo autorização, procedência e ausência de dados pessoais ou material restrito.")
        enviar=st.form_submit_button("Cadastrar como pendente",type="primary")
    if enviar:
        try:
            if anexo and anexo.size>LIMITE:
                raise ValueError("Arquivo acima do limite.")
            arquivo=(anexo.name,anexo.getvalue()) if anexo else None
            with db.begin() as conn:
                cadastrar(conn,titulo=titulo,autores=autores,edicao=edicao,categoria=categoria,
                          direitos=direitos,url=url,notas=notas,arquivo=arquivo,autorizacao=ok)
            st.success("Fonte cadastrada como pendente.")
            st.rerun()
        except (ValueError,UnicodeError):
            st.error("Confira metadados, direitos e formato. Cadastro não concluído.")
        except Exception:
            st.error("Cadastro não concluído. Consulte o administrador.")
with tab2:
    st.caption("Últimas 200 fontes. Revisão humana não equivale a certificação.")
    st.dataframe([dict(r) for r in rows],hide_index=True)
    pending={str(r["id"]):r["titulo"] for r in rows if r["estado"]=="pendente"}
    if pending:
        with st.form("revisao"):
            fid=st.selectbox("Fonte pendente",list(pending),format_func=pending.get)
            ok=st.checkbox("Conferi procedência, direitos de uso, edição e notas autorais. Autorizo a referência revisada.")
            enviar=st.form_submit_button("Registrar revisão",type="primary")
        if enviar:
            try:
                with db.begin() as conn:
                    revisar(conn,uuid.UUID(fid),ok)
                st.rerun()
            except Exception:
                st.error("Revisão não registrada. Confira a seleção e confirmação.")
    else:
        st.info("Nenhuma fonte pendente.")
