import pytest
import numpy as np
from siap.qualitativo_educacional import CODIGOS,CORPUS,exemplo,matriz,analisar

def test_frequencia_e_coocorrencia():
    a=exemplo()
    freq,co,ac,evid=analisar(a,a)
    assert freq.set_index("Categoria").Unidades.to_dict()=={"Clareza":4,"Prática":3,"Tempo":3,"Colaboração":3}
    assert co.loc["Clareza","Prática"]==2
    assert co.loc["Prática","Clareza"]==2
    assert np.array_equal(np.diag(co),freq.Unidades)
    assert len(evid)==13
    assert (ac.Kappa==1).all()

def test_divergencia_e_kappa():
    a,b=exemplo(),exemplo()
    b["U01"].remove("Clareza")
    _,_,ac,evid=analisar(a,b)
    r=ac.set_index("Categoria").loc["Clareza"]
    assert r.Concordancia==pytest.approx(7/8)
    assert r.Kappa==pytest.approx(.75)
    assert r.Divergencias==1
    d=evid.loc[evid.A!=evid.B]
    assert len(d)==1 and d.iloc[0].Unidade=="U01"
    assert d.iloc[0].Trecho==CORPUS[0][1]

def test_kappa_indefinido():
    a={uid:[] for uid,_,_ in CORPUS}
    _,_,ac,evid=analisar(a,a)
    assert ac.Kappa.isna().all()
    assert evid.empty
    assert (ac.Concordancia==1).all()

@pytest.mark.parametrize("tipo",["unidade","categoria","tipo"])
def test_codificacao_invalida(tipo):
    a=exemplo()
    if tipo=="unidade": a.pop("U01")
    elif tipo=="categoria": a["U01"]=["Outro"]
    else: a["U01"]="Clareza"
    with pytest.raises(ValueError):
        matriz(a)

def test_sem_duplicacao():
    a=exemplo()
    a["U01"].append("Clareza")
    assert matriz(a).loc["U01","Clareza"]==1
