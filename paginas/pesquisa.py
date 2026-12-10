"""Estatística de pesquisa: dados anonimizados, descritivas, precisão (TCT), AFE e TRI."""

import altair as alt
import pandas as pd
import streamlit as st

from siap import estatistica as es
from siap import pesquisa as pq
from siap import relatorio_pesquisa, render
from siap.ui import data_br, executar, iniciar_pagina, rodape, transacao

COR_1, COR_2 = "#2a78d6", "#eb6834"  # paleta de referência, slots 1 e 2

iniciar_pagina("Psicometria e estatística", "Análises psicométricas para estudos com dados anonimizados.", "📐", ["Importe um arquivo CSV/Excel (uma linha por participante, sem nomes) ou crie o **exemplo simulado**.", "Explore os dados em **Descritivas**.", "Em **Precisão**, selecione os itens de uma escala e calcule alfa e ômega.", "Em **AFE**, veja quantos fatores reter e as cargas.", "Em **AFC**, teste se a estrutura teórica se ajusta aos dados em amostra independente sempre que possível.", "Em **TRI**, estime os parâmetros dos itens."])


def baixar(df: pd.DataFrame, nome: str, chave: str):
    st.download_button("Baixar tabela (CSV)", df.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                       file_name=f"{nome}.csv", mime="text/csv", key=chave)


def mostrar_alertas(alertas):
    for a in alertas:
        st.warning(a)


# -------------------------------------------------------------- conjuntos
with transacao() as s:
    conjuntos = [(c.id, c.nome, c.descricao, c.n_linhas, c.n_colunas, c.criado_em, c.arquivo_original)
                 for c in pq.listar(s)]

with st.expander("📥 Importar conjunto de dados", expanded=not conjuntos):
    st.markdown(
        "- Arquivo **.csv** (vírgula ou ponto e vírgula) ou **.xlsx**, até 5 MB, com cabeçalho na primeira linha.\n"
        "- **Sem nomes, CPF, e-mail, telefone, endereço ou data de nascimento**: o sistema recusa colunas e valores "
        "com esses padrões.\n"
        "- Itens invertidos devem ser recodificados antes da importação."
    )
    with st.form("importar", clear_on_submit=True):
        c1, c2 = st.columns(2)
        nome = c1.text_input("Nome do conjunto *", placeholder="ex.: Estudo piloto escala X — 2026")
        descricao = c2.text_input("Descrição")
        arquivo = st.file_uploader("Arquivo", type=["csv", "txt", "xlsx"])
        if st.form_submit_button("Importar", type="primary"):
            if arquivo is None:
                st.error("Escolha um arquivo.")
            else:
                executar(lambda s: pq.importar(s, nome=nome, conteudo=arquivo.getvalue(), nome_arquivo=arquivo.name,
                                               descricao=descricao), "Conjunto importado.",
                         ao_concluir=lambda c: st.session_state.__setitem__("pq_sel", c.id))
    if st.button("Criar conjunto de exemplo (dados simulados)"):
        executar(pq.criar_exemplo, "Conjunto de exemplo criado.",
                 ao_concluir=lambda c: st.session_state.__setitem__("pq_sel", c.id))

if not conjuntos:
    rodape()
    st.stop()

rot = {c[0]: f"{c[1]} · {c[3]} casos × {c[4]} colunas" for c in conjuntos}
ids = list(rot)
atual = st.session_state.get("pq_sel")
cid = st.selectbox("Conjunto de dados", ids, format_func=rot.get, index=ids.index(atual) if atual in ids else 0)
st.session_state["pq_sel"] = cid
info = next(c for c in conjuntos if c[0] == cid)
with transacao() as s:
    df = pq.carregar(s, cid)
numericas = es.colunas_numericas(df)

aba_dados, aba_qualidade, aba_desc, aba_prec, aba_afe, aba_afc, aba_tri, aba_rel = st.tabs(
    ["Dados", "Qualidade dos dados", "Descritivas", "Precisão (TCT)", "Análise fatorial (AFE)", "Confirmatória (AFC)", "TRI",
     ":material/article: Relatório"])

with aba_dados:
    st.caption(f"{info[2] or 'Sem descrição.'} · arquivo {info[6]} · importado em {data_br(info[5])}")
    st.dataframe(df.head(200), width="stretch", hide_index=True)
    st.caption(f"Mostrando até 200 de {len(df)} linhas. Colunas numéricas: {len(numericas)}.")
    if st.button("Remover este conjunto", key=f"rm_{cid}"):
        st.session_state.pop("pq_sel", None)
        executar(lambda s: pq.remover(s, cid), "Conjunto removido.")

with aba_qualidade:
    st.caption("Diagnóstico por variável numérica. A base original permanece intacta.")
    if numericas:
        q = es.qualidade_dados(df, numericas)
        m1, m2, m3 = st.columns(3)
        m1.metric("Variáveis", len(q))
        m2.metric("Células ausentes", int(q["Ausentes"].sum()))
        m3.metric("Valores infinitos", int(q["Infinitos"].sum()))
        st.dataframe(q, hide_index=True, width="stretch")
        baixar(q, "qualidade_dados", f"b_qualidade_{cid}")
        if q["Sem variabilidade"].any():
            st.warning("Há variáveis constantes ou sem valores válidos.")
        if q["Infinitos"].sum():
            st.error("Revise os valores infinitos antes de realizar análises.")
    else:
        st.info("Nenhuma variável numérica identificada.")
    st.caption("As análises multivariadas utilizam exclusão listwise. Avalie a perda de casos e o mecanismo de ausência antes de interpretar.")

with aba_desc:
    cols = st.multiselect("Variáveis numéricas", numericas, default=numericas[:12], key=f"desc_{cid}", placeholder="Selecione…")
    if cols:
        tabela = es.descritivas(df, cols)
        st.dataframe(tabela.round(3), hide_index=True, width="stretch")
        baixar(tabela, "descritivas", f"b_desc_{cid}")
    categ = st.selectbox("Frequências de uma variável", [None, *df.columns], key=f"freq_{cid}",
                         format_func=lambda c: "—" if c is None else c)
    if categ:
        freq = es.frequencias(df, categ)
        st.dataframe(freq, hide_index=True, width="stretch")

with aba_prec:
    itens = st.multiselect("Itens da escala (mesma direção)", numericas, key=f"prec_{cid}", placeholder="Selecione…")
    if st.button("Calcular precisão", disabled=len(itens) < 2, key=f"b_prec_{cid}"):
        st.session_state.pop(f"res_prec_{cid}", None)
        try:
            st.session_state[f"res_prec_{cid}"] = es.precisao(df, itens)
        except es.ErroValidacao as erro:
            st.error(str(erro))
    r = st.session_state.get(f"res_prec_{cid}")
    if r:
        c = st.columns(4)
        c[0].metric("Alfa de Cronbach", f"{r.alfa:.3f}".replace(".", ","))
        c[1].metric("IC 95% (Feldt)", f"{r.alfa_ic95[0]:.2f} – {r.alfa_ic95[1]:.2f}".replace(".", ","))
        c[2].metric("Ômega de McDonald", "—" if r.omega is None else f"{r.omega:.3f}".replace(".", ","))
        c[3].metric("Casos / itens", f"{r.n} / {r.k}")
        st.caption(f"Alfa padronizado: {r.alfa_padronizado:.3f}. Calculado pelo sistema.")
        st.dataframe(r.itens.round(3), hide_index=True, width="stretch")
        baixar(r.itens, "analise_de_itens", f"b_prec2_{cid}")
        mostrar_alertas(r.alertas)

with aba_afe:
    itens_afe = st.multiselect("Itens", numericas, key=f"afe_{cid}", placeholder="Selecione…")
    c1, c2 = st.columns(2)
    nf = c1.number_input("Número de fatores (0 = sugerido pela análise paralela)", 0, 20, 0, key=f"nf_{cid}")
    rot_afe = c2.segmented_control("Rotação", list(es.ROTACOES), format_func=es.ROTACOES.get, default="promax",
                                   key=f"rot_{cid}") or "promax"
    if st.button("Rodar AFE", disabled=len(itens_afe) < 3, key=f"b_afe_{cid}"):
        st.session_state.pop(f"res_afe_{cid}", None)
        try:
            with st.spinner("Calculando (inclui análise paralela)…"):
                st.session_state[f"res_afe_{cid}"] = es.afe(df, itens_afe, int(nf) or None, rot_afe)
                st.session_state[f"rot_afe_executada_{cid}"] = rot_afe
        except es.ErroValidacao as erro:
            st.error(str(erro))
    a = st.session_state.get(f"res_afe_{cid}")
    if a:
        c = st.columns(4)
        c[0].metric("KMO", f"{a.kmo_geral:.2f}".replace(".", ","))
        c[1].metric("Bartlett (p)", "< 0,001" if a.bartlett_p < 0.001 else f"{a.bartlett_p:.3f}".replace(".", ","))
        c[2].metric("Fatores (paralela)", a.sugestao_paralela)
        c[3].metric("Fatores (Kaiser > 1)", a.sugestao_kaiser)

        st.markdown("##### Autovalores: observados × análise paralela")
        longo = a.autovalores.melt("Componente", var_name="Série", value_name="Autovalor")
        ordem = ["Autovalor observado", "Paralela (P95)"]
        base = alt.Chart(longo).encode(
            x=alt.X("Componente:O", title="Componente", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Autovalor:Q", axis=alt.Axis(gridOpacity=0.3)),
            color=alt.Color("Série:N", scale=alt.Scale(domain=ordem, range=[COR_1, COR_2]),
                            legend=alt.Legend(orient="top", title=None)),
            strokeDash=alt.StrokeDash("Série:N", scale=alt.Scale(domain=ordem, range=[[1, 0], [5, 4]]), legend=None),
            tooltip=["Componente", "Série", alt.Tooltip("Autovalor:Q", format=".2f")],
        )
        st.altair_chart((base.mark_line(strokeWidth=2) + base.mark_point(size=64, filled=True)).properties(height=240),
                        width="stretch")
        st.caption("Retenha os fatores cujo autovalor observado fica acima da curva da análise paralela.")

        st.markdown("##### Cargas fatoriais")
        nomes_f = [c for c in a.cargas.columns if c.startswith("F")]
        st.dataframe(a.cargas.style.format(precision=2).map(
            lambda v: "font-weight: 700" if isinstance(v, float) and abs(v) >= 0.40 else "", subset=nomes_f),
            hide_index=True, width="stretch")
        st.caption("Em negrito: |carga| ≥ 0,40. Extração por eixos principais.")
        baixar(a.cargas, "cargas_fatoriais", f"b_afe_c_{cid}")
        st.dataframe(a.variancia.round(3), hide_index=True, width="stretch")
        if a.correlacoes_fatores is not None:
            st.markdown("##### Correlações entre fatores")
            st.dataframe(a.correlacoes_fatores.round(2), width="stretch")
        with st.expander("KMO por item"):
            st.dataframe(a.kmo_itens.round(3), hide_index=True, width="stretch")
        mostrar_alertas(a.alertas)

with aba_afc:
    st.caption("Especifique quais itens medem cada fator (cada item em um único fator) e teste o ajuste do modelo. "
               "Estimador: máxima verossimilhança (validado contra o lavaan/R).")
    st.warning("Se a estrutura foi explorada nesta mesma amostra, a AFC é exploratória/diagnóstica; não é confirmação independente. Utilize uma amostra independente para validação confirmatória.")
    chave_mod = f"afc_modelo_{cid}"
    a_prev = st.session_state.get(f"res_afe_{cid}")
    if a_prev is not None and st.button("Usar a estrutura sugerida pela AFE", icon=":material/auto_fix_high:",
                                        key=f"afe2afc_{cid}"):
        nomes_f = [c for c in a_prev.cargas.columns if c.startswith("F")]
        estrutura = {f: [] for f in nomes_f}
        for _, linha in a_prev.cargas.iterrows():
            estrutura[max(nomes_f, key=lambda f: abs(linha[f]))].append(linha["Item"])
        st.session_state[chave_mod] = {f: v for f, v in estrutura.items() if v}
        st.session_state[f"afc_n_{cid}"] = len(st.session_state[chave_mod])
        for i, (f, v) in enumerate(st.session_state[chave_mod].items()):
            st.session_state[f"afc_nome_{cid}_{i}"] = f
            st.session_state[f"afc_itens_{cid}_{i}"] = v
    n_fat = st.number_input("Número de fatores", 1, 8, 1, key=f"afc_n_{cid}")
    modelo = {}
    colunas_f = st.columns(min(int(n_fat), 3))
    for i in range(int(n_fat)):
        with colunas_f[i % len(colunas_f)], st.container(border=True):
            nome_f = st.text_input("Nome do fator", f"F{i + 1}", key=f"afc_nome_{cid}_{i}")
            itens_f = st.multiselect("Itens", numericas, key=f"afc_itens_{cid}_{i}", placeholder="Selecione…")
            if nome_f.strip():
                modelo[nome_f.strip()] = itens_f
    if st.button("Rodar AFC", type="primary", icon=":material/play_arrow:", key=f"b_afc_{cid}",
                 disabled=sum(len(v) for v in modelo.values()) < 3):
        st.session_state.pop(f"res_afc_{cid}", None)
        try:
            with st.spinner("Estimando o modelo…"):
                st.session_state[f"res_afc_{cid}"] = es.afc(df, modelo)
        except es.ErroValidacao as erro:
            st.error(str(erro))
    rc = st.session_state.get(f"res_afc_{cid}")
    if rc:
        def fmt(v, casas=3):
            return f"{v:.{casas}f}".replace(".", ",")
        c = st.columns(5)
        c[0].metric(f"χ² (gl = {rc.gl})", fmt(rc.qui2, 2), border=True,
                    help="Qui-quadrado do modelo. Sensível ao tamanho da amostra.")
        c[1].metric("CFI", fmt(rc.cfi), border=True, help="Referência usual: ≥ 0,95 (bom), ≥ 0,90 (aceitável).")
        c[2].metric("TLI", fmt(rc.tli), border=True, help="Referência usual: ≥ 0,95 (bom), ≥ 0,90 (aceitável).")
        c[3].metric("RMSEA", fmt(rc.rmsea), border=True,
                    help=f"IC 90%: {fmt(rc.rmsea_ic90[0])} – {fmt(rc.rmsea_ic90[1])}. Referência: ≤ 0,06 (bom), ≤ 0,08 (aceitável).")
        c[4].metric("SRMR", fmt(rc.srmr), border=True, help="Referência usual: ≤ 0,08.")
        st.caption(f"n = {rc.n} · p(χ²) = {'< 0,001' if rc.p < 0.001 else fmt(rc.p)} · "
                   f"RMSEA IC 90% {fmt(rc.rmsea_ic90[0])}–{fmt(rc.rmsea_ic90[1])} · calculado pelo sistema.")
        st.markdown("##### Cargas fatoriais")
        st.dataframe(rc.cargas.style.format(precision=3).map(
            lambda v: "font-weight: 700" if isinstance(v, float) and v >= 0.5 else "", subset=["Carga padronizada"]),
            hide_index=True, width="stretch")
        baixar(rc.cargas, "afc_cargas", f"b_afc_c_{cid}")
        if len(rc.correlacoes_fatores) > 1:
            st.markdown("##### Correlações entre fatores")
            st.dataframe(rc.correlacoes_fatores.round(3), width="stretch")
        mostrar_alertas(rc.alertas)

with aba_tri:
    modelo = st.segmented_control("Modelo", ["2PL", "GRM"], default="2PL", key=f"mod_{cid}",
                                  format_func=lambda m: {"2PL": "2PL (itens 0/1)",
                                                         "GRM": "Resposta graduada (Likert)"}[m]) or "2PL"
    itens_tri = st.multiselect("Itens", numericas, key=f"tri_{cid}", placeholder="Selecione…")
    if st.button("Estimar parâmetros", disabled=len(itens_tri) < 3, key=f"b_tri_{cid}"):
        st.session_state.pop(f"res_tri_{cid}", None)
        try:
            with st.spinner("Estimando (máxima verossimilhança marginal)…"):
                st.session_state[f"res_tri_{cid}"] = es.tri(df, itens_tri, modelo)
        except es.ErroValidacao as erro:
            st.error(str(erro))
    t = st.session_state.get(f"res_tri_{cid}")
    if t:
        st.caption(f"Modelo {t.modelo} · n = {t.n} · calculado pelo sistema (girth, MML).")
        st.dataframe(t.parametros.round(3), hide_index=True, width="stretch")
        baixar(t.parametros, f"parametros_{t.modelo}", f"b_tri_{cid}")
        mostrar_alertas(t.alertas)

with aba_rel:
    st.caption("Monte um relatório em Word ou PDF com as análises que você já rodou nesta sessão, em tabelas no "
               "padrão APA (vírgula decimal, tabelas numeradas, notas e referências).")
    disponiveis = {
        "desc": ("Estatísticas descritivas", bool(st.session_state.get(f"desc_{cid}"))),
        "prec": ("Precisão e análise de itens", f"res_prec_{cid}" in st.session_state),
        "afe": ("Análise fatorial exploratória", f"res_afe_{cid}" in st.session_state),
        "afc": ("Análise fatorial confirmatória", f"res_afc_{cid}" in st.session_state),
        "tri": ("Teoria de Resposta ao Item", f"res_tri_{cid}" in st.session_state),
    }
    escolhidas = []
    for chave_a, (rotulo, ok) in disponiveis.items():
        if st.checkbox(rotulo if ok else f"{rotulo} — rode a análise na aba correspondente", value=ok, disabled=not ok,
                       key=f"rel_{chave_a}_{cid}"):
            escolhidas.append(chave_a)
    if escolhidas:
        try:
            doc_rel = relatorio_pesquisa.montar(
                conjunto=info[1], n_total=len(df),
                descritivas=es.descritivas(df, st.session_state[f"desc_{cid}"]) if "desc" in escolhidas else None,
                precisao=st.session_state.get(f"res_prec_{cid}") if "prec" in escolhidas else None,
                afe=st.session_state.get(f"res_afe_{cid}") if "afe" in escolhidas else None,
                rotacao_afe=st.session_state.get(f"rot_afe_executada_{cid}") or "promax",
                afc=st.session_state.get(f"res_afc_{cid}") if "afc" in escolhidas else None,
                tri=st.session_state.get(f"res_tri_{cid}") if "tri" in escolhidas else None,
            )
        except es.ErroValidacao as erro:
            st.error(str(erro))
        else:
            r1, r2 = st.columns(2)
            nome_arq = "relatorio_" + "".join(ch if ch.isalnum() else "_" for ch in info[1])[:40]
            r1.download_button("Baixar Word (.docx)", render.para_docx(doc_rel), file_name=f"{nome_arq}.docx",
                               mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                               icon=":material/description:", type="primary", use_container_width=True)
            r2.download_button("Baixar PDF", render.para_pdf(doc_rel), file_name=f"{nome_arq}.pdf",
                               mime="application/pdf", icon=":material/picture_as_pdf:", use_container_width=True)
    else:
        st.info("Rode ao menos uma análise para gerar o relatório.", icon=":material/info:")

rodape()
