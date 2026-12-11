from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import io
import pytest
from pypdf import PdfReader
from tests.test_web_api import client  # noqa: F401 - fixture HTTP real
from scripts import popular_modelos as seed
from siap import modelos_demonstracao as md, documentos, render
from siap.models import PerfilProfissional
from siap import web_api


def test_manifesto_duas_avaliacoes_por_modalidade_sem_identificacao():
    from siap.avaliacoes import verificar_sem_identificadores
    casos=md.modelos()
    assert len(casos)==14 and set(Counter(m['finalidade'] for m in casos).values())=={2}
    assert len({m['chave'] for m in casos})==14
    for m in casos:
        texto=md.texto_integrado(m)
        verificar_sem_identificadores(texto)
        assert '[[' not in texto and m['interpretacao'] in texto and m['conclusao'] in texto
        assert 'SEM VALIDADE PROFISSIONAL' in texto


def test_instalacao_completa_retomavel_sem_alterar_catalogo(client,monkeypatch):
    monkeypatch.setenv('SYNAPSI_TESTE_ABERTO','1')
    def api(path,body=None):
        r=client.get('/api/core'+path) if body is None else client.post('/api/core'+path,json=body)
        assert r.status_code==200, (path,r.text)
        return r.json()
    # SQLite local: sequencial. Produção serializa os códigos com lock PostgreSQL.
    monkeypatch.setattr(seed,'ThreadPoolExecutor',lambda **kw:ThreadPoolExecutor(max_workers=1))
    antes=api('/catalogo')
    saida=seed.instalar(api)
    assert len(saida)==14 and sum(x['documentos'] for x in saida)==16
    assert sum(x['anexos'] for x in saida)==56
    assert len(api('/baterias'))==7 and api('/catalogo')==antes
    casos=api('/avaliacoes')
    assert all(a['modelo'] and a['status']=='concluida' for a in casos)
    contagens=[(a['id'],len(api('/avaliacoes/'+str(a['id']))['registros'])) for a in casos]
    assert seed.instalar(api)==saida
    assert contagens==[(a['id'],len(api('/avaliacoes/'+str(a['id']))['registros'])) for a in casos]
    assert len(api('/baterias'))==7
    # Um perfil real configurado nunca deve assinar ou identificar um modelo.
    with web_api.transacao() as s:
        p=documentos.obter_perfil(s);p.nome='Responsável não deve aparecer';p.crp='Registro de teste'
        doc=api('/avaliacoes/'+str(saida[0]['id']))['documentos'][0]
        conteudo,final=documentos.conteudo_para_exportar(s,doc['id'])
        assert not final and conteudo['demonstrativo'] and not conteudo['autor']['nome']
        from siap.exportar_docx import documento_psicologico
        blocos=documento_psicologico(conteudo,final=False)
        assert not any(isinstance(b,render.Assinatura) for b in blocos.blocos)
    r=client.post(f'/api/core/documentos/{doc["id"]}/exportar',json={'formato':'pdf','aceite':True})
    assert r.status_code==200 and r.content.startswith(b'%PDF')
    texto='\n'.join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages)
    assert 'Responsável não deve aparecer' not in texto
    assert 'FICTÍCIO' in texto and '[[' not in texto
    assert client.post('/api/core/avaliacoes/'+str(saida[0]['id'])+'/status',json={'status':'invalido'}).status_code==422


def test_materiais_autorais_validos_e_legiveis():
    from siap.arquivos_avaliacao import validar_audio,extrair_texto
    from PIL import Image
    arquivos=seed.materiais(md.modelos()[0])
    assert len(arquivos)==4
    for nome,conteudo,categoria,descricao,texto in arquivos:
        assert len(conteudo)<3_000_000
        if nome.endswith('.pdf'):
            assert len(PdfReader(io.BytesIO(conteudo)).pages)==1
            assert 'Contagem' in extrair_texto(conteudo,'.pdf')
        elif nome.endswith('.docx'):
            assert md.modelos()[0]['relato'] in extrair_texto(conteudo,'.docx')
        elif nome.endswith('.png'):
            assert Image.open(io.BytesIO(conteudo)).size==(1000,650)
        else:
            validar_audio(conteudo,'.wav')
