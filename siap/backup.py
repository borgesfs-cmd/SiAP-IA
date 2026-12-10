"""Restauração de backup (arquivo JSON gerado por catalogo.exportar_backup).

Segurança:
- Valida formato, versão e tabelas ANTES de apagar qualquer coisa; tudo ocorre numa única transação
  (se algo falhar, nada muda).
- Restaura os dados operacionais, preserva a auditoria existente e recusa regressão do histórico SATEPSI. A chave da API (segredos_cifrados) não está no
  backup e é preservada.
- Recomenda-se baixar um backup do estado atual antes de restaurar (a tela faz isso).
"""

from __future__ import annotations

import base64
import json
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Integer, LargeBinary, delete, func, insert, select, text
from sqlalchemy.orm import Session

from .catalogo import ErroValidacao, auditar
from .models import Base

PRESERVADAS = {"segredos_cifrados"}
VERSOES_ACEITAS = {2}


def _tabelas():
    return [t for t in Base.metadata.sorted_tables if t.name not in PRESERVADAS]


def ler_arquivo(conteudo: bytes) -> dict:
    try:
        dados = json.loads(conteudo.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as erro:
        raise ErroValidacao("O arquivo não é um backup válido do SIAP-IA (JSON ilegível).") from erro
    validar(dados)
    return dados


def validar(dados: dict) -> None:
    if not isinstance(dados, dict) or dados.get("formato") != "siap-ia-backup":
        raise ErroValidacao("O arquivo não é um backup do SIAP-IA.")
    if dados.get("versao_formato") not in VERSOES_ACEITAS:
        raise ErroValidacao("Versão de backup não suportada. Gere um backup novo pela versão atual do sistema.")
    faltando = [t.name for t in _tabelas() if t.name not in dados]
    # Restauração substitutiva: uma tabela ausente nunca equivale a tabela vazia.
    if faltando:
        raise ErroValidacao("Backup incompleto: faltam tabelas essenciais (" + ", ".join(sorted(faltando)) + ").")
    for t in _tabelas():
        if not isinstance(dados[t.name], list):
            raise ErroValidacao(f"Tabela {t.name} malformada no backup.")
        esperadas = {c.name for c in t.columns}
        for registro in dados[t.name]:
            if not isinstance(registro, dict) or set(registro) != esperadas:
                raise ErroValidacao(f"Registro incompleto ou incompatível na tabela {t.name}.")
            try:
                for coluna in t.columns:
                    valor = registro[coluna.name]
                    if valor is None and not coluna.nullable:
                        raise ValueError("campo obrigatório ausente")
                    _converter(coluna, valor)
            except (ValueError, TypeError, KeyError, OverflowError) as erro:
                raise ErroValidacao(f"Valor incompatível na tabela {t.name}.") from erro


def resumo(dados: dict) -> dict[str, int]:
    return {t.name: len(dados.get(t.name, [])) for t in _tabelas()}


def _converter(coluna, valor):
    if valor is None:
        return None
    tipo = coluna.type
    if isinstance(tipo, LargeBinary):
        if not isinstance(valor, dict) or set(valor) != {"base64"}:
            raise ValueError("binário inválido")
        return base64.b64decode(valor["base64"], validate=True)
    if isinstance(tipo, DateTime):
        return datetime.fromisoformat(valor)
    if isinstance(tipo, Date):
        return date.fromisoformat(valor)
    if isinstance(tipo, Boolean):
        return valor if isinstance(valor, bool) else str(valor).lower() in ("1", "true", "t")
    if isinstance(tipo, Integer):
        return int(valor)
    return valor


def restaurar(s: Session, dados: dict) -> dict[str, int]:
    """Substitui o conteúdo do banco pelo backup. Retorna a contagem restaurada por tabela."""
    validar(dados)
    todas = _tabelas()
    auditoria = next(t for t in todas if t.name == "auditoria")
    verificacoes = next(t for t in todas if t.name == "verificacoes_satepsi")

    # Não permitir que uma restauração reverta verificações de conformidade.
    # A comparação usa os valores convertidos pelo mesmo mecanismo de importação.
    def linhas_por_id(tabela):
        linhas = dados.get(tabela.name, [])
        resultado = {}
        for registro in linhas:
            if not isinstance(registro, dict) or "id" not in registro:
                raise ErroValidacao("Registro de histórico inválido no backup.")
            chave = int(registro["id"])
            if chave in resultado:
                raise ErroValidacao("Identificador duplicado no histórico do backup.")
            resultado[chave] = {c.name: _converter(c, registro[c.name])
                               for c in tabela.columns if c.name in registro}
        return resultado

    def canonico(valor):
        if isinstance(valor, datetime):
            from datetime import timezone
            return valor.replace(tzinfo=timezone.utc) if valor.tzinfo is None else valor.astimezone(timezone.utc)
        return valor

    def iguais(atual, anterior):
        return all(c in anterior and canonico(v) == canonico(anterior[c])
                   for c, v in atual.items())

    historico = linhas_por_id(verificacoes)
    for linha in s.execute(select(verificacoes)).mappings():
        if not iguais(linha, historico.get(linha["id"], {})):
            raise ErroValidacao("Restauração bloqueada: o backup não preserva o histórico SATEPSI atual.")

    # Preservar também os vínculos e as identidades que dão sentido à verificação.
    vinculos = next(t for t in todas if t.name == "verificacao_finalidades")
    atuais = {(r["verificacao_id"], r["finalidade_id"])
              for r in s.execute(select(vinculos)).mappings()}
    anteriores = {(int(r["verificacao_id"]), int(r["finalidade_id"]))
                  for r in dados.get(vinculos.name, []) if int(r["verificacao_id"]) in historico}
    ids_atuais = {r[0] for r in s.execute(select(verificacoes.c.id))}
    if atuais != {r for r in anteriores if r[0] in ids_atuais}:
        raise ErroValidacao("Restauração bloqueada: alteração dos vínculos de finalidades SATEPSI.")
    for nome, campos in (("versoes_instrumento", ("instrumento_id", "nome_versao", "edicao", "editora")),
                         ("instrumentos", ("nome",)),
                         ("finalidades", ("nome",))):
        tabela = next(t for t in todas if t.name == nome)
        anteriores_id = linhas_por_id(tabela)
        if nome == "versoes_instrumento":
            ids = {r[0] for r in s.execute(select(verificacoes.c.versao_id))}
        elif nome == "instrumentos":
            versoes = next(t for t in todas if t.name == "versoes_instrumento")
            ids = {r[0] for r in s.execute(select(versoes.c.instrumento_id)
                   .where(versoes.c.id.in_(select(verificacoes.c.versao_id))))}
        else:
            ids = {r[1] for r in atuais}
        for linha in s.execute(select(tabela).where(tabela.c.id.in_(ids))).mappings():
            if not iguais({k: linha[k] for k in campos}, anteriores_id.get(linha["id"], {})):
                raise ErroValidacao("Restauração bloqueada: mudança de identidade associada ao histórico SATEPSI.")

    eventos = linhas_por_id(auditoria)
    existentes = {linha["id"]: linha for linha in s.execute(select(auditoria)).mappings()}
    for chave, linha in existentes.items():
        if chave in eventos and not iguais(linha, eventos[chave]):
            raise ErroValidacao("Restauração bloqueada: conflito no histórico de auditoria.")
    novos_eventos = [linha for chave, linha in eventos.items() if chave not in existentes]
    tabelas = [t for t in todas if t.name != "auditoria"]
    for tabela in reversed(tabelas):
        s.execute(delete(tabela))
    contagem = {}
    for tabela in tabelas:
        linhas = []
        for registro in dados.get(tabela.name, []):
            linhas.append({c.name: _converter(c, registro.get(c.name)) for c in tabela.columns if c.name in registro})
        if linhas:
            s.execute(insert(tabela), linhas)
        contagem[tabela.name] = len(linhas)
    if novos_eventos:
        s.execute(insert(auditoria), novos_eventos)
    contagem["auditoria"] = len(existentes) + len(novos_eventos)
    s.flush()
    if s.bind.dialect.name == "postgresql":  # ajusta as sequências dos ids
        for tabela in todas:
            pk = list(tabela.primary_key.columns)
            if len(pk) == 1 and isinstance(pk[0].type, Integer) and pk[0].autoincrement in (True, "auto"):
                maximo = s.scalar(select(func.max(pk[0]))) or 0
                s.execute(text("SELECT setval(pg_get_serial_sequence(:t, :c), :v, :chamado)"),
                          {"t": tabela.name, "c": pk[0].name, "v": max(maximo, 1), "chamado": maximo > 0})
    auditar(s, "restaurar_backup", "sistema", None, gerado_em=dados.get("gerado_em"),
            registros=sum(contagem.values()))
    return contagem
