import pytest

from siap.acervo_privado import validar, conectar


def test_metadados_manual():
    assert validar("Manual de referência", "manual_referencia", "metadados", autorizacao=True)


@pytest.mark.parametrize("categoria,direitos", [
    ("manual_referencia", "licenca_autorizada"), ("bibliografia", "metadados")
])
def test_anexo_restrito(categoria, direitos):
    with pytest.raises(ValueError):
        validar("Fonte", categoria, direitos, arquivo=("teste.pdf", b"%PDF-demo"), autorizacao=True)


def test_arquivo_autoral():
    assert validar("Material próprio", "material_proprio", "proprio",
                   arquivo=("exemplo.txt", b"Texto sintetico"), autorizacao=True)


def test_sem_autorizacao():
    with pytest.raises(ValueError):
        validar("Fonte", "bibliografia", "metadados")


def test_pdf_invalido():
    with pytest.raises(ValueError):
        validar("Fonte", "bibliografia", "dominio_publico",
                arquivo=("teste.pdf", b"nao e pdf"), autorizacao=True)


def test_sem_fallback(monkeypatch):
    monkeypatch.delenv("SYNAPSI_KB_READ_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    with pytest.raises(RuntimeError):
        conectar()


def test_docx_assinatura():
    assert validar("Material próprio", "material_proprio", "proprio",
                   arquivo=("exemplo.docx", b"PK\x03\x04demo"), autorizacao=True)
