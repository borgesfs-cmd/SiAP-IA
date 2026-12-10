"""Browser smoke test of the actual Streamlit application, with synthetic data only."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "artifacts" / "visual"
OUT.mkdir(parents=True, exist_ok=True)
with TemporaryDirectory(prefix="synapsi-visual-") as tmp:
    env = dict(os.environ, SIAP_AMBIENTE="teste", APP_PASSWORD="senha-sintetica-homologacao", DATABASE_URL="sqlite:///" + str(Path(tmp)/"main.db"),
               OFICINA_SQLITE_PATH=str(Path(tmp)/"oficina.db"))
    for k in ("OFICINA_DATABASE_URL", "OFICINA_EXIGIR_REMOTO"):
        env.pop(k, None)
    with (OUT/"streamlit.log").open("w") as log:
        proc = subprocess.Popen([sys.executable,"-m","streamlit","run","app.py",
            "--server.headless=true","--server.address=127.0.0.1","--server.port=8765",
            "--browser.gatherUsageStats=false"], cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(60):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:8765/_stcore/health",timeout=2) as r:
                        if r.status==200:
                            break
                except OSError:
                    time.sleep(1)
            else:
                raise RuntimeError("Streamlit health check failed")
            with sync_playwright() as p:
                browser=p.chromium.launch()
                page=browser.new_page(viewport={"width":1440,"height":900})
                page.goto("http://127.0.0.1:8765/")
                page.get_by_label("Senha de acesso",exact=True).fill("senha-sintetica-homologacao")
                page.get_by_role("button",name="Entrar",exact=True).click()
                expect(page.get_by_role("heading",name="Área de trabalho",exact=True)).to_be_visible(timeout=60000)
                expect(page.get_by_role("button",name="Nova sessão individual")).to_be_visible()
                expect(page.get_by_role("button",name="Nova sessão coletiva")).to_be_visible()
                page.screenshot(path=str(OUT/"01-inicio-desktop.png"),full_page=True)
                page.get_by_role("button",name="Criar bateria educacional").click()
                expect(page.get_by_role("heading",name="Baterias e sessões",exact=True)).to_be_visible(timeout=30000)
                expect(page.get_by_role("button",name="Criar bateria",exact=True)).to_be_visible()
                page.screenshot(path=str(OUT/"02-baterias-desktop.png"),full_page=True)
                page.get_by_text("Sessões",exact=True).click()
                expect(page.get_by_text("Crie uma bateria educacional para esta modalidade",exact=False)).to_be_visible(timeout=30000)
                page.screenshot(path=str(OUT/"03-sessoes-desktop.png"),full_page=True)
                page.set_viewport_size({"width":390,"height":844})
                expect(page.get_by_role("heading",name="Baterias e sessões",exact=True)).to_be_visible()
                page.screenshot(path=str(OUT/"04-sessoes-mobile.png"),full_page=True)
                assert not page.locator('[data-testid="stException"]').count()
                browser.close()
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
print("Browser smoke checks completed; screenshots in artifacts/visual.")
