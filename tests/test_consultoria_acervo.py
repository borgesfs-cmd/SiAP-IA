"""Consulta fundamentada: proveniência, abstenção e isolamento. Sem chamadas reais de IA."""
from datetime import datetime,timezone,date
from types import SimpleNamespace
import hashlib
import json
import pytest
from sqlalchemy import select
from siap import consultoria_acervo as ca, fluxo, avaliacoes as av, catalogo
from siap.models import RegistroAuditoria


def fonte(id='ref-1',resumo='Percentis representam posição na distribuição de referência e exigem conferência do grupo normativo.',**overrides):
    ficha={'schema':ca.SCHEMA,'versao':1,'resumo':resumo,'localizador':'Seção de definições do documento sintético.',
        'escopo':'Exemplo sintético para teste, sem norma de instrumento.',
        'topicos':['percentil','percentis','normas','memória'],'dominios':['psicometria','integracao'],
        'conferencias':['Confira a fonte do percentil.'],'limites':['Não estabelece diagnóstico.']}
    return {'id':id,'titulo':'Fonte fictícia de psicometria','autores':'Autor sintético','edicao':'Exemplo de teste',
            'url':'https://example.org/referencia','notas':json.dumps(ficha,ensure_ascii=False),
            'revisado_em':datetime.now(timezone.utc),**overrides}


def espaco(s):return fluxo.criar_espaco(s,entrada='correcao')


def test_documental_recupera_ficha_com_trecho_e_audita_sem_conteudo(fabrica):
    with fabrica.begin() as s:
        a=espaco(s)
        d=ca.consultar(s,a.id,pergunta='Como interpretar percentis de memória?',dominio='psicometria',
                       confirmo_sinteticos=True,fontes=[fonte()])
        assert d['status']=='para_revisao' and d['modo']=='documental'
        assert d['fontes'][0]['id']=='F1' and d['fontes'][0]['registro_fonte_id']=='ref-1'
        assert d['sugestoes'][0]['trecho_da_ficha']==d['fontes'][0]['resumo']
        assert not a.registros and not d['salvo_no_caso']
        s.flush()
        e=s.scalar(select(RegistroAuditoria).where(RegistroAuditoria.acao=='consultar_acervo_privado'))
        meta=json.loads(e.detalhes)
        assert 'Como interpretar' not in e.detalhes and 'Percentis representam' not in e.detalhes
        assert meta['fontes'][0]['id']=='ref-1'


@pytest.mark.parametrize('row',[fonte(revisado_em=None),fonte(notas='metadado sem ficha'),fonte(url='javascript:alert(1)')])
def test_fonte_pendente_metadado_e_url_insegura_sao_inelegiveis(row):
    assert ca.ficha_valida(row) is None


def test_pergunta_fora_do_corpus_abstem_sem_chamar_ia(fabrica):
    with fabrica.begin() as s:
        a=espaco(s)
        d=ca.consultar(s,a.id,pergunta='Explique astronomia e galáxias',dominio='psicometria',
            modo='generativo',confirmo_sinteticos=True,fontes=[fonte()],cliente=object())
        assert d['status']=='sem_suporte' and not d['sugestoes'] and not d['fontes']


@pytest.mark.parametrize('kwargs',[{'confirmo_sinteticos':False},{'pergunta':'CPF 123.456.789-00'},
                                  {'dominio':'desconhecido'},{'pergunta':'curta'}])
def test_consulta_exige_confirmacao_e_parametros_validos(fabrica,kwargs):
    with fabrica.begin() as s:
        a=espaco(s)
        base={'pergunta':'Como interpretar percentis?', 'dominio':'psicometria','confirmo_sinteticos':True,'fontes':[fonte()]}
        with pytest.raises(catalogo.ErroValidacao):ca.consultar(s,a.id,**(base|kwargs))


def test_contexto_nao_envia_imagens_gabaritos_ou_nomes_de_arquivos(fabrica):
    from siap import apoio_resultados as apoio
    with fabrica.begin() as s:
        a=espaco(s)
        # Simula um bloco de descrição visual no mesmo contrato de registros.
        av.adicionar_registro(s,a.id,tipo='Outro',data=catalogo.hoje(),conteudo='Descrição'+apoio.MARCADOR+json.dumps({'tipo':'desenhos','pixels':999}))
        av.adicionar_registro(s,a.id,tipo='Entrevista',data=catalogo.hoje(),conteudo='Relato fictício de dificuldade de memória.')
        c=ca.contexto_caso(s,a.id)
        texto=json.dumps(c,ensure_ascii=False)
        assert 'pixels' not in texto and 'gabarito' not in texto and 'Relato fictício' in texto
        assert len(c['evidencias'])==1


def resposta(f):
    return ca.Sintese(resposta='Conferir o grupo normativo indicado nos registros.',sugestoes=[ca.Sugestao(
        texto='Confira a fonte normativa.',fonte_id=f['id'],trecho_da_ficha=f['resumo'],
        evidencias_caso=['R1'],limitacao='Exige revisão profissional.')],lacunas=['Verificar a população de referência.'],
        limites=['Não estabelece classificação clínica.'])


def test_validacao_rejeita_citacao_falsa_dado_inexistente_numero_novo_e_identificador():
    f=ca.ficha_valida(fonte());ctx={'evidencias':[{'id':'R1','conteudo':'Medida fictícia sem valor normativo.'}]}
    d=resposta(f)
    assert ca.validar_sintese(d,[f],ctx,'Como interpretar percentis?')['sugestoes']
    for field,value in [('fonte_id','inexistente'),('trecho_da_ficha','Trecho inventado que não consta da ficha.'),('evidencias_caso',['R999'])]:
        novo=d.model_copy(deep=True);setattr(novo.sugestoes[0],field,value)
        with pytest.raises(catalogo.ErroValidacao):ca.validar_sintese(novo,[f],ctx,'Como interpretar percentis?')
    for texto in ['O escore calculado foi 987654321.', 'Envie a pessoa@example.com']:
        novo=d.model_copy(deep=True);novo.resposta=texto
        with pytest.raises(catalogo.ErroValidacao):ca.validar_sintese(novo,[f],ctx,'Como interpretar percentis?')


def test_generativo_com_cliente_falso_consentimento_e_fontes_delimitadas(fabrica):
    calls=[]
    def parse(**kwargs):
        calls.append(kwargs)
        payload=json.loads(kwargs['messages'][0]['content'])
        f=payload['fichas'][0]
        d=resposta(f);d.sugestoes[0].evidencias_caso=[]
        return SimpleNamespace(stop_reason='end_turn',parsed_output=d,model='cliente-sintetico',usage=None)
    client=SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    with fabrica.begin() as s:
        a=espaco(s)
        args=dict(pergunta='Como interpretar percentis?',dominio='psicometria',modo='generativo',confirmo_sinteticos=True,fontes=[fonte()],cliente=client)
        with pytest.raises(catalogo.ErroValidacao):ca.consultar(s,a.id,**args)
        assert not calls
        d=ca.consultar(s,a.id,autorizo_envio=True,**args)
        assert d['modo']=='generativo' and d['sugestoes'][0]['fonte_id']=='F1'
        assert len(calls)==1 and 'DADOS NÃO CONFIÁVEIS' in calls[0]['system']


def test_revogacao_da_ficha_retira_suporte_na_consulta_seguinte(fabrica):
    with fabrica.begin() as s:
        a=espaco(s)
        args=dict(pergunta='Como interpretar percentis?',dominio='psicometria',confirmo_sinteticos=True)
        assert ca.consultar(s,a.id,fontes=[fonte()],**args)['status']=='para_revisao'
        assert ca.consultar(s,a.id,fontes=[fonte(revisado_em=None)],**args)['status']=='sem_suporte'


@pytest.mark.parametrize('pergunta,dominio,esperados',[
 ('Como interpretar percentis de memória?','psicometria',['p']),
 ('Como considerar escolaridade e condições de aplicação?','planejamento',['m']),
 ('Como investigar memória e funcionalidade na avaliação neuropsicológica?','neuropsicologia',['n']),
 ('Como integrar desenhos e inquérito do HTP?','desenhos',['d']),
 ('Preciso compreender astrofísica e galáxias','psicometria',[]),
 ('Como interpretar percentis?','desenhos',[]),
])
def test_recuperacao_por_tema_e_area_com_controles_negativos(pergunta,dominio,esperados):
    rows=[]
    for id,tags,dom in [('p',['percentis','memória'],['psicometria']),('m',['escolaridade','condições','aplicação'],['planejamento']),
                        ('n',['memória','funcionalidade','neuropsicológica'],['neuropsicologia']),('d',['desenhos','inquérito','HTP'],['desenhos'])]:
        r=fonte(id=id);f=json.loads(r['notas']);f['topicos']=tags;f['dominios']=dom;r['notas']=json.dumps(f);rows.append(r)
    assert [x['id'] for x in ca.recuperar(pergunta,dominio,rows)]==esperados
