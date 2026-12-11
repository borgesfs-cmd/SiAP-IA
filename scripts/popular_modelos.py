"""Instala os modelos por APIs públicas existentes, sem SQL ou normas fictícias.

Uso: python -m scripts.popular_modelos --url https://... --aplicar
Sem --aplicar só verifica o manifesto. Reexecuções retomam itens por marcadores
determinísticos; erros de escrita não são repetidos automaticamente.
"""
from __future__ import annotations
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import io
import json
import math
from pathlib import Path
import struct
import urllib.request
import wave

from siap.modelos_demonstracao import PREFIXO, ANALISE, AVISO, modelos, desenvolvimento, texto_integrado, secoes_documento

DATA = '2026-12-10'


class Api:
    def __init__(self, url):
        self.url = url.rstrip('/')+'/api/core'

    def __call__(self, path, body=None):
        raw = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
        req = urllib.request.Request(self.url+path, raw, headers={'Content-Type':'application/json'} if raw else {})
        # Sem repetição automática de escritas cujo resultado possa ser incerto.
        with urllib.request.urlopen(req, timeout=50) as r:
            return json.load(r)


def materiais(m):
    """Arquivos autorais pequenos e legíveis, sem cópias de protocolos comerciais."""
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml.ns import qn
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib import colors
    from PIL import Image, ImageDraw, ImageFont
    b = io.BytesIO()
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Inches(1)
    for name in ['Normal','Title','Heading 1']:
        doc.styles[name].font.name = 'Times New Roman'
        doc.styles[name].font.size = Pt(12 if name == 'Normal' else 18 if name == 'Title' else 15)
        doc.styles[name].font.color.rgb = RGBColor(0,0,0)
        for rf in doc.styles[name].element.xpath('./w:rPr/w:rFonts'):
            for attr in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:
                rf.attrib.pop(qn('w:'+attr),None)
    for border in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):
        border.set(qn('w:val'),'nil')
    doc.add_heading('Entrevista fictícia '+m['chave'], 0)
    doc.add_paragraph(AVISO)
    for heading, texto in [('Demanda',m['demanda']),('Relato do roteiro',m['relato']),('Observação fictícia',m['observacao'])]:
        doc.add_heading(heading,1)
        doc.add_paragraph(texto)
    doc.core_properties.author = 'Synapsi - demonstração'
    doc.save(b)
    saida = [('entrevista.docx', b.getvalue(), 'entrevista_transcricao', 'Entrevista fictícia revisada', m['relato'])]
    pdf = io.BytesIO(); styles=getSampleStyleSheet()
    story=[Paragraph('Folha didática '+m['chave'],styles['Title']),Paragraph(AVISO,styles['Normal']),Spacer(1,18),
        Paragraph('Tarefa autoral de contagem. Não é folha de resposta de teste psicológico.',styles['Normal']),Spacer(1,16)]
    tabela=Table([['Rodada','Contagem']]+[[str(i),str(v)] for i,v in enumerate(m['valores'],1)],colWidths=[210,210])
    tabela.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#173f50')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('GRID',(0,0),(-1,-1),.4,colors.lightgrey),('BOTTOMPADDING',(0,0),(-1,-1),12),('TOPPADDING',(0,0),(-1,-1),12)]))
    story += [tabela,Spacer(1,20),Paragraph('Conferência: soma '+str(sum(m['valores']))+'; média '+str(sum(m['valores'])/5)+'. Sem normas, percentis ou classificação clínica.',styles['Normal'])]
    SimpleDocTemplate(pdf,pagesize=A4,rightMargin=60,leftMargin=60).build(story)
    saida.append(('contagens.pdf',pdf.getvalue(),'folha_respostas','Folha didática de contagens',None))
    im=Image.new('RGB',(1000,650),'white'); draw=ImageDraw.Draw(im)
    font_path='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    font=ImageFont.truetype(font_path,24) if Path(font_path).exists() else ImageFont.load_default()
    draw.text((45,30),'SYNAPSI - sequência de contagens fictícias',font=font,fill='#173f50')
    draw.text((45,80),m['chave']+' - não representa teste psicológico',font=font,fill='#333333')
    for i,v in enumerate(m['valores']):
        x=100+i*170; top=490-v*28
        draw.rectangle((x,top,x+90,490),fill='#247d88')
        draw.text((x+25,top-35),str(v),font=font,fill='black')
        draw.text((x+25,510),str(i+1),font=font,fill='black')
    draw.text((45,585),'Rodadas didáticas - sem classificação normativa',font=font,fill='#333333')
    png=io.BytesIO(); im.save(png,format='PNG')
    saida.append(('sequencia.png',png.getvalue(),'analise_grafica','Gráfico das contagens fictícias',None))
    audio=io.BytesIO()
    with wave.open(audio,'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
        w.writeframes(b''.join(struct.pack('<h',int(1000*math.sin(2*math.pi*440*i/8000))) for i in range(4000)))
    saida.append(('sinal.wav',audio.getvalue(),'entrevista_audio','Sinal sonoro de teste do reprodutor; não contém entrevista',None))
    return saida


def registros(m):
    return [
        ('Entrevista inicial','Acolhimento e demanda',m['demanda']+'\n'+AVISO),
        ('Anamnese','História e contexto',m['relato']),
        ('Observação','Observações e condições',m['observacao']),
        ('Outro','Plano e bateria', 'Bateria salva: '+m['bateria']+'. Coleção para planejamento; não aplicada. A seleção individual exige pertinência à demanda, versão, população e elegibilidade conferidas. Métodos efetivamente demonstrados: entrevista e observação fictícias; tarefa autoral de contagem; integração textual e documentos.'),
        ('Outro','Análise integrada',ANALISE+texto_integrado(m)),
        ('Devolutiva','Síntese e devolutiva',m['conclusao']+'\n'+m['conduta']+'\nNo roteiro, o personagem compreende os limites, pode solicitar esclarecimentos e recebe a síntese. Não ocorreu atendimento real.'),
    ]


def instalar_caso(api, m, finalidade_id, existentes):
    a = next((x for x in existentes if x.get('contexto')==m['contexto']),None)
    if a is None:
        a=api('/avaliacoes',dict(finalidade_id=finalidade_id,faixa_etaria=m['faixa'],idade=m['idade'],escolaridade=m['escolaridade'],data_inicio=DATA,contexto=m['contexto'],demanda=m['demanda']))
    id=a['id']; a=api(f'/avaliacoes/{id}')
    if a['status']=='concluida':
        return verificar_caso(api,m,id)
    for tipo,titulo,texto in registros(m):
        conteudo=f'{PREFIXO}{m["chave"]} / {titulo}\n'+texto
        if not any(r['conteudo']==conteudo for r in a['registros']):
            api(f'/avaliacoes/{id}/registros',dict(tipo=tipo,data=DATA,conteudo=conteudo))
    for nome,conteudo,categoria,descricao,transcricao in materiais(m):
        descricao=m['chave']+' / '+descricao
        if not any(x['descricao']==descricao for x in a['anexos']):
            body=dict(nome_arquivo=nome,arquivo_base64=base64.b64encode(conteudo).decode(),categoria=categoria,descricao=descricao,confirmo_sem_identificadores=True)
            if transcricao:body['texto']=transcricao
            api(f'/avaliacoes/{id}/anexos',body)
    dash=api(f'/avaliacoes/{id}/dashboard')
    for metodo,medida in [('soma','Total didático'),('media','Média por rodada didática')]:
        if not any(x.get('medida')==medida for x in dash['evidencias']):
            api(f'/avaliacoes/{id}/apoio/calcular',dict(metodo=metodo,respostas=';'.join(map(str,m['valores'])),instrumento='Tarefa autoral Synapsi — '+m['chave'],medida=medida,referencia='Regra didática: '+metodo+' aritmética das cinco contagens fictícias. Sem normas de testes.',salvar=True,confirmo=True))
    docs=api(f'/avaliacoes/{id}')['documentos']
    tipos=['parecer' if m['chave'].startswith('PESQ') else 'relatorio' if m['chave'].startswith('DESENV') else 'laudo']
    if m['chave']=='PSICO-01':tipos.append('declaracao')
    if m['chave']=='DESENV-01':tipos.append('relatorio_multiprofissional')
    for tipo in tipos:
        d=next((x for x in docs if x['tipo']==tipo),None) or api(f'/avaliacoes/{id}/documentos',{'tipo':tipo})
        textos=secoes_documento(m,a['codigo'],tipo)
        if tipo=='relatorio_multiprofissional':
            textos['Identificação']+='\nEquipe fictícia: contribuição psicológica descrita neste exemplo; contribuição de gestão de pessoas limitada à organização do treinamento. Sem profissionais ou registros reais.'
            textos['Análise']+='\nContribuição de gestão de pessoas no cenário: disponibilização do roteiro de delegação e registro das atividades; não se atribui a essa área a interpretação psicológica.'
        secoes={str(s['id']):textos[s['titulo']] for s in d['secoes']}
        if any(s['conteudo']!=secoes[str(s['id'])] for s in d['secoes']):
            api(f'/documentos/{d["id"]}/secoes',{'secoes':secoes})
    # O encerramento é administrativo; documentos não são assinados ou emitidos.
    api(f'/avaliacoes/{id}/status',{'status':'concluida'})
    return verificar_caso(api,m,id)


def verificar_caso(api,m,id):
    a=api(f'/avaliacoes/{id}'); dash=api(f'/avaliacoes/{id}/dashboard')
    assert a['status']=='concluida' and len(a['anexos'])==4
    assert any(ANALISE in r['conteudo'] for r in a['registros'])
    assert len(dash['linhas'])==2
    for d in a['documentos']:
        assert d['status']=='rascunho'
        assert all(s['conteudo'].strip() and '[[' not in s['conteudo'] for s in d['secoes'])
        assert all(AVISO in s['conteudo'] for s in d['secoes'] if s['titulo'] in {'Identificação','Texto da declaração'})
    return {'chave':m['chave'],'id':id,'codigo':a['codigo'],'modalidade':m['finalidade'],'documentos':len(a['documentos']),'anexos':len(a['anexos'])}


def instalar(api):
    boot=api('/bootstrap')
    if not boot['teste_aberto']:raise RuntimeError('Instalação requer ambiente explicitamente aberto para testes.')
    finalidades={x['nome']:x['id'] for x in boot['finalidades']}
    catalogo=api('/catalogo'); baterias=api('/baterias'); existentes=api('/avaliacoes')
    for m in modelos()[::2]:
        if any(b['nome']==m['bateria'] for b in baterias):continue
        ids=[]
        for sigla in m['siglas']:
            candidatos=[c for c in catalogo if c['sigla'].casefold()==sigla.casefold()]
            if candidatos and candidatos[0]['versao_id'] not in ids:ids.append(candidatos[0]['versao_id'])
        if not ids:raise RuntimeError('Sem referências existentes para '+m['finalidade'])
        api('/baterias',dict(nome=m['bateria'],descricao='Coleção demonstrativa de referências para '+m['finalidade']+'. Não é bateria padronizada ou recomendação de aplicação. Não foi aplicada aos personagens. Entrevistas e observações complementam o planejamento; conferir pertinência, versão, população e situação vigente de cada instrumento antes de uso profissional.',versoes_ids=ids))
    saida=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        pendentes=[pool.submit(instalar_caso,api,m,finalidades[m['finalidade']],existentes) for m in modelos()]
        for futuro in as_completed(pendentes):
            item=futuro.result();saida.append(item);print(json.dumps(item,ensure_ascii=False),flush=True)
    return sorted(saida,key=lambda x:x['chave'])


def main():
    p=argparse.ArgumentParser();p.add_argument('--url');p.add_argument('--aplicar',action='store_true');args=p.parse_args()
    if not args.aplicar:
        print(json.dumps([{'chave':m['chave'],'modalidade':m['finalidade'],'titulo':m['titulo']} for m in modelos()],ensure_ascii=False,indent=2));return
    if not args.url:raise SystemExit('Informe --url.')
    instalar(Api(args.url))


if __name__=='__main__':main()
