"""Migração explícita de implantação, usando o mesmo esquema do Streamlit."""
from siap.db import criar_engine, database_url, fabrica_sessoes
from siap.finalidades import carregar_finalidades_padrao
from siap.inventario import carregar_inventario_inicial


def main():
    engine = criar_engine(database_url())
    try:
        with fabrica_sessoes(engine).begin() as s:
            carregar_finalidades_padrao(s)
            carregar_inventario_inicial(s)
        print("Banco Synapsi atualizado e inventário preservado.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
