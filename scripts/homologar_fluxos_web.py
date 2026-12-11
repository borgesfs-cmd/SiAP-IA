"""Navegador real, arquivos fictícios, banco temporário e HTTPS local exclusivo do CI."""
from datetime import datetime, timedelta, timezone
import ipaddress
import os
from pathlib import Path
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import wave
import urllib.request

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from docx import Document
from PIL import Image
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "artifacts" / "web"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    with TemporaryDirectory(prefix="synapsi-web-ci-") as tmp:
        p = Path(tmp)
        url = "sqlite:///" + str(p / "web.db")
        env = dict(os.environ, SIAP_AMBIENTE="teste", APP_PASSWORD="senha-sintetica-web-exclusiva", DATABASE_URL=url, SYNAPSI_KB_FIXTURE="1")
        os.environ["SIAP_AMBIENTE"] = "teste"
        from siap.db import criar_engine, fabrica_sessoes
        from siap.finalidades import carregar_finalidades_padrao
        engine = criar_engine(url)
        with fabrica_sessoes(engine).begin() as s:
            carregar_finalidades_padrao(s)
            from siap.inventario import carregar_inventario_inicial
            carregar_inventario_inicial(s)
        engine.dispose()
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(datetime.now(timezone.utc)-timedelta(minutes=1))
            .not_valid_after(datetime.now(timezone.utc)+timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
            .sign(key, hashes.SHA256()))
        (p/"key.pem").write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        (p/"cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        Image.new("RGB", (30, 20), "blue").save(p/"desenho.png")
        doc = Document()
        doc.add_paragraph("Texto fictício para revisão do processo.")
        doc.save(p/"revisao.docx")
        with wave.open(str(p/'inquerito.wav'), 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b'\x00\x00' * 800)
        with (OUT/"servidor.log").open("w") as log:
            proc = subprocess.Popen([sys.executable,"-m","uvicorn","scripts.servidor_web_teste:app",
                "--host","127.0.0.1","--port","8877","--ssl-keyfile",str(p/"key.pem"),"--ssl-certfile",str(p/"cert.pem")],
                cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                context = ssl.create_default_context(cafile=str(p/"cert.pem"))
                for _ in range(60):
                    try:
                        with urllib.request.urlopen("https://localhost:8877/api/core/health", context=context,timeout=2) as response:
                            if response.status == 200:
                                break
                    except OSError:
                        time.sleep(1)
                else:
                    raise RuntimeError("Servidor de teste não iniciou.")
                with sync_playwright() as pw:
                    browser = pw.chromium.launch()
                    ctx = browser.new_context(ignore_https_errors=True, viewport={"width":1440,"height":1000})
                    page = ctx.new_page()
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto("https://localhost:8877/operacional")
                    if env.get("SYNAPSI_TESTE_ABERTO") == "1":
                        expect(page.locator("#test-banner")).to_be_visible()
                        expect(page.get_by_label("Senha de acesso",exact=True)).to_have_count(0)
                        expect(page.locator("#logout")).to_be_hidden()
                    else:
                        page.get_by_label("Senha de acesso",exact=True).fill(env["APP_PASSWORD"])
                        page.get_by_role("button",name="Entrar no espaço de trabalho →",exact=True).click()
                    expect(page.get_by_role("heading",name="Mais ciência. Menos complexidade.")).to_be_visible()
                    page.locator('[data-start-mode="correcao"]').first.click()
                    page.locator("#quick-work button").click()
                    expect(page.get_by_role("heading",name="Folhas de respostas, desenhos e outros materiais")).to_be_visible()
                    page.locator('#upload-material [name=categoria]').select_option('desenho')
                    page.locator('#upload-material input[name=arquivo]').set_input_files(str(p/"desenho.png"))
                    page.locator('#upload-material input[type=checkbox]').check()
                    page.locator("#upload-material [type=submit]").click()
                    expect(page.locator("#notice")).to_contain_text("Material salvo")
                    page.get_by_role("button",name="Visualizar imagem",exact=True).click()
                    expect(page.locator(".material-preview img")).to_be_visible()
                    page.locator('[data-work-tab="entrevistas"]').click()
                    page.locator('#upload-material [name=categoria]').select_option('inquerito_audio')
                    htp = page.locator('#upload-material [name=versao_id] option').filter(has_text='HTP').first.get_attribute('value')
                    page.locator('#upload-material [name=versao_id]').select_option(htp)
                    page.locator('#upload-material [name=arquivo]').set_input_files(str(p/'inquerito.wav'))
                    page.locator('#upload-material input[type=checkbox]').check()
                    page.locator('#upload-material [type=submit]').click()
                    expect(page.locator('#notice')).to_contain_text('Material salvo')
                    page.get_by_role('button',name='Ouvir áudio',exact=True).click()
                    expect(page.locator('.material-preview audio')).to_be_visible()
                    page.wait_for_function("document.querySelector('audio').readyState >= 1")
                    page.locator('#upload-material [name=categoria]').select_option('inquerito_transcricao')
                    page.locator('#upload-material [name=versao_id]').select_option(htp)
                    page.locator('#upload-material [name=arquivo]').set_input_files(str(p/'revisao.docx'))
                    page.locator('#preview-transcript').click()
                    expect(page.locator('#upload-material [name=texto]')).to_have_value('Texto fictício para revisão do processo.')
                    page.locator('#upload-material [name=texto]').fill('Inquérito fictício conferido pelo profissional.')
                    page.locator('#upload-material input[type=checkbox]').check()
                    page.locator('#upload-material [type=submit]').click()
                    expect(page.locator('#notice')).to_contain_text('Transcrição revisada adicionada')
                    expect(page.locator('.textblock').filter(has_text='Inquérito fictício conferido')).to_have_count(1)
                    page.locator('[data-work-tab="painel"]').click()
                    expect(page.get_by_role('heading',name='Perfil quantitativo e conferência',exact=True)).to_be_visible()
                    page.locator('#score-data').locator('..').locator('summary').click()
                    page.locator('#score-data [name=instrumento]').fill('Dados fictícios de homologação')
                    page.locator('#score-data [name=medida]').fill('Soma fictícia')
                    page.locator('#score-data [name=respostas]').fill('1;2;3')
                    page.locator('#score-data [name=referencia]').fill('Regra própria sintética')
                    page.locator('#score-data [name=confirmo]').check()
                    page.locator('#score-data [value=salvar]').click()
                    expect(page.locator('#notice')).to_contain_text('Análise salva')
                    expect(page.locator('#dashboard-data')).to_contain_text('Soma fictícia')
                    page.locator('#draw-analysis').locator('..').locator('summary').click()
                    page.locator('#draw-analysis [name=anexo_ids]').first.check()
                    page.locator('#draw-analysis select').first.select_option('casa')
                    page.locator('#draw-analysis [value=preview]').click()
                    expect(page.locator('#drawing-preview')).to_contain_text('Casa–Árvore–Pessoa incompleto')
                    page.locator('#draw-analysis [name=confirmo]').check()
                    page.locator('#draw-analysis [value=salvar]').click()
                    expect(page.locator('#notice')).to_contain_text('Análise salva')
                    page.locator('#clinical-integration').locator('..').locator('summary').click()
                    for name in ['demanda','hipotese','evidencias','divergencias','alternativas','limites','conduta','referencia']:
                        page.locator('#clinical-integration [name='+name+']').fill('Análise autoral fictícia, campo '+name)
                    for name in ['procedimentos', 'correcao', 'analise', 'interpretacao', 'sintese_integrada']:
                        page.locator('#clinical-integration [name=desenvolvimento_'+name+']').fill('Desenvolvimento fictício, etapa '+name)
                    page.locator('#clinical-integration [name=confirmo]').check()
                    page.locator('#clinical-integration button').click()
                    expect(page.locator('#notice')).to_contain_text('Análise salva')
                    page.screenshot(path=str(OUT/'dashboard-integracao.png'),full_page=True)
                    page.locator('[data-open-consultor]').click()
                    expect(page.locator('#kb-login')).to_be_visible()
                    page.locator('#kb-login [name=senha]').fill(env['APP_PASSWORD'])
                    page.locator('#kb-login button').click()
                    expect(page.locator('#kb-consult')).to_be_visible()
                    page.locator('#kb-consult [name=dominio]').select_option('psicometria')
                    page.locator('#kb-consult [name=pergunta]').fill('Como interpretar percentis de memória?')
                    page.locator('#kb-consult [name=confirmo_sinteticos]').check()
                    page.locator('#kb-consult [type=submit]').click()
                    expect(page.locator('#kb-result')).to_contain_text('Percentis representam posição')
                    expect(page.locator('#kb-result')).to_contain_text('Fonte fictícia de psicometria')
                    page.screenshot(path=str(OUT/'consulta-fundamentada.png'),full_page=True)
                    page.locator('#kb-consult [name=pergunta]').fill('Explique astronomia e galáxias')
                    page.locator('#kb-consult [type=submit]').click()
                    expect(page.locator('#kb-result')).to_contain_text('Não encontrei uma ficha revisada')
                    page.locator('#kb-logout').click()
                    expect(page.locator('#kb-login')).to_be_visible()
                    page.locator('#nav [data-page="application"]').click()
                    page.locator('[data-open-eval]').first.click()

                    page.locator('[data-work-tab="correcao"]').click()
                    page.locator('#loose-correction [name=instrumento]').fill("Material fictício")
                    page.locator('#loose-correction [name=resultado]').fill("Observação profissional exclusivamente fictícia.")
                    page.locator('#loose-correction [name=referencia]').fill("Referência fictícia de teste")
                    page.locator('#loose-correction button').click()
                    expect(page.locator("#notice")).to_contain_text("correção salvo")
                    page.locator('.work-tabs [data-work-tab="documentos"]').click()
                    page.locator('#import-doc [name=arquivo]').set_input_files(str(p/"revisao.docx"))
                    page.locator('#preview-import').click()
                    expect(page.locator('#import-doc [name=texto]')).to_have_value("Texto fictício para revisão do processo.")
                    page.locator('#import-doc input[type=checkbox]').check()
                    page.locator('#import-doc [type=submit]').click()
                    expect(page.locator("#notice")).to_contain_text("importado como rascunho")
                    page.screenshot(path=str(OUT/"documento-importado.png"),full_page=True)
                    page.locator('#nav [data-page="evaluations"]').click()
                    page.locator('#new-evaluation [name=finalidade_id]').select_option("outra")
                    page.locator('#new-evaluation [name=finalidade_livre]').fill("Finalidade descrita no teste")
                    page.locator('#new-evaluation button').click()
                    expect(page.locator("#notice")).to_contain_text("Avaliação criada")
                    page.locator('#nav [data-page="documents"]').click()
                    expect(page.get_by_role("heading",name="Relatório Multiprofissional",exact=True)).to_be_visible()
                    page.locator('#nav [data-page="catalog"]').click()
                    expect(page.locator('#new-instrument [name=nome]')).to_be_visible()
                    page.locator('#new-instrument [name=nome]').fill('Instrumento fictício novo')
                    page.locator('#new-instrument [name=nome_versao]').fill('Edição fictícia de teste')
                    page.locator('#new-instrument button').click()
                    expect(page.locator('#notice')).to_contain_text('Instrumento e versão cadastrados')
                    from scripts.popular_modelos import instalar_caso
                    from siap.modelos_demonstracao import modelos
                    def api_modelos(path, body=None):
                        url='https://localhost:8877/api/core'+path
                        response=ctx.request.get(url) if body is None else ctx.request.post(url,data=body)
                        assert response.ok, (path,response.text())
                        return response.json()
                    boot=api_modelos('/bootstrap')
                    fid=next(f['id'] for f in boot['finalidades'] if f['nome']=='Psicodiagnóstico')
                    for m in modelos()[:2]:
                        instalar_caso(api_modelos,m,fid,api_modelos('/avaliacoes'))
                    page.reload()
                    expect(page.get_by_role("heading",name="Mais ciência. Menos complexidade.")).to_be_visible()
                    page.locator('#nav [data-page="models"]').click()
                    expect(page.get_by_role('heading',name='Modelos completos de avaliação',exact=True)).to_be_visible()
                    expect(page.get_by_role('button',name='Explorar avaliação →')).to_have_count(2)
                    page.screenshot(path=str(OUT/'modelos-completos.png'),full_page=True)
                    page.get_by_role('button',name='Explorar avaliação →').first.click()
                    page.locator('[data-work-tab="painel"]').click()
                    expect(page.get_by_role('heading',name='Análise integrada do modelo fictício')).to_be_visible()
                    page.locator('[data-work-tab="documentos"]').click()
                    page.locator('[data-open-doc]').first.click()
                    expect(page.locator('#main')).to_contain_text('DOCUMENTO DEMONSTRATIVO COMPLETO')
                    expect(page.get_by_role('button',name='Marcar como revisado')).to_have_count(0)
                    expect(page.locator('#sections textarea').first).not_to_have_value('')
                    page.screenshot(path=str(OUT/'documento-modelo-completo.png'),full_page=True)
                    page.locator('#nav [data-page="home"]').click()
                    page.screenshot(path=str(OUT/"inicio-desktop.png"),full_page=True)
                    page.set_viewport_size({"width":390,"height":844})
                    page.screenshot(path=str(OUT/"inicio-mobile.png"),full_page=True)
                    assert not errors, errors
                    browser.close()
                print("Fluxos web homologados: entrada direta, imagem, correção, importação, finalidade livre e persistência.")
            finally:
                proc.terminate()
                proc.wait(timeout=10)


if __name__ == "__main__":
    main()
