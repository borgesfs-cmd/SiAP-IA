"""Laboratório didático: exclusivamente medidas numéricas artificiais."""
import numpy as np
import pandas as pd

def simular(n=200, seed=42, ausentes=0, assimetria=False):
    if type(n) is not int or not 20 <= n <= 2000:
        raise ValueError("Amostra entre 20 e 2000.")
    if type(seed) is not int or not 0 <= seed <= 2**32-1:
        raise ValueError("Semente inválida.")
    if not 0 <= ausentes <= 30:
        raise ValueError("Ausência entre 0 e 30%.")
    rng = np.random.default_rng(seed)
    x = rng.lognormal(3.6,.6,n) if assimetria else rng.normal(50,10,n)
    k = int(n*ausentes/100)
    x[rng.choice(n,k,replace=False)] = np.nan
    return pd.DataFrame({"medida":x})

def resumir(df):
    x = df["medida"].replace([np.inf,-np.inf],np.nan).dropna()
    n = len(x)
    if n < 2:
        raise ValueError("São necessários dois valores finitos.")
    q1,q3 = x.quantile([.25,.75])
    iqr = q3-q1
    flags = (x < q1-1.5*iqr) | (x > q3+1.5*iqr)
    return {"total":len(df),"validos":n,"ausentes":len(df)-n,
            "media":float(x.mean()),"mediana":float(x.median()),
            "dp":float(x.std(ddof=1)),"q1":float(q1),"q3":float(q3),
            "min":float(x.min()),"max":float(x.max()),"atipicos":int(flags.sum())}

def interpretar(r):
    return [
        f"Dos {r['total']} valores simulados, {r['validos']} entraram nos cálculos; {r['ausentes']} foram excluídos por ausência ou valor não finito.",
        f"A média é {r['media']:.2f}. A mediana é {r['mediana']:.2f}: metade dos valores fica de cada lado, admitindo empates.",
        f"O desvio padrão amostral é {r['dp']:.2f} unidades. Ele expressa a dispersão em torno da média.",
        f"A metade central dos valores está entre os quartis {r['q1']:.2f} e {r['q3']:.2f}. A regra de 1,5 vezes a amplitude interquartil sinalizou {r['atipicos']} valores para inspeção, não para exclusão automática.",
    ]
