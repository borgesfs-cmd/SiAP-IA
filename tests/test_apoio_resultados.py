"""Valores conhecidos, isolamento dos casos e limites das descrições automáticas."""
import io
import json
from datetime import date
from PIL import Image, ImageDraw
import pytest
from sqlalchemy import select
from siap import apoio_resultados as apoio, arquivos_avaliacao as arq, avaliacoes as av, catalogo, fluxo
from siap.models import RegistroAvaliacao


def calculo(s, **kw):
    return apoio.calcular(s, **({'metodo':'soma','respostas':'1;2;3','instrumento':'Exercício sintético',
                                'medida':'Escala fictícia','referencia':'Regra própria de teste'} | kw))


def figura(caixa=(20, 30, 60, 70), size=(100, 100), transparente=False):
    im = Image.new('RGBA' if transparente else 'RGB', size, (255,255,255,0) if transparente else 'white')
    if caixa:
        ImageDraw.Draw(im).rectangle(caixa, fill='black')
    b = io.BytesIO(); im.save(b, format='PNG'); return b.getvalue()


@pytest.mark.parametrize('metodo,respostas,extra,esperado',[
    ('soma','1;2;3',{},6),('media','1,5;2,5',{},2),
    ('soma','1;2;3',{'inversos':'2','minimo':'0','maximo':'4'},6),
    ('soma','0;1;4',{'inversos':'1;3','minimo':'0','maximo':'4'},5),
    ('acertos','A;b;C',{'gabarito':'a;B;D'},2)])
def test_calculo_com_resultado_conhecido(fabrica,metodo,respostas,extra,esperado):
    with fabrica.begin() as s:
        d=calculo(s,metodo=metodo,respostas=respostas,**extra)
        assert d['valor']==esperado and len(d['itens'])==len(respostas.split(';'))
        assert 'percentil' not in d and 'diagnostico' not in d


@pytest.mark.parametrize('kw',[
    {'respostas':'1;;2'}, {'respostas':'NaN;2'}, {'respostas':'1e309;2'}, {'respostas':'1;CPF 123.456.789-00'},
    {'respostas':'5','minimo':'0','maximo':'4'}, {'minimo':'4','maximo':'0'}, {'minimo':'0'},
    {'inversos':'1'}, {'inversos':'1;1','minimo':'0','maximo':'4'}, {'inversos':'9','minimo':'0','maximo':'4'},
    {'metodo':'acertos','gabarito':'A;B'}, {'metodo':'media','gabarito':'1;2;3'},
    {'metodo':'acertos','gabarito':'1;2;3','inversos':'1'}, {'referencia':''}, {'respostas':';'.join(['1']*201)}])
def test_calculo_recusa_dados_incompletos_ou_regras_incoerentes(fabrica,kw):
    with fabrica.begin() as s, pytest.raises(catalogo.ErroValidacao):
        calculo(s,**kw)


def test_previa_nao_salva_e_registro_persiste_com_auditoria(fabrica):
    with fabrica.begin() as s:
        a=fluxo.criar_espaco(s,entrada='correcao')
        d=calculo(s)
        assert not a.registros
        with pytest.raises(catalogo.ErroValidacao): apoio.salvar(s,a.id,d)
        r=apoio.salvar(s,a.id,d,confirmo=True)
        id,registro=a.id,r.id
    with fabrica.begin() as s:
        dash=apoio.dashboard(s,id)
        assert dash['metricas']['medidas']==1 and dash['metricas']['percentis_plotaveis']==0
        assert dash['linhas'][0]['bruto']=='6.0'
        assert dash['evidencias'][0]['registro_id']==registro
        # Alterações manuais não podem se fazer passar pelo cálculo anteriormente conferido.
        s.get(RegistroAvaliacao,registro).conteudo=s.get(RegistroAvaliacao,registro).conteudo.replace('6.0','60.0')
    with fabrica.begin() as s:
        dash=apoio.dashboard(s,id)
        assert not dash['linhas'] and dash['alertas']


def test_registro_manual_nao_forja_origem_de_calculo(fabrica):
    with fabrica.begin() as s:
        a=fluxo.criar_espaco(s,entrada='correcao')
        av.adicionar_registro(s,a.id,tipo='Outro',data=catalogo.hoje(),conteudo='Falso'+apoio.MARCADOR+json.dumps(calculo(s)))
        d=apoio.dashboard(s,a.id)
        assert not d['linhas'] and d['alertas']


def test_imagem_lida_com_transparencia_e_caixa_conhecida():
    d=apoio.descrever_imagem(figura())
    assert d['caixa_pct']==[20,30,61,71]
    assert d['pixels_escuros_pct']==16.81
    assert apoio.descrever_imagem(figura(transparente=True))['caixa_pct']==d['caixa_pct']
    branco=apoio.descrever_imagem(figura(caixa=None))
    assert branco['caixa_pct'] is None and branco['pixels_escuros_pct']==0 and branco['limites']
    borda=apoio.descrever_imagem(figura(caixa=(0,0,99,99)))
    assert len(borda['limites'])==2


@pytest.mark.parametrize('limiar',[0,255,True,180.5])
def test_limiar_invalido(limiar):
    with pytest.raises(catalogo.ErroValidacao):apoio.descrever_imagem(figura(),limiar)


def test_integracao_desenhos_mesmo_caso_sem_inferencia_psicologica(fabrica):
    with fabrica.begin() as s:
        a,b=fluxo.criar_espaco(s,entrada='correcao'),fluxo.criar_espaco(s,entrada='correcao')
        itens=[]
        for papel in ['casa','arvore','pessoa']:
            x=arq.anexar(s,a.id,conteudo=figura(),nome_arquivo='x.png',categoria='desenho',confirmo_sem_identificadores=True)
            itens.append({'anexo_id':x.id,'papel':papel})
        d=apoio.integrar_desenhos(s,a.id,itens=itens)
        assert not d['faltantes'] and len(d['itens'])==3
        assert not any(k in d for k in ['personalidade','diagnostico','psicopatologia'])
        assert apoio.integrar_desenhos(s,a.id,itens=itens[:1])['faltantes']==['Árvore','Pessoa']
        with pytest.raises(catalogo.ErroValidacao):apoio.integrar_desenhos(s,b.id,itens=itens)
        with pytest.raises(catalogo.ErroValidacao):apoio.integrar_desenhos(s,a.id,itens=[itens[0],itens[0]])
        apoio.salvar(s,a.id,d,confirmo=True)
        assert apoio.dashboard(s,a.id)['evidencias'][0]['tipo']=='desenhos'


def test_integracao_profissional_preserva_autoria_e_pede_todos_os_campos(fabrica):
    with fabrica.begin() as s:
        a=fluxo.criar_espaco(s,entrada='correcao')
        campos=dict.fromkeys(['demanda','hipotese','evidencias','divergencias','alternativas','limites','conduta','referencia'],'Texto fictício autoral.')
        d=apoio.integracao_profissional(s,a.id,**campos)
        assert d['campos']==campos and d['autoria'].startswith('Profissional')
        with pytest.raises(catalogo.ErroValidacao):apoio.integracao_profissional(s,a.id,**(campos|{'limites':''}))
        apoio.salvar(s,a.id,d,confirmo=True)
        assert apoio.dashboard(s,a.id)['evidencias'][0]['tipo']=='integracao'


def test_dashboard_preserva_percentil_zero_sem_converter_intervalos(fabrica):
    from siap.inventario import carregar_inventario_inicial
    from siap.models import AplicacaoInstrumento, VersaoInstrumento, ResultadoRegistrado
    with fabrica.begin() as s:
        carregar_inventario_inicial(s)
        a=fluxo.criar_espaco(s,entrada='correcao')
        v=s.scalar(select(VersaoInstrumento))
        ap=AplicacaoInstrumento(avaliacao_id=a.id,versao_id=v.id,data_aplicacao=catalogo.hoje(),modalidade='Individual presencial',
            observacoes='Caso fictício exclusivo de teste',satepsi_status_no_registro='nao_verificado',satepsi_motivo_no_registro='Registro sintético')
        s.add(ap);s.flush()
        for p in ['0','100','<5','101','NaN']:
            s.add(ResultadoRegistrado(aplicacao_id=ap.id,medida='Exercício '+p,escore_bruto='3',escore_padrao='',
                percentil=p,classificacao='',referencia='Referência sintética de teste'))
        s.flush()
        d=apoio.dashboard(s,a.id)
        assert [r['percentil'] for r in d['linhas']]==[0,100,None,None,None]
        assert d['metricas']['percentis_plotaveis']==2
        assert all(r['alertas'] for r in d['linhas'])  # situação atual ainda exige conferência.
        assert not any('média' in x['texto'] for x in d['sugestoes'])


@pytest.mark.parametrize('entrada', ['correcao_documento', 'correcao', 'revisao_documento'])
def test_padrao_avaliativo_sem_testes_preserva_desenvolvimento_e_fontes(fabrica, entrada):
    with fabrica.begin() as s:
        a = fluxo.criar_espaco(s, entrada=entrada)
        r = av.adicionar_registro(s, a.id, tipo='Outro', data=catalogo.hoje(), conteudo='Entrevista fictícia para exercício.')
        campos = dict.fromkeys(['demanda', 'hipotese', 'evidencias', 'divergencias', 'alternativas', 'limites', 'conduta', 'referencia'], 'Exercício fictício para revisão.')
        desenvolvimento = {c: 'Não se aplica neste exercício sem testagem; análise qualitativa fictícia.' for c, _, _ in apoio.PADRAO_AVALIATIVO}
        d = apoio.integracao_profissional(s, a.id, **campos, desenvolvimento=desenvolvimento)
        assert d['fontes_no_momento']['registros'] == [r.id]
        assert not d['fontes_no_momento']['resultados']
        id = a.id
        apoio.salvar(s, id, d, confirmo=True)
    with fabrica.begin() as s:
        dash = apoio.dashboard(s, id)
        salvo = dash['evidencias'][0]
        assert salvo['desenvolvimento'] == desenvolvimento
        assert salvo['padrao_avaliativo_versao'] == 1
        assert len(dash['padrao_avaliativo']) == 5
        assert 'Síntese integrada em resposta à demanda' in salvo['sintese']


@pytest.mark.parametrize('desenvolvimento', [{}, {'analise': 'parcial'}, [], {c: '' for c, _, _ in apoio.PADRAO_AVALIATIVO}])
def test_desenvolvimento_recusa_estrutura_incompleta(fabrica, desenvolvimento):
    with fabrica.begin() as s:
        a = fluxo.criar_espaco(s, entrada='correcao')
        campos = dict.fromkeys(['demanda', 'hipotese', 'evidencias', 'divergencias', 'alternativas', 'limites', 'conduta', 'referencia'], 'Exercício fictício.')
        with pytest.raises(catalogo.ErroValidacao):
            apoio.integracao_profissional(s, a.id, **campos, desenvolvimento=desenvolvimento)
