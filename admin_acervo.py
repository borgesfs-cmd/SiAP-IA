"""Ferramenta administrativa local separada. Não publicar na Vercel nem no app público."""
import getpass
import hmac
import os
import uuid
from pathlib import Path

from siap.acervo_privado import cadastrar, conectar, revisar, buscar, LIMITE


def main():
    senha=os.environ.get("SYNAPSI_KB_ADMIN_PASSWORD")
    if not senha or not hmac.compare_digest(getpass.getpass("Senha administrativa: "),senha):
        raise SystemExit("Acesso indisponível.")
    acao=input("1 Cadastro / 2 Revisão / 3 Busca de referências: ").strip()
    if acao=="3":
        engine=conectar()
        with engine.connect() as conn:
            for row in buscar(conn,input("Termo: ")):
                print(row["id"],row["titulo"],row["autores"],row["edicao"])
        return
    if acao not in {"1","2"}:
        raise SystemExit("Opção inválida.")
    engine=conectar(escrita=True)
    with engine.begin() as conn:
        if acao=="2":
            fid=uuid.UUID(input("ID da fonte pendente: "))
            ok=input("Conferiu procedência, direitos e notas? Digite SIM: ")=="SIM"
            revisar(conn,fid,ok)
            print("Revisão registrada.")
            return
        titulo=input("Título: ")
        autores=input("Autores: ")
        edicao=input("Ano/edição: ")
        categoria=input("Categoria (norma/bibliografia/manual_referencia/metodologia/material_proprio): ")
        direitos=input("Direitos (metadados/proprio/dominio_publico/licenca_autorizada): ")
        url=input("URL HTTPS (opcional): ")
        notas=input("Notas autorais de pesquisa (sem conteúdo protegido ou dados de casos): ")
        ok=input("Confirma autorização de uso, ausência de conteúdo restrito e dados pessoais? Digite SIM: ")=="SIM"
        if not ok:
            raise SystemExit("Cadastro cancelado.")
        caminho=input("Caminho de anexo autorizado, se houver (vazio para ignorar): ").strip()
        arquivo=None
        if caminho:
            p=Path(caminho)
            with p.open("rb") as f:
                dados=f.read(LIMITE+1)
            arquivo=(p.name,dados)
        fid=cadastrar(conn,titulo=titulo,autores=autores,edicao=edicao,categoria=categoria,direitos=direitos,notas=notas,url=url,arquivo=arquivo,autorizacao=ok)
        print("Fonte cadastrada como pendente:",fid)


if __name__=="__main__":
    main()
