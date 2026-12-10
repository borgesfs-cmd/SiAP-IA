"""Armazenamento de exercícios fictícios, isolado dos registros de avaliação."""
import json
import sqlite3
from pathlib import Path
from uuid import uuid4
from contextlib import closing

ATIVIDADES = ("Planejamento metodológico", "Consulta bibliográfica", "Organização de materiais", "Registro de atividades", "Revisão metodológica")
MODOS = ("Individual", "Coletiva")

class Oficina:
    def __init__(self, caminho="data/oficina_educacional.db"):
        self.caminho = caminho
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(caminho)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS modelos (id TEXT PRIMARY KEY, dados TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS sessoes (id TEXT PRIMARY KEY, dados TEXT NOT NULL)")

    def _listar(self, tabela):
        if tabela not in ("modelos", "sessoes"):
            raise ValueError("Tabela inválida")
        with closing(sqlite3.connect(self.caminho)) as db:
            return [json.loads(r[0]) for r in db.execute(f"SELECT dados FROM {tabela} ORDER BY rowid DESC")]

    def _gravar(self, tabela, dado):
        if tabela not in ("modelos", "sessoes"):
            raise ValueError("Tabela inválida")
        with closing(sqlite3.connect(self.caminho)) as db, db:
            db.execute(f"INSERT INTO {tabela} VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET dados=excluded.dados", (dado["id"], json.dumps(dado, ensure_ascii=False)))
        return dado

    def modelos(self):
        return self._listar("modelos")

    def sessoes(self):
        return self._listar("sessoes")

    def criar(self, modo, atividades, anterior=None):
        if not isinstance(atividades, (list, tuple)) or any(not isinstance(a, str) for a in atividades):
            raise ValueError("Atividades inválidas.")
        if modo not in MODOS or not atividades or any(a not in ATIVIDADES for a in atividades) or len(set(atividades)) != len(atividades):
            raise ValueError("Selecione uma modalidade e atividades válidas.")
        if anterior is not None and not any(m["id"] == anterior for m in self.modelos()):
            raise ValueError("Versão anterior inexistente.")
        return self._gravar("modelos", dict(id=str(uuid4()), modo=modo, atividades=list(atividades), anterior=anterior, origem="sintetica"))

    def duplicar(self, id):
        m=next((m for m in self.modelos() if m["id"]==id), None)
        if not m:
            raise ValueError("Modelo inexistente.")
        return self.criar(m["modo"], m["atividades"], id)

    def sessao(self, modelo, quantidade):
        m=next((m for m in self.modelos() if m["id"]==modelo), None)
        if not m or type(quantidade) is not int or not 1 <= quantidade <= 100 or (m["modo"]=="Individual" and quantidade!=1) or (m["modo"]=="Coletiva" and quantidade<2):
            raise ValueError("Modelo ou quantidade incompatível.")
        return self._gravar("sessoes", dict(id=str(uuid4()), modelo=modelo, modo=m["modo"], participantes=[f"SIM-{i:03}" for i in range(1, quantidade+1)], atividades=m["atividades"], concluidas=[], origem="sintetica"))

    def progresso(self, id, concluidas):
        if not isinstance(concluidas, (list, tuple)) or any(not isinstance(a, str) for a in concluidas):
            raise ValueError("Atividades inválidas.")
        s=next((s for s in self.sessoes() if s["id"]==id), None)
        if not s or len(set(concluidas))!=len(concluidas) or any(a not in s["atividades"] for a in concluidas):
            raise ValueError("Atividade inválida.")
        s["concluidas"]=list(concluidas)
        return self._gravar("sessoes", s)


class OficinaPostgres(Oficina):
    """Repositório dedicado; requer URL exclusiva de um banco educacional."""
    def __init__(self, url):
        from sqlalchemy import create_engine, text
        from sqlalchemy.engine import make_url
        if url.startswith(("postgres://", "postgresql://")):
            url = "postgresql+psycopg://" + url.split("://", 1)[1]
        parsed = make_url(url)
        if parsed.drivername != "postgresql+psycopg":
            raise ValueError("Configure um PostgreSQL dedicado à oficina.")
        self.engine = create_engine(parsed, pool_pre_ping=True, hide_parameters=True)
        try:
            with self.engine.begin() as db:
                db.execute(text("CREATE TABLE IF NOT EXISTS synapsi_oficina_modelos (id TEXT PRIMARY KEY, dados TEXT NOT NULL, criado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)"))
                db.execute(text("CREATE TABLE IF NOT EXISTS synapsi_oficina_sessoes (id TEXT PRIMARY KEY, dados TEXT NOT NULL, criado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)"))
        except Exception:
            self.engine.dispose()
            raise

    def _listar(self, tabela):
        from sqlalchemy import text
        if tabela not in ("modelos", "sessoes"):
            raise ValueError("Tabela inválida.")
        with self.engine.connect() as db:
            return [json.loads(r[0]) for r in db.execute(text(f"SELECT dados FROM synapsi_oficina_{tabela} ORDER BY criado DESC, id"))]

    def _gravar(self, tabela, dado):
        from sqlalchemy import text
        if tabela not in ("modelos", "sessoes"):
            raise ValueError("Tabela inválida.")
        with self.engine.begin() as db:
            db.execute(text(f"INSERT INTO synapsi_oficina_{tabela} (id, dados) VALUES (:id, :dados) ON CONFLICT(id) DO UPDATE SET dados=excluded.dados"), {"id": dado["id"], "dados": json.dumps(dado, ensure_ascii=False)})
        return dado


def abrir_oficina(url=None, caminho="data/oficina_educacional.db", exigir_remoto=False):
    """Não alterna para SQLite se a conexão remota configurada falhar."""
    if url:
        return OficinaPostgres(url)
    if exigir_remoto:
        raise ValueError("Configure OFICINA_DATABASE_URL para armazenamento permanente.")
    return Oficina(caminho)
