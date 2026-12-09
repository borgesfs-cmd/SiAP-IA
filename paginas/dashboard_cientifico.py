"""Dashboard científico didático; nenhuma entrada de dados reais."""
import altair as alt
import pandas as pd
import streamlit as st
from siap.dashboard_cientifico import simular, resumir, interpretar
from siap.ui import iniciar_pagina, rodape

iniciar_pagina("Dashboard científico", "Explore estatística em linguagem acessível.", "📊")
st.info("Laboratório educacional: todas as observações são geradas artificialmente. Não são escores de instrumentos nem dados de pessoas.")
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
rodape()
