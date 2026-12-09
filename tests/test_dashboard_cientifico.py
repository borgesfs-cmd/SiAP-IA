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
