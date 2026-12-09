import numpy as np
import pandas as pd
import pytest
from siap.dashboard_cientifico import simular,resumir,interpretar

def test_reprodutibilidade():
    pd.testing.assert_frame_equal(simular(200,42,10),simular(200,42,10))

@pytest.mark.parametrize("assimetria",[False,True])
def test_ausentes(assimetria):
    r=resumir(simular(200,42,10,assimetria))
    assert r["validos"]==180 and r["ausentes"]==20
    assert len(interpretar(r))==4

def test_estatisticas_conhecidas():
    r=resumir(pd.DataFrame({"medida":[1.,2.,3.,4.,5.,np.nan]}))
    assert r["media"]==3 and r["mediana"]==3
    assert r["dp"]==pytest.approx(np.sqrt(2.5))
    assert r["q1"]==2 and r["q3"]==4

def test_atipicos():
    r=resumir(pd.DataFrame({"medida":[1.,2.,3.,4.,100.]}))
    assert r["atipicos"]==1

def test_constante():
    r=resumir(pd.DataFrame({"medida":[2.,2.,2.]}))
    assert r["dp"]==0 and r["atipicos"]==0

def test_inf_ausente():
    assert resumir(pd.DataFrame({"medida":[1.,2.,np.inf]}))["ausentes"]==1

def test_insuficientes():
    with pytest.raises(ValueError):
        resumir(pd.DataFrame({"medida":[np.nan,1.]}))

@pytest.mark.parametrize("kwargs",[{"n":19},{"n":2001},{"seed":-1},{"ausentes":31}])
def test_parametros_invalidos(kwargs):
    with pytest.raises(ValueError):
        simular(**kwargs)


from scipy import stats
from siap.dashboard_cientifico import comparar_simulacao, interpretar_comparacao

@pytest.mark.parametrize("na,nb,da,db,delta,nivel",[(60,60,10,10,0,.95),(20,100,3,25,5,.90),(100,20,25,3,-5,.99)])
def test_welch_referencia(na,nb,da,db,delta,nivel):
    df,r=comparar_simulacao(na,nb,delta,da,db,42,nivel)
    a=df.loc[df.Grupo=="A","Medida"]
    b=df.loc[df.Grupo=="B","Medida"]
    ref=stats.ttest_ind(b,a,equal_var=False)
    ci=ref.confidence_interval(confidence_level=nivel)
    assert r["t"]==pytest.approx(ref.statistic)
    assert r["p"]==pytest.approx(ref.pvalue)
    assert r["gl"]==pytest.approx(ref.df)
    assert r["ic_inf"]==pytest.approx(ci.low)
    assert r["ic_sup"]==pytest.approx(ci.high)
    assert r["dif"]==pytest.approx(b.mean()-a.mean())
    assert len(interpretar_comparacao(r))==4

def test_welch_reprodutivel():
    a,r=comparar_simulacao()
    b,s=comparar_simulacao()
    pd.testing.assert_frame_equal(a,b)
    assert r==s

def test_welch_intervalo_nivel():
    _,a=comparar_simulacao(confianca=.90)
    _,b=comparar_simulacao(confianca=.99)
    assert b["ic_inf"]<a["ic_inf"]<a["ic_sup"]<b["ic_sup"]

@pytest.mark.parametrize("kwargs",[{"n_a":9},{"n_b":1001},{"dp_a":0},{"dp_b":31},{"delta":float("nan")},{"seed":-1},{"confianca":1}])
def test_welch_parametros_invalidos(kwargs):
    with pytest.raises(ValueError):
        comparar_simulacao(**kwargs)

@pytest.mark.parametrize("low,high,trecho",[(-1,2,"inclui zero"),(1,2,"não inclui zero"),(-2,-1,"não inclui zero")])
def test_welch_interpretacao(low,high,trecho):
    _,r=comparar_simulacao()
    r.update(ic_inf=low,ic_sup=high)
    assert trecho in interpretar_comparacao(r)[1]
