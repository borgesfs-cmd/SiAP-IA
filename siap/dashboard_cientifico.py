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


def comparar_simulacao(n_a=60, n_b=60, delta=5., dp_a=10., dp_b=10., seed=42, confianca=.95):
    """Comparação Welch de duas amostras normais artificiais independentes."""
    from scipy import stats
    if any(type(n) is not int or not 10 <= n <= 1000 for n in (n_a,n_b)):
        raise ValueError("Amostras entre 10 e 1000.")
    if type(seed) is not int or not 0 <= seed <= 2**32-1:
        raise ValueError("Semente inválida.")
    if not np.isfinite([delta,dp_a,dp_b,confianca]).all() or not (-30 <= delta <= 30 and 1 <= dp_a <= 30 and 1 <= dp_b <= 30 and .80 <= confianca <= .99):
        raise ValueError("Parâmetros de simulação inválidos.")
    rng=np.random.default_rng(seed)
    a=rng.normal(50,dp_a,n_a)
    b=rng.normal(50+delta,dp_b,n_b)
    ma,mb=float(a.mean()),float(b.mean())
    va,vb=float(a.var(ddof=1)),float(b.var(ddof=1))
    u,v=va/n_a,vb/n_b
    se=np.sqrt(u+v)
    gl=(u+v)**2/(u*u/(n_a-1)+v*v/(n_b-1))
    dif=mb-ma
    t=dif/se
    p=2*stats.t.sf(abs(t),gl)
    margem=stats.t.ppf((1+confianca)/2,gl)*se
    r={"n_a":n_a,"n_b":n_b,"media_a":ma,"media_b":mb,"dif":dif,
       "ic_inf":float(dif-margem),"ic_sup":float(dif+margem),"p":float(p),
       "gl":float(gl),"t":float(t),"confianca":confianca,"delta_gerador":delta,
       "dp_a":float(np.sqrt(va)),"dp_b":float(np.sqrt(vb))}
    df=pd.DataFrame({"Grupo":["A"]*n_a+["B"]*n_b,"Medida":np.concatenate((a,b))})
    return df,r


def interpretar_comparacao(r):
    nivel=100*r["confianca"]
    inclui_zero=r["ic_inf"] <= 0 <= r["ic_sup"]
    return [
        f"A diferença observada (B menos A) é {r['dif']:.2f} unidades; o intervalo de confiança de {nivel:.0f}% vai de {r['ic_inf']:.2f} a {r['ic_sup']:.2f}.",
        "O intervalo inclui zero: os dados não permitem afastar uma diferença nula neste nível de confiança." if inclui_zero else "O intervalo não inclui zero: os dados simulados são incompatíveis com diferença nula neste nível, sob as premissas do método.",
        f"O valor-p bilateral é {r['p']:.4g}. Ele representa a probabilidade, supondo médias iguais e as premissas do teste, de um resultado ao menos tão extremo quanto o observado; não é a probabilidade de a hipótese nula ser verdadeira.",
        "Significância estatística não demonstra importância prática. Um intervalo de confiança não atribui probabilidade ao parâmetro fixo após observar os dados.",
    ]


def magnitude(r, limite):
    """Magnitude descritiva B−A e comparação com margem didática pré-especificada."""
    from scipy.special import gammaln
    if not np.isfinite(limite) or limite <= 0:
        raise ValueError("A margem deve ser positiva e finita.")
    na,nb=r["n_a"],r["n_b"]
    va,vb=r["dp_a"]**2,r["dp_b"]**2
    gl=na+nb-2
    dp=np.sqrt(((na-1)*va+(nb-1)*vb)/gl)
    d=r["dif"]/dp if dp>0 else None
    j=np.exp(gammaln(gl/2)-.5*np.log(gl/2)-gammaln((gl-1)/2))
    g=float(j*d) if d is not None else None
    lo,hi=r["ic_inf"],r["ic_sup"]
    if lo>limite or hi< -limite:
        leitura="O intervalo está inteiramente além da margem em uma direção."
    elif lo>=-limite and hi<=limite:
        leitura="O intervalo está inteiramente dentro da margem ilustrativa."
    else:
        leitura="O intervalo cruza uma fronteira da margem; a relevância permanece incerta."
    return {"d":d,"g":g,"dp_combinado":float(dp),"margem":limite,"leitura":leitura}
