"""Análise de conteúdo demonstrativa, isolada de registros reais."""
import numpy as np
import pandas as pd

CODIGOS={"Clareza":"Explicações e instruções compreensíveis.",
         "Prática":"Exercícios e aplicação de conceitos.",
         "Tempo":"Ritmo, duração e disponibilidade.",
         "Colaboração":"Troca de ideias e trabalho conjunto."}
# Unidades inteiramente inventadas para ensino metodológico.
CORPUS=(
 ("U01","Os exemplos ajudaram a entender as instruções.",("Clareza","Prática")),
 ("U02","O exercício em grupo permitiu trocar ideias.",("Prática","Colaboração")),
 ("U03","Precisava de mais tempo para terminar a tarefa.",("Tempo",)),
 ("U04","A explicação foi clara, mas o ritmo foi rápido.",("Clareza","Tempo")),
 ("U05","A discussão em dupla trouxe novas ideias.",("Colaboração",)),
 ("U06","Repetir os exercícios ajudou a compreender o conceito.",("Prática","Clareza")),
 ("U07","O tempo reservado à discussão foi suficiente.",("Tempo","Colaboração")),
 ("U08","As instruções estavam organizadas.",("Clareza",)),
)

def exemplo():
    return {uid:list(cods) for uid,_,cods in CORPUS}

def matriz(codificacao):
    ids=[u[0] for u in CORPUS]
    if set(codificacao)!=set(ids):
        raise ValueError("Todas as unidades fictícias devem estar presentes.")
    linhas=[]
    for uid in ids:
        cods=codificacao[uid]
        if not isinstance(cods,(list,tuple,set)) or not set(cods)<=set(CODIGOS):
            raise ValueError("Categoria fora do livro de códigos.")
        linhas.append([int(c in cods) for c in CODIGOS])
    return pd.DataFrame(linhas,index=ids,columns=list(CODIGOS),dtype=int)

def analisar(a,b):
    x,y=matriz(a),matriz(b)
    freq=x.sum().rename_axis("Categoria").reset_index(name="Unidades")
    co=x.T@x
    linhas=[]
    for c in CODIGOS:
        u,v=x[c],y[c]
        po=float((u==v).mean())
        pe=float(u.mean()*v.mean()+(1-u.mean())*(1-v.mean()))
        kappa=None if np.isclose(pe,1) else (po-pe)/(1-pe)
        linhas.append({"Categoria":c,"Concordancia":po,"Kappa":kappa,
                       "Divergencias":int((u!=v).sum())})
    evidencias=[]
    for uid,texto,_ in CORPUS:
        for c in CODIGOS:
            if x.loc[uid,c] or y.loc[uid,c]:
                evidencias.append({"Unidade":uid,"Trecho":texto,"Categoria":c,
                                   "A":bool(x.loc[uid,c]),"B":bool(y.loc[uid,c])})
    return freq,co,pd.DataFrame(linhas),pd.DataFrame(evidencias,columns=["Unidade","Trecho","Categoria","A","B"])
