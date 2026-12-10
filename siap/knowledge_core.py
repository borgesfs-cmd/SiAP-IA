"""Recuperação lexical privada de notas autorais revisadas; sem LLM ou anexos."""
from sqlalchemy import text

def recuperar(conn, consulta, limite=5):
    consulta = consulta.strip()
    if not 2 <= len(consulta) <= 200 or type(limite) is not int or not 1 <= limite <= 10:
        raise ValueError("Consulta inválida.")
    # Falha fechada: não permitir execução como proprietário ou ingestão.
    access = conn.execute(text("""SELECT current_database() AS db,
        current_user AS usuario,
        has_table_privilege(current_user, 'synapsi_kb.referencias_revisadas', 'SELECT') AS leitura,
        has_table_privilege(current_user, 'synapsi_kb.fontes', 'SELECT') AS fontes,
        has_table_privilege(current_user, 'synapsi_kb.anexos', 'SELECT') AS anexos,
        has_any_column_privilege(current_user, 'synapsi_kb.anexos', 'SELECT') AS colunas_anexos,
        has_any_column_privilege(current_user, 'synapsi_kb.fontes', 'SELECT') AS colunas_fontes
        """)).mappings().one()
    if (access["db"] != "synapsi_knowledge" or not access["leitura"]
        or access["fontes"] or access["anexos"] or access["colunas_anexos"]
        or access["colunas_fontes"] or access["usuario"] in ("neondb_owner", "synapsi_kb_ingest")):
        raise RuntimeError("Papel de leitura restrita obrigatório.")
    rows = conn.execute(text("""WITH q AS (SELECT plainto_tsquery('portuguese', :q) AS query)
        SELECT id, titulo, autores, edicao, categoria, url, notas, revisado_em,
        ts_rank_cd(to_tsvector('portuguese', titulo || ' ' || autores || ' ' || notas), q.query) AS relevancia
        FROM synapsi_kb.referencias_revisadas CROSS JOIN q
        WHERE to_tsvector('portuguese', titulo || ' ' || autores || ' ' || notas) @@ q.query
        ORDER BY relevancia DESC, id LIMIT :n"""), {"q":consulta,"n":limite}).mappings().all()
    return [{"id":str(r["id"]), "titulo":r["titulo"], "autores":r["autores"],
             "edicao":r["edicao"], "categoria":r["categoria"], "url":r["url"],
             "nota":r["notas"], "revisado_em":r["revisado_em"].isoformat(),
             "relevancia":float(r["relevancia"])} for r in rows]
