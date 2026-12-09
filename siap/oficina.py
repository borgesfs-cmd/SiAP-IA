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
        s=next((s for s in self.sessoes() if s["id"]==id), None)
        if not s or len(set(concluidas))!=len(concluidas) or any(a not in s["atividades"] for a in concluidas):
            raise ValueError("Atividade inválida.")
        s["concluidas"]=list(concluidas)
        return self._gravar("sessoes", s)
