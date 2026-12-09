"""Dashboard científico didático; nenhuma entrada de dados reais."""
import altair as alt
import pandas as pd
import streamlit as st
from siap.dashboard_cientifico import simular, resumir, interpretar, comparar_simulacao, interpretar_comparacao, magnitude, simular_relacoes, analisar_relacoes, interpretar_relacoes, simular_medidas, analisar_medidas, interpretar_medidas, analisar_dimensoes, curvas_teoricas_tri
from siap.ui import iniciar_pagina, rodape

iniciar_pagina("Dashboard científico", "Explore estatística em linguagem acessível.", "📊")
st.info("Laboratório educacional: todas as observações são geradas artificialmente. Não são escores de instrumentos nem dados de pessoas.")

def inferencia():
    st.subheader("Comparação de médias — teste t de Welch")
    st.caption("Duas amostras independentes de medidas artificiais, sem dados pessoais.")
    a,b=st.columns(2)
    na=a.slider("Observações A",10,1000,60,key="welch_na")
    nb=b.slider("Observações B",10,1000,60,key="welch_nb")
    da=a.slider("Dispersão geradora A",1,30,10,key="welch_da")
    db=b.slider("Dispersão geradora B",1,30,10,key="welch_db")
    delta=st.slider("Diferença geradora B menos A",-30,30,5,key="welch_delta")
    nivel=st.selectbox("Nível de confiança", [90,95,99],index=1,key="welch_nivel")
    seed=int(st.number_input("Semente da comparação",0,2**32-1,42,key="welch_seed"))
    dados,r=comparar_simulacao(na,nb,delta,da,db,seed,nivel/100)
    a,b,c=st.columns(3)
    a.metric("Média A",f"{r['media_a']:.2f}")
    b.metric("Média B",f"{r['media_b']:.2f}")
    c.metric("Diferença B − A",f"{r['dif']:.2f}")
    graf=alt.Chart(dados).mark_boxplot(extent=1.5).encode(
        x=alt.X("Medida:Q",title="Medida artificial"),y="Grupo:N",color="Grupo:N")
    st.altair_chart(graf.properties(height=140),width="stretch")
    st.subheader("Incerteza da diferença")
    tabela=pd.DataFrame([{"dif":r["dif"],"inferior":r["ic_inf"],"superior":r["ic_sup"],"serie":"B − A"}])
    limite=max(abs(r["ic_inf"]),abs(r["ic_sup"]),1)*1.15
    eixo=alt.X("inferior:Q",title="Diferença entre médias",scale=alt.Scale(domain=[-limite,limite]))
    base=alt.Chart(tabela)
    faixa=base.mark_rule(strokeWidth=4,color="#2a78d6").encode(x=eixo,x2="superior:Q",y="serie:N")
    ponto=base.mark_point(filled=True,size=100,color="#167D70").encode(x="dif:Q",y="serie:N")
    zero=alt.Chart(pd.DataFrame({"zero":[0]})).mark_rule(strokeDash=[4,4],color="gray").encode(x="zero:Q")
    st.altair_chart((faixa+ponto+zero).properties(height=100),width="stretch")
    a,b=st.columns(2)
    a.metric(f"IC {nivel}%",f"{r['ic_inf']:.2f} a {r['ic_sup']:.2f}")
    b.metric("Valor-p bilateral",f"{r['p']:.4g}")
    for frase in interpretar_comparacao(r):
        st.write(frase)

    st.subheader("Magnitude e relevância prática")
    margem=st.slider("Margem ilustrativa de relevância (unidades)",0.5,30.0,5.0,0.5,key="efeito_margem")
    e=magnitude(r,margem)
    a,b,c=st.columns(3)
    a.metric("d de Cohen",f"{e['d']:.3f}" if e["d"] is not None else "Indefinido")
    b.metric("g de Hedges",f"{e['g']:.3f}" if e["g"] is not None else "Indefinido")
    c.metric("Diferença bruta",f"{r['dif']:.2f}")
    dom=max(abs(r["ic_inf"]),abs(r["ic_sup"]),margem)*1.2
    escala=alt.Scale(domain=[-dom,dom])
    zona=alt.Chart(pd.DataFrame({"min":[-margem],"max":[margem]})).mark_rect(color="#a8b4c0",opacity=.23).encode(x=alt.X("min:Q",scale=escala,title="Diferença em unidades originais"),x2="max:Q")
    barra=alt.Chart(tabela).mark_rule(strokeWidth=4,color="#2a78d6").encode(x=alt.X("inferior:Q",scale=escala),x2="superior:Q",y="serie:N")
    centro=alt.Chart(tabela).mark_point(filled=True,size=90,color="#167D70").encode(x=alt.X("dif:Q",scale=escala),y="serie:N")
    referencia=alt.Chart(pd.DataFrame({"zero":[0]})).mark_rule(strokeDash=[4,4],color="gray").encode(x=alt.X("zero:Q",scale=escala))
    st.altair_chart((zona+barra+centro+referencia).properties(height=100),width="stretch")
    st.write(e["leitura"])
    st.caption("A faixa cinza representa a margem escolhida. Escolha-a antes de examinar resultados em um estudo real. A comparação gráfica não constitui teste formal de equivalência.")
    st.write("d e g expressam a diferença em unidades do desvio padrão combinado. O sinal mostra a direção B menos A. Quando as dispersões são muito diferentes, a padronização combinada pode dificultar a interpretação.")
    st.caption("Não existem limites universais de importância prática. Nesta simulação, a margem é apenas didática; não há decisão clínica.")

    with st.expander("Método e pressupostos"):
        st.write("Teste t de Welch bilateral, amostras independentes, variâncias não necessariamente iguais. A simulação gera observações normais. Não se trata de uma análise de pessoas ou de instrumentos psicológicos.")
        st.write(f"Estatística t: {r['t']:.3f}; graus de liberdade: {r['gl']:.2f}.")
    with st.expander("Dados da comparação"):
        st.dataframe(dados,hide_index=True,width="stretch")
        st.download_button("Exportar comparação sintética",dados.to_csv(index=False).encode("utf-8"),"comparacao_sintetica.csv","text/csv",key="welch_csv")


def relacoes():
    st.subheader("Correlações e regressão linear")
    st.caption("Experimento com três variáveis numéricas artificiais X, Y e Z.")
    a,b=st.columns(2)
    n=a.slider("Observações",20,1000,150,10,key="rel_n")
    inclinacao=a.slider("Inclinação geradora",-3.0,3.0,0.8,0.1,key="rel_incl")
    ruido=b.slider("Ruído aleatório",1.0,30.0,8.0,1.0,key="rel_ruido")
    curva=b.slider("Curvatura geradora",-2.0,2.0,0.0,0.1,key="rel_curva")
    seed=int(st.number_input("Semente da simulação",0,2**32-1,42,key="rel_seed"))
    dados=simular_relacoes(n,inclinacao,ruido,seed,curva)
    r,ajuste,p,s=analisar_relacoes(dados)
    a,b,c,d=st.columns(4)
    a.metric("Pearson r",f"{r['pearson']:.3f}")
    b.metric("Spearman rho",f"{r['spearman']:.3f}")
    c.metric("R²",f"{r['r2']:.1%}")
    d.metric("RMSE",f"{r['rmse']:.2f}")
    st.subheader("Relação entre X e Y")
    pontos=alt.Chart(ajuste).mark_circle(size=45,opacity=.6,color="#2a78d6").encode(x="X:Q",y="Y:Q",tooltip=["X","Y","Ajustado","Residuo"])
    reta=alt.Chart(ajuste.sort_values("X")).mark_line(color="#167D70",strokeWidth=3).encode(x="X:Q",y="Ajustado:Q")
    st.altair_chart((pontos+reta).properties(height=300),width="stretch")
    st.caption("Cada ponto é uma observação artificial. A reta é o ajuste por mínimos quadrados, não uma previsão validada.")
    st.subheader("Matriz de correlações")
    metodo=st.radio("Método",["Pearson","Spearman"],horizontal=True,key="rel_metodo")
    matriz=p if metodo=="Pearson" else s
    longa=matriz.rename_axis("Variavel1").reset_index().melt(id_vars="Variavel1",var_name="Variavel2",value_name="Correlacao")
    base=alt.Chart(longa).encode(x=alt.X("Variavel1:N",title=None),y=alt.Y("Variavel2:N",title=None))
    celulas=base.mark_rect().encode(color=alt.Color("Correlacao:Q",scale=alt.Scale(domain=[-1,0,1],range=["#7353B5","#F4F4F4","#167D70"])),tooltip=["Variavel1","Variavel2",alt.Tooltip("Correlacao:Q",format=".3f")])
    rotulos=base.mark_text().encode(text=alt.Text("Correlacao:Q",format=".2f"),color=alt.condition("abs(datum.Correlacao) > 0.65",alt.value("white"),alt.value("#14283F")))
    st.altair_chart((celulas+rotulos).properties(height=230),width="stretch")
    st.subheader("Diagnóstico dos resíduos")
    resid=alt.Chart(ajuste).mark_circle(size=45,opacity=.6,color="#6d6af0").encode(x=alt.X("Ajustado:Q",title="Valor ajustado"),y=alt.Y("Residuo:Q",title="Resíduo observado"),tooltip=["Ajustado","Residuo"])
    zero=alt.Chart(pd.DataFrame({"zero":[0]})).mark_rule(color="gray",strokeDash=[4,4]).encode(y="zero:Q")
    st.altair_chart((resid+zero).properties(height=250),width="stretch")
    st.caption("Curvatura ou mudança sistemática da dispersão indicam aspectos que merecem investigação; não há diagnóstico automático de pressupostos.")
    st.subheader("Entenda os resultados")
    for frase in interpretar_relacoes(r):
        st.write(frase)
    with st.expander("Método e limitações"):
        st.write("Correlação de Pearson, correlação de Spearman com postos médios em empates, e regressão linear simples por mínimos quadrados com intercepto. R² e RMSE calculados na amostra de ajuste. Não há validação externa nem inferência causal.")
    with st.expander("Dados simulados"):
        st.dataframe(ajuste,hide_index=True,width="stretch")
        st.download_button("Exportar relações sintéticas",ajuste.to_csv(index=False).encode("utf-8"),"relacoes_sinteticas.csv","text/csv",key="rel_csv")


def psicometria():
    st.subheader("Consistência interna de medidas artificiais")
    st.caption("Simulação de indicadores contínuos. Nenhum instrumento psicológico real é aplicado ou corrigido.")
    a,b=st.columns(2)
    n=a.slider("Observações",50,1500,250,50,key="psi_n")
    k=b.slider("Indicadores",4,12,6,key="psi_k")
    carga=a.slider("Intensidade da relação com o fator gerador",0.1,0.95,0.7,0.05,key="psi_carga")
    dois=b.radio("Estrutura geradora",["Um fator","Dois fatores"],key="psi_fatores")=="Dois fatores"
    inverter=st.checkbox("Inverter a direção do último indicador",key="psi_inverter")
    seed=int(st.number_input("Semente da simulação",0,2**32-1,42,key="psi_seed"))
    dados=simular_medidas(n,k,carga,seed,inverter,dois)
    r,itens,corr=analisar_medidas(dados)
    a,b,c=st.columns(3)
    a.metric("Alfa de Cronbach",f"{r['alfa']:.3f}")
    b.metric("Ômega unifatorial padronizado",f"{r['omega']:.3f}" if r["omega"] is not None else "Indefinido")
    c.metric("Erro padrão ilustrativo",f"{r['erro']:.3f}" if r["erro"] is not None else "Indefinido")
    st.caption(f"Alfa padronizado: {r['alfa_padronizado']:.3f}. Observações: {n}. Indicadores: {k}.")
    if dois:
        st.warning("A estrutura geradora tem dois fatores. Uma estimativa unifatorial pode não representar adequadamente essa estrutura.")
    st.subheader("Relação de cada indicador com os demais")
    col="r item-total corrigida"
    barras=alt.Chart(itens).mark_bar(color="#2a78d6").encode(y=alt.Y("Item:N",sort=None),x=alt.X(col+":Q",scale=alt.Scale(domain=[-1,1]),title="Correlação corrigida"),tooltip=["Item",alt.Tooltip(col+":Q",format=".3f")])
    zero=alt.Chart(pd.DataFrame({"zero":[0]})).mark_rule(color="gray",strokeDash=[3,3]).encode(x="zero:Q")
    st.altair_chart((barras+zero).properties(height=28*k+40),width="stretch")
    st.subheader("Matriz de correlações")
    longa=corr.rename_axis("I").reset_index().melt(id_vars="I",var_name="J",value_name="r")
    base=alt.Chart(longa).encode(x=alt.X("I:N",title=None),y=alt.Y("J:N",title=None))
    cel=base.mark_rect().encode(color=alt.Color("r:Q",scale=alt.Scale(domain=[-1,0,1],range=["#7353B5","#F4F4F4","#167D70"])),tooltip=["I","J",alt.Tooltip("r:Q",format=".3f")])
    txt=base.mark_text(fontSize=10).encode(text=alt.Text("r:Q",format=".2f"),color=alt.condition("abs(datum.r) > 0.65",alt.value("white"),alt.value("#14283F")))
    st.altair_chart((cel+txt).properties(height=max(220,28*k)),width="stretch")
    st.subheader("Entenda os resultados")
    for frase in interpretar_medidas(r):
        st.write(frase)
    with st.expander("Tabela de indicadores e método"):
        st.dataframe(itens.round(3),hide_index=True,width="stretch")
        st.write("Alfa calculado pela variância dos indicadores e da soma. Ômega estimado pelo motor existente, a partir da matriz de correlações e extração unifatorial por eixos principais. O erro padrão utiliza o desvio padrão da soma e a raiz de 1 menos alfa, quando definido.")
        st.write("Consistência interna não demonstra validade, estabilidade temporal ou adequação de uma estrutura fatorial. Não há classificação nem recomendação automática de exclusão de indicadores.")
    with st.expander("Dados artificiais"):
        st.dataframe(dados,hide_index=True,width="stretch")
        st.download_button("Exportar indicadores artificiais",dados.to_csv(index=False).encode("utf-8"),"indicadores_artificiais.csv","text/csv",key="psi_csv")


def dimensoes():
    st.subheader("Análise fatorial exploratória")
    st.caption("Indicadores contínuos artificiais; nenhuma resposta a instrumento real.")
    a,b=st.columns(2)
    n=a.slider("Observações",100,1000,400,50,key="afe_n")
    k=b.slider("Indicadores",6,12,8,key="afe_k")
    carga=a.slider("Carga geradora",0.1,0.95,0.7,0.05,key="afe_carga")
    dois=b.radio("Estrutura geradora",["Um fator","Dois fatores"],key="afe_dim")=="Dois fatores"
    seed=int(st.number_input("Semente",0,2**32-1,42,key="afe_seed"))
    escolha=st.selectbox("Fatores a extrair",["Análise paralela",1,2,3],key="afe_escolha")
    rot=st.selectbox("Rotação",["varimax","promax","nenhuma"],key="afe_rot")
    dados=simular_medidas(n,k,carga,seed,False,dois)
    try:
        r,q,res=analisar_dimensoes(dados,None if escolha=="Análise paralela" else escolha,rot)
    except (ValueError,ArithmeticError) as exc:
        st.warning(f"Não foi possível estimar a estrutura: {exc}")
        return
    a,b,c=st.columns(3)
    a.metric("KMO geral",f"{r['kmo']:.3f}")
    b.metric("Bartlett (valor-p)",f"{r['p']:.3g}")
    c.metric("Fatores sugeridos",r["sugeridos"])
    st.subheader("Autovalores e análise paralela")
    longo=q.melt("Componente",var_name="Série",value_name="Autovalor")
    graf=alt.Chart(longo).mark_line(point=True).encode(x=alt.X("Componente:O"),y="Autovalor:Q",color="Série:N",tooltip=["Componente","Série","Autovalor"])
    st.altair_chart(graf.properties(height=250),width="stretch")
    st.caption(f"Critério de Kaiser: {int((q.Observado>1).sum())} autovalores acima de 1. A análise paralela compara os autovalores observados com o percentil 95 de matrizes aleatórias; retém a sequência inicial que supera a referência.")
    st.write("KMO resume a relação entre correlações e correlações parciais. Bartlett testa a hipótese de matriz identidade; um resultado significativo não determina o número de fatores.")
    if res is None:
        st.info("Não foi realizada extração: a sugestão automática é zero ou excede os limites didáticos deste módulo.")
        return
    st.subheader("Cargas fatoriais")
    fs=[c for c in res.cargas.columns if c.startswith("F")]
    longa=res.cargas.melt("Item",value_vars=fs,var_name="Fator",value_name="Carga")
    base=alt.Chart(longa).encode(x="Fator:N",y=alt.Y("Item:N",sort=None))
    cel=base.mark_rect().encode(color=alt.Color("Carga:Q",scale=alt.Scale(domain=[-1,0,1],range=["#7353B5","#F4F4F4","#167D70"])),tooltip=["Item","Fator","Carga"])
    txt=base.mark_text().encode(text=alt.Text("Carga:Q",format=".2f"),color=alt.condition("abs(datum.Carga)>0.65",alt.value("white"),alt.value("#14283F")))
    st.altair_chart((cel+txt).properties(height=30*k),width="stretch")
    st.dataframe(res.cargas.round(3),hide_index=True,width="stretch")
    if res.correlacoes_fatores is not None:
        st.write("Correlações entre fatores")
        st.dataframe(res.correlacoes_fatores.round(3),width="stretch")
        st.caption("Promax apresenta cargas da matriz-padrão. A variância por fator não é aditiva.")
    st.write("O sinal dos fatores pode ser invertido sem alterar o modelo. Cargas não demonstram causalidade nem validade; comunalidades indicam a variância representada pelo modelo comum.")
    for aviso in res.alertas:
        if "análise paralela sugere" not in aviso:
            st.caption(aviso)
    if r["sugeridos"]!=r["extraidos"]:
        st.warning("A extração escolhida difere da sugestão da análise paralela.")
    st.caption("A convergência do extrator existente não é certificada por este painel. Resultados são didáticos e não estabelecem validade de um instrumento.")


def teoria_resposta():
    st.subheader("TRI — curvas teóricas 2PL")
    st.caption("Indicadores fictícios, parâmetros conhecidos e nenhuma calibração de instrumentos.")
    k=st.slider("Quantidade de indicadores fictícios",1,6,3,key="tri_teor_k")
    parametros=[]
    for j in range(k):
        a,b=st.columns(2)
        discriminacao=a.slider(f"Discriminação {j+1}",0.2,3.0,1.0,0.1,key=f"tri_a_{j}")
        localizacao=b.slider(f"Localização {j+1}",-3.0,3.0,float((j%3)-1),0.1,key=f"tri_b_{j}")
        parametros.append((discriminacao,localizacao))
    curvas,soma=curvas_teoricas_tri(parametros)
    base=alt.Chart(curvas).mark_line(strokeWidth=2).encode(x=alt.X("Theta:Q",title="Dimensão teórica θ"),color="Indicador:N")
    st.subheader("Curvas características")
    st.altair_chart(base.encode(y=alt.Y("Probabilidade:Q",scale=alt.Scale(domain=[0,1])),tooltip=["Indicador","Theta","Probabilidade"]).properties(height=260),width="stretch")
    st.write("O parâmetro b situa a probabilidade de 0,5. O parâmetro a controla a inclinação; maiores valores produzem uma transição mais acentuada.")
    st.subheader("Informação por indicador")
    st.altair_chart(base.encode(y="Informacao:Q",tooltip=["Indicador","Theta","Informacao"]).properties(height=220),width="stretch")
    st.subheader("Informação combinada e erro condicional")
    a,b=st.columns(2)
    a.altair_chart(alt.Chart(soma).mark_line(color="#167D70").encode(x="Theta:Q",y="Informacao:Q",tooltip=["Theta","Informacao"]).properties(height=220),width="stretch")
    b.altair_chart(alt.Chart(soma).mark_line(color="#7353B5").encode(x="Theta:Q",y="Erro:Q",tooltip=["Theta","Erro"]).properties(height=220),width="stretch")
    st.write("Sob o modelo 2PL e independência local, a informação total é a soma das informações individuais. O erro padrão teórico é o inverso da raiz quadrada da informação total. Não é uma estimativa de erro clínico.")
    with st.expander("Método e limites"):
        st.latex(r"P(\\theta)=1/(1+e^{-a(\\theta-b)})")
        st.latex(r"I(\\theta)=a^2 P(\\theta)(1-P(\\theta))")
        st.write("Escala logística D=1. Modelo unidimensional, independência local assumida. Os parâmetros são arbitrários, não estimados. Não há classificação, normas ou interpretação individual.")
    with st.expander("Exportar curvas teóricas"):
        st.download_button("Exportar curvas artificiais",curvas.to_csv(index=False).encode("utf-8"),"curvas_teoricas.csv","text/csv",key="tri_teor_csv")


def qualitativa():
    from siap.qualitativo_educacional import CODIGOS,CORPUS,exemplo,analisar
    st.subheader("Análise de conteúdo — oficina educacional")
    st.caption("Oito trechos inventados sobre aprendizagem. Nenhuma entrada de texto real.")
    with st.expander("Livro de códigos"):
        for nome,definicao in CODIGOS.items():
            st.write(f"**{nome}** — {definicao}")
    a=exemplo()
    b={}
    with st.expander("Codificação manual B",expanded=True):
        st.caption("A é uma codificação demonstrativa fixa. B é editável; a referência não constitui verdade objetiva.")
        for uid,trecho,cods in CORPUS:
            st.write(f"**{uid}** — {trecho}")
            b[uid]=st.multiselect(f"Categorias B · {uid}",list(CODIGOS),default=list(cods),key=f"qual_edu_{uid}")
    freq,co,ac,evid=analisar(a,b)
    st.subheader("Frequência por categoria — codificador A")
    st.altair_chart(alt.Chart(freq).mark_bar(color="#397EAD").encode(x="Unidades:Q",y=alt.Y("Categoria:N",sort="-x"),tooltip=["Categoria","Unidades"]),width="stretch")
    st.caption("Contagem de unidades, não de palavras; uma unidade pode integrar várias categorias.")
    st.subheader("Coocorrência — codificador A")
    longo=co.rename_axis("I").reset_index().melt("I",var_name="J",value_name="Unidades")
    base=alt.Chart(longo).encode(x="I:N",y="J:N")
    st.altair_chart((base.mark_rect().encode(color=alt.Color("Unidades:Q",scale=alt.Scale(scheme="tealblues")),tooltip=["I","J","Unidades"])+base.mark_text().encode(text="Unidades:Q",color=alt.value("#14283F"))).properties(height=240),width="stretch")
    st.subheader("Concordância A e B")
    st.dataframe(ac.round(3),hide_index=True,width="stretch")
    st.write("Kappa é calculado separadamente para cada categoria binária (presença/ausência). Quando a concordância esperada é 1, o coeficiente é indefinido. Frequência não equivale à importância temática; concordância não comprova validade.")
    st.subheader("Evidências e divergências")
    apenas=st.checkbox("Somente divergências",key="qual_div")
    vis=evid.loc[evid.A!=evid.B] if apenas else evid
    st.dataframe(vis,hide_index=True,width="stretch")
    st.download_button("Exportar evidências fictícias",vis.to_csv(index=False).encode("utf-8"),"evidencias_ficticias.csv","text/csv",key="qual_csv")
    st.caption("Exercício de análise categorial estruturada, não análise temática reflexiva automatizada. Não utiliza IA generativa.")

aba=st.radio('Tipo de análise',['Descritiva','Inferencial','Correlações e regressão','Psicometria educacional','Análise fatorial','TRI teórica','Análise qualitativa'],horizontal=True)
if aba=='Descritiva':
    with st.expander("Configurar simulação", expanded=True):
        a,b=st.columns(2)
        n=a.slider("Quantidade de observações",20,2000,200,20)
        ausentes=b.slider("Valores ausentes (%)",0,30,5)
        seed=int(a.number_input("Semente de reprodução",0,2**32-1,42))
        dist=b.radio("Distribuição geradora",["Normal","Assimétrica"])
    df=simular(n,seed,ausentes,dist=="Assimétrica")
    r=resumir(df)
    a,b,c,d=st.columns(4)
    a.metric("Valores válidos",r["validos"])
    b.metric("Média",f"{r['media']:.2f}")
    c.metric("Mediana",f"{r['mediana']:.2f}")
    d.metric("Desvio padrão",f"{r['dp']:.2f}")
    st.subheader("Como os valores se distribuem?")
    base=alt.Chart(df.dropna()).mark_bar(color="#2a78d6").encode(
        x=alt.X("medida:Q",bin=alt.Bin(maxbins=24),title="Intervalos da medida simulada"),
        y=alt.Y("count():Q",title="Quantidade"),tooltip=["count()"])
    st.altair_chart(base.properties(height=260),width="stretch")
    st.caption("Cada barra conta as observações em um intervalo. Barras maiores indicam maior frequência, não melhor desempenho.")
    st.subheader("Dispersão e qualidade dos dados")
    box=alt.Chart(df.dropna()).mark_boxplot(extent=1.5,color="#6d6af0").encode(x=alt.X("medida:Q",title="Medida simulada"))
    st.altair_chart(box.properties(height=95),width="stretch")
    a,b=st.columns(2)
    a.metric("Ausentes",r["ausentes"])
    b.metric("Valores sinalizados",r["atipicos"])
    st.subheader("Entenda os resultados")
    for frase in interpretar(r):
        st.write(frase)
    with st.expander("Método e limitações"):
        st.write("Média aritmética; mediana; desvio padrão amostral (n−1); quartis por interpolação linear; regra de Tukey de 1,5 × amplitude interquartil. Valores ausentes são excluídos dos cálculos, sem imputação.")
        st.write("A simulação demonstra conceitos. Não estabelece normas, validade de instrumentos, diagnóstico ou qualquer classificação individual.")
        st.write("Referência metodológica: Tukey, J. W. (1977). Exploratory Data Analysis. Addison-Wesley.")
    with st.expander("Dados simulados"):
        st.dataframe(df,hide_index=True,width="stretch")
        st.download_button("Exportar dados sintéticos (CSV)",df.to_csv(index=False).encode("utf-8"),"synapsi_simulacao.csv","text/csv")
elif aba=='Inferencial':
    inferencia()
elif aba=='Correlações e regressão':
    relacoes()
elif aba=='Psicometria educacional':
    psicometria()
elif aba=='Análise fatorial':
    dimensoes()
elif aba=='TRI teórica':
    teoria_resposta()
else:
    qualitativa()
rodape()
