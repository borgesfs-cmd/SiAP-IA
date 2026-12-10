"""Arquivos fictícios: validação, isolamento, revisão e persistência no mesmo banco."""
import base64
from datetime import date
import io
import json
import os
import uuid
from zipfile import ZipFile

from docx import Document
from PIL import Image, PngImagePlugin
import pytest
from sqlalchemy import select

from siap import arquivos_avaliacao as arq, avaliacoes as av, backup, catalogo, documentos as dc, finalidades, fluxo
from siap.models import AnexoAvaliacao, Avaliacao, Finalidade


def docx(text="Texto fictício para revisão profissional."):
    d = Document()
    d.add_paragraph(text)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def png():
    b = io.BytesIO()
    meta = PngImagePlugin.PngInfo()
    meta.add_text("Author", "metadado fictício a remover")
    Image.new("RGB", (20, 15), "blue").save(b, format="PNG", pnginfo=meta)
    return b.getvalue()


def space(s, entrada="correcao"):
    return fluxo.criar_espaco(s, entrada=entrada)


def test_finalidade_livre_reutiliza_sem_duplicar_e_recusa_identificadores(fabrica):
    with fabrica.begin() as s:
        f = finalidades.obter_ou_criar_personalizada(s, "Acompanhamento fictício")
        assert finalidades.obter_ou_criar_personalizada(s, " acompanhamento fictício ").id == f.id
        with pytest.raises(catalogo.ErroValidacao):
            finalidades.obter_ou_criar_personalizada(s, " ")
        with pytest.raises(catalogo.ErroValidacao):
            finalidades.obter_ou_criar_personalizada(s, "pessoa@example.com")


@pytest.mark.parametrize("entrada", ["correcao", "correcao_documento", "revisao_documento"])
def test_entrada_livre_sem_entrevista_perfil_ou_aplicacao(fabrica, entrada):
    with fabrica.begin() as s:
        a = space(s, entrada)
        id = a.id
        assert a.fluxo_entrada == entrada and a.faixa_etaria == "Não informada"
        assert not a.registros and not a.aplicacoes and a.idade is None
        if entrada != "correcao":
            assert dc.criar_documento(s, id, "relatorio").status == "rascunho"
    with fabrica.begin() as s:
        assert s.get(Avaliacao, id).fluxo_entrada == entrada


def test_imagem_preserva_pixels_remove_metadados_e_entra_no_backup(fabrica):
    with fabrica.begin() as s:
        a = space(s)
        x = arq.anexar(s, a.id, conteudo=png(), nome_arquivo="nome-nao-deve-ser-salvo.png",
                       categoria="desenho", confirmo_sem_identificadores=True)
        id, data = x.id, x.conteudo
        assert Image.open(io.BytesIO(data)).size == (20, 15)
        assert "Author" not in Image.open(io.BytesIO(data)).info
        original = catalogo.exportar_backup(s, registrar=False)
        assert original["anexos_avaliacao"][0]["conteudo"]["base64"] == base64.b64encode(data).decode()
        assert "nome-nao-deve-ser-salvo" not in json.dumps(original)
    with fabrica.begin() as s:
        assert arq.carregar(s, id).conteudo == data
        assert arq.listar(s, a.id)[0].id == id
        backup.restaurar(s, original)
    with fabrica.begin() as s:
        assert arq.carregar(s, id).conteudo == data


@pytest.mark.parametrize("content,name", [(b"<html>script</html>","falso.pdf"),
    (b"falso", "falso.png"), (b"falso", "falso.docx"), (b"falso", "script.svg"),
    (b"x" * (arq.LIMITE + 1), "grande.png")])
def test_extensao_nao_substitui_validacao_do_conteudo(content, name):
    with pytest.raises(catalogo.ErroValidacao):
        arq.validar_arquivo(content, name)


def test_docx_recusa_macros_objetos_e_identificadores():
    content = docx()
    out = io.BytesIO(content)
    with ZipFile(out, "a") as z:
        z.writestr("word/embeddings/objeto.bin", b"objeto ficticio")
    with pytest.raises(catalogo.ErroValidacao):
        arq.extrair_texto(out.getvalue(), ".docx")
    with pytest.raises(catalogo.ErroValidacao):
        arq.validar_arquivo(docx("CPF 123.456.789-00"), "material.docx")


def test_importacao_pede_revisao_e_nunca_aprova_automaticamente(fabrica):
    texto = arq.extrair_texto(docx(), ".docx")
    with fabrica.begin() as s:
        a = space(s, "revisao_documento")
        with pytest.raises(catalogo.ErroValidacao):
            arq.importar_documento(s, a.id, tipo="relatorio", texto=texto)
        d = arq.importar_documento(s, a.id, tipo="relatorio_multiprofissional", texto=texto,
                                 confirmo_sem_identificadores=True)
        assert d.status == "rascunho"
        assert any(texto in sec.conteudo for sec in d.secoes)
        assert dc.checar(s, d.id).bloqueios
        dc.marcar_revisado(s, d.id)
        with pytest.raises(catalogo.ErroValidacao):
            dc.aprovar(s, d.id, confirmo_revisao_e_autoria=True)


def test_anexo_nao_pode_ser_vinculado_a_aplicacao_de_outro_caso(fabrica):
    from siap.models import AplicacaoInstrumento
    from siap.inventario import carregar_inventario_inicial
    with fabrica.begin() as s:
        carregar_inventario_inicial(s)
        a, b = space(s), space(s)
        from siap.models import VersaoInstrumento
        versao = s.scalar(select(VersaoInstrumento))
        ap = AplicacaoInstrumento(avaliacao_id=b.id, versao_id=versao.id, data_aplicacao=date.today(),
            modalidade="Individual presencial", observacoes="", satepsi_status_no_registro="nao_verificado", satepsi_motivo_no_registro="Dado exclusivamente fictício de teste")
        s.add(ap)
        s.flush()
        with pytest.raises(catalogo.ErroValidacao, match="não pertence"):
            arq.anexar(s, a.id, conteudo=png(), nome_arquivo="teste.png", categoria="desenho", aplicacao_id=ap.id,
                       confirmo_sem_identificadores=True)


def test_pdf_digitalizado_exige_transcricao_sem_inventar_texto():
    from pypdf import PdfWriter
    pdf = PdfWriter()
    pdf.add_blank_page(width=200, height=200)
    stream = io.BytesIO()
    pdf.write(stream)
    assert arq.extrair_texto(stream.getvalue(), ".pdf") == ""


def test_migracao_e_upload_postgresql_ci():
    raw = os.environ.get("OFICINA_CI_TEST_URL")
    if not raw:
        pytest.skip("Exige o PostgreSQL descartável do CI.")
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url
    from siap.db import criar_engine, fabrica_sessoes
    url = make_url(raw)
    if url.host not in {"localhost", "127.0.0.1"} or url.database != "oficina_ci":
        pytest.skip("Este teste é restrito ao serviço descartável do CI.")
    schema = "arquivos_ci_" + uuid.uuid4().hex
    admin = create_engine(url)
    with admin.begin() as c:
        c.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = None
    try:
        isolated = url.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(hide_password=False)
        engine = criar_engine(isolated)
        with fabrica_sessoes(engine).begin() as s:
            a = space(s)
            x = arq.anexar(s, a.id, conteudo=png(), nome_arquivo="ficticio.png", categoria="desenho", confirmo_sem_identificadores=True)
            id = x.id
        with fabrica_sessoes(engine).begin() as s:
            assert arq.carregar(s, id).tipo == "image/png"
    finally:
        if engine:
            engine.dispose()
        with admin.begin() as c:
            c.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def wav():
    import wave
    b = io.BytesIO()
    with wave.open(b, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b'\x00\x00' * 800)
    return b.getvalue()


def test_audio_de_inquerito_preserva_conteudo_e_contexto_do_htp(fabrica):
    from siap.inventario import carregar_inventario_inicial
    from siap.models import VersaoInstrumento, Instrumento
    with fabrica.begin() as s:
        carregar_inventario_inicial(s)
        htp = s.scalar(select(VersaoInstrumento).join(Instrumento).where(Instrumento.sigla == 'HTP'))
        assert not catalogo.pode_uso_profissional(s, htp.id).liberado
        a = space(s)
        x = arq.anexar(s, a.id, conteudo=wav(), nome_arquivo='audio.wav', categoria='inquerito_audio',
                       versao_id=htp.id, descricao='Casa · trecho 1', confirmo_sem_identificadores=True)
        id = x.id
        assert x.tipo == 'audio/wav' and 'HTP' in x.descricao and 'Casa · trecho 1' in x.descricao
        assert not a.registros  # Anexar não inventa transcrição nem análise.
    with fabrica.begin() as s:
        assert arq.carregar(s, id).conteudo == wav()


@pytest.mark.parametrize('content,name', [(b'falso', 'x.mp3'), (b'falso', 'x.m4a'),
    (b'OggS', 'x.ogg'), (b'falso', 'x.opus'), (wav()[:-100], 'x.wav'), (wav(), 'x.mp3')])
def test_audio_recusa_formato_falso_ou_truncado(content, name):
    with pytest.raises(catalogo.ErroValidacao):
        arq.validar_arquivo(content, name)


def test_transcricao_revisada_e_original_no_mesmo_processo(fabrica):
    with fabrica.begin() as s:
        a = space(s)
        original = docx('Transcrição fictícia original.')
        x = arq.anexar(s, a.id, conteudo=original, nome_arquivo='inquerito.docx',
            categoria='inquerito_transcricao', texto='Transcrição fictícia revisada pelo profissional.',
            descricao='Pessoa', confirmo_sem_identificadores=True)
        assert a.registros[0].tipo == 'Outro'
        assert f'Anexo {x.id}' in a.registros[0].conteudo
        assert 'revisada pelo profissional' in a.registros[0].conteudo
        assert x.conteudo == original


@pytest.mark.parametrize('categoria,content,name,texto', [
    ('inquerito_audio', docx(), 'x.docx', ''),
    ('desenho', wav(), 'x.wav', ''),
    ('entrevista_transcricao', png(), 'x.png', ''),
    ('entrevista_audio', wav(), 'x.wav', 'Texto não deve acompanhar áudio'),
    ('inquerito_transcricao', docx(), 'x.docx', 'pessoa@example.com'),
])
def test_materiais_recusam_categorias_incoerentes_e_texto_identificado(fabrica, categoria, content, name, texto):
    with fabrica.begin() as s:
        a = space(s)
        with pytest.raises(catalogo.ErroValidacao):
            arq.anexar(s, a.id, conteudo=content, nome_arquivo=name, categoria=categoria,
                       texto=texto, confirmo_sem_identificadores=True)
