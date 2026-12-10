"""Servidor exclusivo dos testes de navegador, limitado a dados fictícios."""
import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from siap.web_api import app as api_app

if os.environ.get("SIAP_AMBIENTE") != "teste":
    raise RuntimeError("Servidor permitido apenas no ambiente de teste.")
if os.environ.get("SYNAPSI_KB_FIXTURE") == "1":
    from siap import consultoria_acervo
    from tests.test_consultoria_acervo import fonte
    consultoria_acervo.ler_fontes = lambda: [fonte()]
ROOT = Path(__file__).resolve().parent.parent
public_app = FastAPI()


@public_app.get("/")
@public_app.get("/operacional")
def inicio_teste():
    return FileResponse(ROOT / "web" / "operacional.html")


public_app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
public_app.mount("/", StaticFiles(directory=ROOT / "web"), name="web")


async def app(scope, receive, send):
    target = api_app if scope.get("path", "").startswith("/api/core") else public_app
    await target(scope, receive, send)
