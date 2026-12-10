"""Acompanhamento administrativo: contagens e pendências, sem inferência clínica."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Progresso:
    demanda: bool
    registros: int
    aplicacoes: int
    aplicacoes_com_resultados: int
    documentos: int
    documentos_emitidos: int

    @property
    def resultados_completos(self):
        return self.aplicacoes > 0 and self.aplicacoes == self.aplicacoes_com_resultados

    @property
    def documentos_completos(self):
        return self.documentos > 0 and self.documentos == self.documentos_emitidos

    @property
    def pendencias(self):
        avisos = []
        if not self.demanda:
            avisos.append("Demanda não registrada.")
        if not self.registros:
            avisos.append("Nenhum registro de entrevista ou observação.")
        if not self.aplicacoes:
            avisos.append("Nenhuma aplicação registrada.")
        elif not self.resultados_completos:
            avisos.append(f"{self.aplicacoes - self.aplicacoes_com_resultados} aplicação(ões) sem resultados registrados.")
        if not self.documentos:
            avisos.append("Nenhum documento registrado.")
        elif not self.documentos_completos:
            avisos.append(f"{self.documentos - self.documentos_emitidos} documento(s) ainda não emitido(s).")
        return avisos


def calcular(demanda, registros, aplicacoes, estados_documentos):
    """Apenas presença administrativa; não certifica suficiência técnica ou conclusão."""
    estados = list(estados_documentos)
    resultados = list(aplicacoes)
    return Progresso(bool((demanda or "").strip()), len(registros), len(resultados),
                     sum(bool(r) for r in resultados), len(estados),
                     sum(e == "emitido" for e in estados))


ENTRADAS = {"avaliacao": "Avaliação completa", "correcao": "Somente correção",
            "correcao_documento": "Correção e documento", "revisao_documento": "Elaborar ou revisar documento"}


def criar_espaco(s, *, entrada, finalidade_livre=""):
    from . import avaliacoes as av, finalidades
    from .catalogo import ErroValidacao, auditar, hoje
    if entrada not in ENTRADAS or entrada == "avaliacao":
        raise ErroValidacao("Escolha correção, correção e documento ou revisão de documento.")
    finalidade = finalidades.obter_ou_criar_personalizada(s, finalidade_livre.strip() or ENTRADAS[entrada])
    a = av.criar_avaliacao(s, finalidade_id=finalidade.id, faixa_etaria="Não informada", data_inicio=hoje())
    a.fluxo_entrada = entrada
    auditar(s, "abrir_espaco_trabalho", "avaliacao", a.id, entrada=entrada)
    return a
