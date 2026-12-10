"""Laboratório de aprendizado de máquina em funções matemáticas artificiais."""
import numpy as np
import pandas as pd
from numpy.polynomial import Polynomial

GRAUS=(1,2,3,5,9)

def _ajustar(x,y,grau):
    return Polynomial.fit(x,y,grau,domain=[-3.,3.])

def _rmse(y,p):
    return float(np.sqrt(np.mean((y-p)**2)))

def experimento(n=150,ruido=1.,seed=42,forma="Curva"):
    if type(n) is not int or not 60<=n<=1000 or type(seed) is not int or not 0<=seed<=2**32-1:
        raise ValueError("Tamanho ou semente inválidos.")
    if not np.isfinite(ruido) or not .1<=ruido<=5 or forma not in ("Reta","Curva"):
        raise ValueError("Parâmetros inválidos.")
    rng=np.random.default_rng(seed)
    x=rng.uniform(-3,3,n)
    y=2*x+(0.8*x*x if forma=="Curva" else 0)+rng.normal(0,ruido,n)
    ordem=rng.permutation(n)
    nt=int(n*.25)
    teste,treino=ordem[:nt],ordem[nt:]
    folds=np.array_split(treino,5)
    linhas=[]
    modelos={}
    for g in GRAUS:
        erros=[]
        for i,val in enumerate(folds):
            tr=np.concatenate([f for j,f in enumerate(folds) if j!=i])
            m=_ajustar(x[tr],y[tr],g)
            erros.append(_rmse(y[val],m(x[val])))
        m=_ajustar(x[treino],y[treino],g)
        modelos[g]=m
        linhas.append({"Grau":g,"RMSE treino":_rmse(y[treino],m(x[treino])),
                       "RMSE CV":float(np.mean(erros)),"DP CV":float(np.std(erros,ddof=1))})
    tabela=pd.DataFrame(linhas)
    melhor=int(tabela.loc[tabela["RMSE CV"].idxmin(),"Grau"])
    m=modelos[melhor]
    pred=m(x[teste])
    resultado={"grau":melhor,"rmse_teste":_rmse(y[teste],pred),
               "mae_teste":float(np.mean(np.abs(y[teste]-pred))),
               "n_treino":len(treino),"n_teste":len(teste),
               "rmse_baseline":_rmse(y[teste],np.mean(y[treino]))}
    dados=pd.DataFrame({"ID":np.arange(n),"X":x,"Y":y,"Particao":np.where(np.isin(np.arange(n),teste),"Teste","Treino")})
    grade=np.linspace(-3,3,201)
    curvas=pd.DataFrame([{"X":v,"Grau":str(g),"Estimativa":float(modelos[g](v))} for g in GRAUS for v in grade])
    return tabela,resultado,dados,curvas
