"""Importação local de textos e guarda privada de materiais produzidos na avaliação."""
from __future__ import annotations

import hashlib
import io
import math
from pathlib import PurePath
import warnings
from zipfile import BadZipFile, ZipFile

from sqlalchemy import select
from sqlalchemy.orm import undefer

from . import avaliacoes as av, documentos as dc
from .catalogo import ErroValidacao, auditar
from .models import AnexoAvaliacao, AplicacaoInstrumento

LIMITE = 3_000_000
LIMITE_TEXTO = 80_000
CATEGORIAS = {"folha_respostas": "Folha de respostas", "desenho": "Desenho",
              "analise_grafica": "Material gráfico", "outro": "Outro material",
              "entrevista_audio": "Áudio de entrevista", "entrevista_transcricao": "Transcrição de entrevista",
              "inquerito_audio": "Áudio de inquérito", "inquerito_transcricao": "Transcrição de inquérito"}
AUDIO = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".wav": "audio/wav",
         ".ogg": "audio/ogg", ".opus": "audio/ogg"}
TIPOS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".webp": "image/webp", ".pdf": "application/pdf",
         ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
TIPOS.update(AUDIO)


def validar_audio(conteudo, ext):
    """Confere o contêiner e a extensão, sem transcrição nem interpretação."""
    from mutagen.mp3 import MP3
    from mutagen.mp4 import MP4
    from mutagen.wave import WAVE
    from mutagen.oggopus import OggOpus
    from mutagen.oggvorbis import OggVorbis
    parsers = {".mp3": (MP3,), ".m4a": (MP4,), ".wav": (WAVE,),
               ".ogg": (OggOpus, OggVorbis), ".opus": (OggOpus,)}
    for parser in parsers[ext]:
        try:
            audio = parser(io.BytesIO(conteudo))
            if not math.isfinite(audio.info.length) or audio.info.length <= 0:
                continue
            if ext == ".wav":
                import wave
                with wave.open(io.BytesIO(conteudo), "rb") as w:
                    if len(w.readframes(w.getnframes())) != w.getnframes() * w.getnchannels() * w.getsampwidth():
                        continue
            return conteudo, ext, AUDIO[ext]
        except Exception:
            continue
    raise ErroValidacao("Áudio inválido. Use MP3, M4A, WAV, OGG ou OPUS válido e de até 3 MB.")


def _limite(conteudo):
    if not isinstance(conteudo, bytes) or not conteudo or len(conteudo) > LIMITE:
        raise ErroValidacao("Selecione um arquivo de até 3 MB.")


def extrair_texto(conteudo: bytes, extensao: str) -> str:
    """Sem OCR ou envio a IA. Arquivos digitalizados seguem para transcrição manual."""
    _limite(conteudo)
    try:
        if extensao == ".docx":
            with ZipFile(io.BytesIO(conteudo)) as z:
                parts = z.infolist()
                names = {p.filename for p in parts}
                if "word/document.xml" not in names or len(parts) > 1000 or sum(p.file_size for p in parts) > 20_000_000:
                    raise ErroValidacao("DOCX inválido ou descompactado acima do limite de 20 MB.")
                if any(p.flag_bits & 1 or p.filename.endswith((".bin", ".vba")) or "embeddings/" in p.filename for p in parts):
                    raise ErroValidacao("Use uma cópia DOCX sem macros, objetos incorporados ou senha.")
            from docx import Document
            doc = Document(io.BytesIO(conteudo))
            lines = [p.text for p in doc.paragraphs]
            lines += [" | ".join(c.text for c in row.cells) for table in doc.tables for row in table.rows]
            for section in doc.sections:
                lines += [p.text for area in (section.header, section.footer) for p in area.paragraphs]
            result = "\n".join(lines).strip()
        elif extensao == ".pdf":
            if not conteudo.startswith(b"%PDF-"):
                raise ErroValidacao("O arquivo não é um PDF válido.")
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(conteudo), strict=True)
            if reader.is_encrypted or len(reader.pages) > 100:
                raise ErroValidacao("Use um PDF sem senha e com até 100 páginas.")
            texts = []
            for page in reader.pages:
                content = page.get_contents()
                if content and len(content.get_data()) > 10_000_000:
                    raise ErroValidacao("PDF descompactado acima do limite por página.")
                texts.append(page.extract_text() or "")
                if sum(map(len, texts)) > LIMITE_TEXTO:
                    raise ErroValidacao("O documento excede o limite de 80.000 caracteres.")
            result = "\n\n".join(texts).strip()
        else:
            raise ErroValidacao("Para revisar texto, importe PDF ou DOCX.")
    except ErroValidacao:
        raise
    except Exception as exc:
        raise ErroValidacao("Não foi possível ler o arquivo. Confira se é válido e está sem senha.") from exc
    if len(result) > LIMITE_TEXTO:
        raise ErroValidacao("O documento excede o limite de 80.000 caracteres.")
    return result


def validar_arquivo(conteudo: bytes, nome_arquivo: str):
    _limite(conteudo)
    ext = PurePath(nome_arquivo).suffix.lower()
    if ext not in TIPOS:
        raise ErroValidacao("Use imagens PNG/JPG/WEBP, PDF, DOCX ou áudio MP3/M4A/WAV/OGG/OPUS.")
    if ext in AUDIO:
        return validar_audio(conteudo, ext)
    if ext in {".pdf", ".docx"}:
        texto = extrair_texto(conteudo, ext)
        av.verificar_sem_identificadores(texto)
        return conteudo, ext, TIPOS[ext]
    try:
        from PIL import Image, ImageOps
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(conteudo)) as im:
                if im.width * im.height > 16_000_000 or im.format not in {"PNG", "JPEG", "WEBP"} or getattr(im, "n_frames", 1) != 1:
                    raise ErroValidacao("Use uma imagem estática válida de até 16 megapixels.")
                im.load()
                # Mantém os pixels e a orientação, remove EXIF/GPS e metadados pessoais.
                pixels = ImageOps.exif_transpose(im).convert("RGBA" if ("A" in im.getbands() or "transparency" in im.info) else "RGB")
                output = io.BytesIO()
                pixels.save(output, format="PNG")
                normalizado = output.getvalue()
                _limite(normalizado)
        return normalizado, ".png", "image/png"
    except ErroValidacao:
        raise
    except Exception as exc:
        raise ErroValidacao("Não foi possível validar a imagem. Use PNG, JPG ou WEBP estático.") from exc


def anexar(s, avaliacao_id, *, conteudo, nome_arquivo, categoria, descricao="", aplicacao_id=None,
           confirmo_sem_identificadores=False, texto="", versao_id=None):
    if confirmo_sem_identificadores is not True:
        raise ErroValidacao("Confirme que o arquivo não contém identificação pessoal.")
    av._avaliacao(s, avaliacao_id)
    if categoria not in CATEGORIAS or not isinstance(descricao, str) or len(descricao) > 500:
        raise ErroValidacao("Informe uma categoria e uma descrição de até 500 caracteres.")
    av.verificar_sem_identificadores(descricao)
    if aplicacao_id is not None:
        ap = s.get(AplicacaoInstrumento, aplicacao_id)
        if ap is None or ap.avaliacao_id != avaliacao_id:
            raise ErroValidacao("A aplicação selecionada não pertence a este processo.")
    data, ext, mime = validar_arquivo(conteudo, nome_arquivo)
    if (categoria.endswith("_audio") and ext not in AUDIO) or (ext in AUDIO and not categoria.endswith("_audio")):
        raise ErroValidacao("Escolha Áudio de entrevista ou Áudio de inquérito para anexar áudio.")
    if categoria.endswith("_transcricao") and ext not in {".pdf", ".docx"}:
        raise ErroValidacao("Para transcrição, envie PDF ou DOCX.")
    if not isinstance(texto, str) or len(texto) > LIMITE_TEXTO or (texto and not categoria.endswith("_transcricao")):
        raise ErroValidacao("O texto revisado deve pertencer a uma transcrição e ter até 80.000 caracteres.")
    av.verificar_sem_identificadores(texto)
    contexto = ""
    if versao_id is not None:
        from .models import VersaoInstrumento
        versao = s.get(VersaoInstrumento, versao_id)
        if versao is None:
            raise ErroValidacao("Instrumento não encontrado no catálogo.")
        if aplicacao_id is not None and ap.versao_id != versao_id:
            raise ErroValidacao("O instrumento deve corresponder à aplicação selecionada.")
        contexto = f"{versao.instrumento.nome} · {versao.nome_versao}"
    elif aplicacao_id is not None:
        contexto = f"{ap.versao.instrumento.nome} · {ap.versao.nome_versao}"
    descricao = " · ".join(x for x in (contexto, descricao.strip()) if x)
    if len(descricao) > 500:
        raise ErroValidacao("Reduza a descrição: o conjunto com o instrumento deve ter até 500 caracteres.")
    anexo = AnexoAvaliacao(avaliacao_id=avaliacao_id, aplicacao_id=aplicacao_id, categoria=categoria,
        descricao=descricao.strip(), tipo=mime, extensao=ext, tamanho=len(data),
        sha256=hashlib.sha256(data).hexdigest(), conteudo=data)
    s.add(anexo)
    s.flush()
    if texto.strip():
        av.adicionar_registro(s, avaliacao_id, tipo="Entrevista" if categoria.startswith("entrevista") else "Outro",
            data=av.hoje(), conteudo=f"{CATEGORIAS[categoria]} · Anexo {anexo.id}" +
            (f" · {contexto}" if contexto else "") + "\n\n" + texto.strip())
    auditar(s, "anexar_material", "anexo_avaliacao", anexo.id, avaliacao_id=avaliacao_id,
            categoria=categoria, tamanho=len(data), sha256=anexo.sha256)
    return anexo


def listar(s, avaliacao_id):
    av._avaliacao(s, avaliacao_id, exigir_em_andamento=False)
    return list(s.scalars(select(AnexoAvaliacao).where(AnexoAvaliacao.avaliacao_id == avaliacao_id)
                          .order_by(AnexoAvaliacao.id.desc())))


def carregar(s, anexo_id):
    anexo = s.scalar(select(AnexoAvaliacao).options(undefer(AnexoAvaliacao.conteudo)).where(AnexoAvaliacao.id == anexo_id))
    if anexo is None:
        raise ErroValidacao("Anexo não encontrado.")
    return anexo


def importar_documento(s, avaliacao_id, *, tipo, texto, confirmo_sem_identificadores=False):
    if confirmo_sem_identificadores is not True or not isinstance(texto, str) or not texto.strip() or len(texto) > LIMITE_TEXTO:
        raise ErroValidacao("Revise o texto e confirme a ausência de identificação pessoal antes de salvar.")
    av.verificar_sem_identificadores(texto)
    doc = dc.criar_documento(s, avaliacao_id, tipo)
    chave = "texto" if tipo in {"atestado", "declaracao"} else "analise"
    secao = next(x for x in doc.secoes if x.chave == chave)
    secao.conteudo = "[[Texto importado: revise e distribua o conteúdo nas seções adequadas antes de aprovar.]]\n\n" + texto.strip()
    auditar(s, "importar_documento_revisao", "documento", doc.id, caracteres=len(texto),
            sha256_texto=hashlib.sha256(texto.encode()).hexdigest())
    return doc
