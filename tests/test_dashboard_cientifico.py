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


from siap.dashboard_cientifico import magnitude
from math import gamma

def test_magnitude_referencia():
    _,r=comparar_simulacao(30,50,5,8,12)
    e=magnitude(r,5)
    gl=78
    dp=np.sqrt((29*r["dp_a"]**2+49*r["dp_b"]**2)/gl)
    d=r["dif"]/dp
    j=gamma(gl/2)/(np.sqrt(gl/2)*gamma((gl-1)/2))
    assert e["d"]==pytest.approx(d)
    assert e["g"]==pytest.approx(j*d)
    assert abs(e["g"])<=abs(e["d"])

@pytest.mark.parametrize("lo,hi,trecho",[(6,8,"além"),(-8,-6,"além"),(-3,3,"dentro"),(-3,7,"incerta"),(-7,-3,"incerta"),(-5,5,"dentro")])
def test_magnitude_margens(lo,hi,trecho):
    _,r=comparar_simulacao()
    r.update(ic_inf=lo,ic_sup=hi)
    assert trecho in magnitude(r,5)["leitura"]

@pytest.mark.parametrize("limite",[0,-1,float("nan"),float("inf")])
def test_magnitude_margem_invalida(limite):
    _,r=comparar_simulacao()
    with pytest.raises(ValueError):
        magnitude(r,limite)

def test_magnitude_sem_dispersao():
    _,r=comparar_simulacao()
    r.update(dp_a=0,dp_b=0)
    e=magnitude(r,5)
    assert e["d"] is None and e["g"] is None

def test_magnitude_zero():
    _,r=comparar_simulacao()
    r["dif"]=0
    e=magnitude(r,5)
    assert e["d"]==0 and e["g"]==0


from siap.dashboard_cientifico import simular_relacoes, analisar_relacoes, interpretar_relacoes

def test_relacoes_reprodutiveis():
    pd.testing.assert_frame_equal(simular_relacoes(),simular_relacoes())

@pytest.mark.parametrize("incl,curva",[(1.,0.),(-1.,0.),(0.,1.5)])
def test_relacoes_referencia(incl,curva):
    df=simular_relacoes(200,incl,8.,42,curva)
    r,a,p,s=analisar_relacoes(df)
    coef=np.linalg.lstsq(np.column_stack([np.ones(len(df)),df.X]),df.Y,rcond=None)[0]
    assert r["intercepto"]==pytest.approx(coef[0])
    assert r["inclinacao"]==pytest.approx(coef[1])
    assert r["pearson"]==pytest.approx(np.corrcoef(df.X,df.Y)[0,1])
    assert r["spearman"]==pytest.approx(np.corrcoef(df.X.rank(),df.Y.rank())[0,1])
    assert r["r2"]==pytest.approx(1-(a.Residuo**2).sum()/((df.Y-df.Y.mean())**2).sum())
    assert r["rmse"]==pytest.approx(np.sqrt((a.Residuo**2).mean()))
    assert a.Residuo.mean()==pytest.approx(0,abs=1e-10)
    assert p.loc["X","Y"]==pytest.approx(r["pearson"])
    assert s.loc["X","Y"]==pytest.approx(r["spearman"])
    assert len(interpretar_relacoes(r))==5

def test_relacoes_reta_exata():
    df=pd.DataFrame({"X":[1.,2.,3.,4.],"Y":[7.,9.,11.,13.],"Z":[4.,1.,3.,2.]})
    r,_,_,_=analisar_relacoes(df)
    assert r["inclinacao"]==pytest.approx(2)
    assert r["intercepto"]==pytest.approx(5)
    assert r["r2"]==pytest.approx(1)
    assert r["rmse"]==pytest.approx(0,abs=1e-10)

@pytest.mark.parametrize("kwargs",[{"n":19},{"seed":-1},{"ruido":0},{"inclinacao":4},{"curvatura":float("nan")}])
def test_relacoes_parametros_invalidos(kwargs):
    with pytest.raises(ValueError):
        simular_relacoes(**kwargs)

@pytest.mark.parametrize("tipo",["constante","ausente","infinito","curto"])
def test_relacoes_dados_invalidos(tipo):
    df=simular_relacoes()
    if tipo=="constante": df["X"]=1
    elif tipo=="ausente": df.loc[0,"Y"]=np.nan
    elif tipo=="infinito": df.loc[0,"Z"]=np.inf
    else: df=df.head(2)
    with pytest.raises(ValueError):
        analisar_relacoes(df)


from siap.dashboard_cientifico import simular_medidas, analisar_medidas, analisar_dimensoes

def test_medidas_reprodutiveis():
    pd.testing.assert_frame_equal(simular_medidas(),simular_medidas())

@pytest.mark.parametrize("inverter,dois",[(False,False),(True,False),(False,True)])
def test_medidas_alfa(inverter,dois):
    df=simular_medidas(400,8,.7,42,inverter,dois)
    r,itens,corr=analisar_medidas(df)
    k=df.shape[1]
    esperado=k/(k-1)*(1-df.var(ddof=1).sum()/df.sum(axis=1).var(ddof=1))
    assert r["alfa"]==pytest.approx(esperado)
    assert len(itens)==k
    np.testing.assert_allclose(corr,df.corr())
    assert r["omega"] is None or 0<=r["omega"]<=1
    assert r["erro"]==pytest.approx(df.sum(axis=1).std(ddof=1)*np.sqrt(1-esperado)) if 0<=esperado<=1 else r["erro"] is None

@pytest.mark.parametrize("dois,esperado",[(False,1),(True,2)])
def test_dimensoes_estrutura(dois,esperado):
    df=simular_medidas(1000,8,.85,42,False,dois)
    r,q,res=analisar_dimensoes(df)
    assert r["sugeridos"]==esperado
    assert len(q)==8
    assert res is not None
    assert len([c for c in res.cargas if c.startswith("F")])==esperado
    assert 0<=r["kmo"]<=1
    np.testing.assert_allclose(q.Observado,np.linalg.eigvalsh(df.corr())[::-1])

def test_dimensoes_zero(monkeypatch):
    import siap.estatistica as es
    monkeypatch.setattr(es,"analise_paralela",lambda n,k:np.full(k,100.))
    r,q,res=analisar_dimensoes(simular_medidas())
    assert r["sugeridos"]==0 and res is None

@pytest.mark.parametrize("rot",["nenhuma","varimax","promax"])
def test_dimensoes_rotacao(rot):
    r,q,res=analisar_dimensoes(simular_medidas(400,8,.8,42,False,True),2,rot)
    assert r["extraidos"]==2
    assert np.isfinite(res.cargas[["F1","F2","Comunalidade"]]).all().all()
    assert (res.correlacoes_fatores is not None)==(rot=="promax")

def test_dimensoes_singular():
    df=simular_medidas()
    df.iloc[:,1]=df.iloc[:,0]
    with pytest.raises(ValueError):
        analisar_dimensoes(df)
    with pytest.raises(ValueError):
        analisar_medidas(df)


from siap.dashboard_cientifico import curvas_teoricas_tri

def test_tri_localizacao_informacao():
    c,s=curvas_teoricas_tri([(2,1)],[-1,1,3])
    assert c.Probabilidade.iloc[1]==pytest.approx(.5)
    assert c.Informacao.iloc[1]==pytest.approx(1)
    assert s.Erro.iloc[1]==pytest.approx(1)
    assert c.Probabilidade.is_monotonic_increasing
    assert c.Informacao.iloc[0]==pytest.approx(c.Informacao.iloc[2])

def test_tri_soma():
    c,s=curvas_teoricas_tri([(1,-1),(2,0),(3,1)])
    np.testing.assert_allclose(c.groupby("Theta").Informacao.sum(),s.Informacao)
    np.testing.assert_allclose(s.Erro,1/np.sqrt(s.Informacao))
    assert c.Probabilidade.between(0,1).all()
    assert (s.Informacao>0).all()

def test_tri_extremos():
    c,s=curvas_teoricas_tri([(3,3),(3,-3)],[-8,8])
    assert np.isfinite(s.to_numpy()).all()
    assert (s.Erro>0).all()

@pytest.mark.parametrize("p,t",[([],None),([(0,0)],None),([(4,0)],None),([(1,4)],None),([(1,float("nan"))],None),([(1,0)],[9]),([(1,0)],[]),([(1,0)],[[0]])])
def test_tri_invalido(p,t):
    with pytest.raises(ValueError):
        curvas_teoricas_tri(p,t)
