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


def simular_relacoes(n=150, inclinacao=0.8, ruido=8., seed=42, curvatura=0.):
    """Três variáveis artificiais; X e Z independentes na geração."""
    if type(n) is not int or not 20 <= n <= 2000:
        raise ValueError("Amostra entre 20 e 2000.")
    if type(seed) is not int or not 0 <= seed <= 2**32-1:
        raise ValueError("Semente inválida.")
    if not np.isfinite([inclinacao,ruido,curvatura]).all() or not (-3 <= inclinacao <= 3 and 1 <= ruido <= 30 and -2 <= curvatura <= 2):
        raise ValueError("Parâmetros inválidos.")
    rng=np.random.default_rng(seed)
    x=rng.normal(0,10,n)
    z=rng.normal(0,10,n)
    y=50+inclinacao*x+curvatura*(x*x/10-10)+rng.normal(0,ruido,n)
    return pd.DataFrame({"X":x,"Y":y,"Z":z})


def analisar_relacoes(df):
    """Correlação Pearson/Spearman e mínimos quadrados de Y sobre X."""
    from scipy import stats
    dados=df[["X","Y","Z"]].astype(float)
    if len(dados)<3 or not np.isfinite(dados.to_numpy()).all():
        raise ValueError("São necessários pelo menos três registros completos e finitos.")
    if (dados.nunique()<2).any():
        raise ValueError("Cada variável deve possuir valores distintos.")
    x,y=dados.X,dados.Y
    pearson=stats.pearsonr(x,y)
    spearman=stats.spearmanr(x,y)
    reg=stats.linregress(x,y)
    ajustado=reg.intercept+reg.slope*x
    residuos=y-ajustado
    r={"n":len(dados),"pearson":float(pearson.statistic),
       "spearman":float(spearman.statistic),"inclinacao":float(reg.slope),
       "intercepto":float(reg.intercept),"r2":float(reg.rvalue**2),
       "rmse":float(np.sqrt(np.mean(residuos**2)))}
    return r,dados.assign(Ajustado=ajustado,Residuo=residuos),dados.corr(method="pearson"),dados.corr(method="spearman")


def interpretar_relacoes(r):
    return [
        f"Pearson r = {r['pearson']:.3f} descreve a associação linear; Spearman rho = {r['spearman']:.3f} descreve a associação monotônica por postos. Valores próximos de zero não excluem relações não lineares.",
        f"Na reta ajustada, uma unidade adicional de X corresponde a uma variação estimada de {r['inclinacao']:.3f} unidades de Y, sem implicar causalidade.",
        f"O R² de {100*r['r2']:.1f}% representa a proporção da variação amostral de Y explicada pelo ajuste linear. Não mede acurácia em dados novos.",
        f"O erro quadrático médio em raiz (RMSE) é {r['rmse']:.2f} unidades de Y, calculado na mesma amostra. Examine os resíduos para padrões de curvatura e dispersão não constante.",
        "As observações são artificiais. Não se deve extrapolar a reta além da faixa observada nem inferir características psicológicas de pessoas."
    ]


def simular_medidas(n=250,k=6,carga=.7,seed=42,inverter=False,dois_fatores=False):
    """Indicadores contínuos artificiais; nenhum item de teste real."""
    if type(n) is not int or not 50<=n<=2000 or type(k) is not int or not 4<=k<=12:
        raise ValueError("Use 50–2000 observações e 4–12 indicadores.")
    if type(seed) is not int or not 0<=seed<=2**32-1 or not np.isfinite(carga) or not .1<=carga<=.95:
        raise ValueError("Parâmetros inválidos.")
    rng=np.random.default_rng(seed)
    fatores=rng.normal(size=(n,2))
    grupos=np.arange(k)%2 if dois_fatores else np.zeros(k,dtype=int)
    x=carga*fatores[:,grupos]+np.sqrt(1-carga**2)*rng.normal(size=(n,k))
    if inverter:
        x[:,-1]*=-1
    return pd.DataFrame(x,columns=[f"Indicador {i+1:02d}" for i in range(k)])


def analisar_medidas(df):
    """Reutiliza a implementação TCT existente, com controles explícitos."""
    from siap.estatistica import precisao
    x=df.to_numpy(dtype=float)
    if x.ndim!=2 or x.shape[0]<3 or x.shape[1]<4 or not np.isfinite(x).all():
        raise ValueError("Dados completos e finitos; mínimo de quatro indicadores.")
    if np.any(x.var(axis=0,ddof=1)<=0) or x.sum(axis=1).var(ddof=1)<=1e-12:
        raise ValueError("Variância insuficiente.")
    corr=np.corrcoef(x,rowvar=False)
    if np.linalg.eigvalsh(corr).min()<=1e-10:
        raise ValueError("Matriz de correlações singular ou quase singular.")
    r=precisao(df,list(df.columns))
    omega=r.omega if r.omega is not None and np.isfinite(r.omega) and 0<=r.omega<=1 else None
    dp=float(x.sum(axis=1).std(ddof=1))
    erro=dp*np.sqrt(1-r.alfa) if 0<=r.alfa<=1 else None
    return {"n":r.n,"k":r.k,"alfa":r.alfa,"omega":omega,
            "dp_total":dp,"erro":erro,"alfa_padronizado":r.alfa_padronizado},r.itens,pd.DataFrame(corr,index=df.columns,columns=df.columns)


def interpretar_medidas(r):
    omega="não disponível" if r["omega"] is None else f"{r['omega']:.3f}"
    erro="não calculável com este alfa" if r["erro"] is None else f"{r['erro']:.3f} unidades da soma"
    return [
        f"Alfa = {r['alfa']:.3f}: descreve a consistência interna observada dos indicadores artificiais. Não demonstra validade nem unidimensionalidade.",
        f"Ômega estimado = {omega}. A estimativa existente utiliza um modelo de um fator em indicadores padronizados; sua interpretação depende da adequação desse modelo.",
        f"Erro padrão de medida ilustrativo, baseado no alfa: {erro}. Pressupõe que o alfa seja uma estimativa adequada de precisão da soma.",
        "A correlação indicador-total corrigida relaciona cada indicador à soma dos demais. Valores negativos podem refletir direção invertida ou estrutura diferente; não justificam exclusão automática.",
        "Nenhum limite universal de aprovação é aplicado. Estas medidas artificiais não constituem instrumento psicológico, norma ou avaliação individual."
    ]


def analisar_dimensoes(df, fatores=None, rotacao="varimax"):
    """AFE educacional com análise paralela sem impor retenção mínima de um fator."""
    from siap.estatistica import afe, analise_paralela, kmo, bartlett
    x=df.to_numpy(dtype=float)
    n,k=x.shape
    if n<=k or k<4 or not np.isfinite(x).all() or np.any(x.var(axis=0,ddof=1)<=0):
        raise ValueError("Dados insuficientes ou sem variabilidade.")
    r=np.corrcoef(x,rowvar=False)
    if np.linalg.eigvalsh(r).min()<=1e-10:
        raise ValueError("Matriz de correlações singular ou quase singular.")
    if rotacao not in ("nenhuma","varimax","promax") or (fatores is not None and (type(fatores) is not int or not 1<=fatores<=min(3,k-2))):
        raise ValueError("Configuração fatorial inválida.")
    obs=np.linalg.eigvalsh(r)[::-1]
    par=analise_paralela(n,k)
    sugeridos=0
    for a,b in zip(obs,par):
        if a<=b:
            break
        sugeridos+=1
    escolhido=fatores if fatores is not None else sugeridos
    quadro=pd.DataFrame({"Componente":range(1,k+1),"Observado":obs,"Paralela P95":par})
    km,_=kmo(r)
    qui,p=bartlett(r,n)
    resumo={"kmo":float(km),"bartlett":float(qui),"p":float(p),"sugeridos":sugeridos,"extraidos":escolhido}
    if escolhido==0 or escolhido>min(3,k-2):
        return resumo,quadro,None
    resultado=afe(df,list(df.columns),escolhido,rotacao)
    return resumo,quadro,resultado


def curvas_teoricas_tri(parametros, theta=None):
    """Curvas logísticas 2PL de indicadores inteiramente fictícios (D=1).
    Nenhuma calibração ou estimação de parâmetros individuais é realizada.
    """
    from scipy.special import expit
    p=np.asarray(parametros,dtype=float)
    t=np.linspace(-4,4,161) if theta is None else np.asarray(theta,dtype=float)
    if p.ndim!=2 or p.shape[1]!=2 or not 1<=len(p)<=12 or not np.isfinite(p).all():
        raise ValueError("Informe de um a doze pares teóricos (a,b).")
    if np.any((p[:,0]<.2)|(p[:,0]>3)) or np.any(np.abs(p[:,1])>3):
        raise ValueError("Parâmetros fora dos limites didáticos.")
    if t.ndim!=1 or not 1<=len(t)<=1000 or not np.isfinite(t).all() or np.any(np.abs(t)>8):
        raise ValueError("Grade teórica inválida.")
    prob=expit(p[:,0][None,:]*(t[:,None]-p[:,1][None,:]))
    info=p[:,0][None,:]**2*prob*(1-prob)
    total=info.sum(axis=1)
    nomes=[f"Indicador {j+1:02d}" for j in range(len(p))]
    curvas=pd.DataFrame({"Theta":np.repeat(t,len(p)),"Indicador":np.tile(nomes,len(t)),
                         "Probabilidade":prob.ravel(),"Informacao":info.ravel()})
    soma=pd.DataFrame({"Theta":t,"Informacao":total,"Erro":1/np.sqrt(total)})
    return curvas,soma
