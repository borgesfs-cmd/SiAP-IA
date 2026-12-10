"""Apoio rastreável: dados quantitativos, cálculo explícito e descrição visual.

Nenhuma norma de instrumento é inventada. Imagens não produzem inferências sobre
personalidade, saúde mental ou diagnóstico. Relatórios persistem como registros
versionados, com digest na auditoria existente, no mesmo banco do caso.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import re
from collections import Counter
from sqlalchemy import select
from . import avaliacoes as av, arquivos_avaliacao as arq
from .catalogo import ErroValidacao, auditar
from .models import RegistroAuditoria

MARCADOR = '\n\n[SYNAPSI_EVIDENCIA_V1]\n'
METODOS = {'soma': 'Soma dos itens', 'media': 'Média dos itens', 'acertos': 'Contagem de acertos'}
PAPEIS = {'casa': 'Casa', 'arvore': 'Árvore', 'pessoa': 'Pessoa', 'outro': 'Outro desenho'}


# Estrutura comum a qualquer finalidade, inclusive processos sem testagem.
PADRAO_AVALIATIVO = [
    ('procedimentos', 'Procedimentos e origem dos dados', 'Identifique entrevistas, observações, documentos e instrumentos utilizados; separe dados observados, relatos, transcrições e simulações.'),
    ('correcao', 'Correção e organização dos dados', 'Registre regras, resultados e conferências. Quando não houver teste ou escore, descreva a organização qualitativa e justifique o que não se aplica.'),
    ('analise', 'Análise das evidências', 'Explique o significado dos achados e examine qualidade dos dados, contexto, convergências e contradições entre fontes.'),
    ('interpretacao', 'Interpretação fundamentada', 'Relacione evidências e referências às hipóteses. Diferencie achado, hipótese e conclusão; explicite quando faltar suporte.'),
    ('sintese_integrada', 'Síntese integrada em resposta à demanda', 'Responda à pergunta avaliativa com o grau de sustentação disponível, sem reduzir a avaliação a um teste ou extrapolar as evidências.'),
]


def numero(valor):
    """Sem inferir números de intervalos, rótulos, separadores de milhar ou vazios."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return float(valor) if math.isfinite(valor) else None
    if not isinstance(valor, str) or not re.fullmatch(r'[+-]?\d+(?:[.,]\d+)?', valor.strip()):
        return None
    n = float(valor.strip().replace(',', '.'))
    return n if math.isfinite(n) else None


def _texto(valor, campo, limite=4000, obrigatorio=False):
    if not isinstance(valor, str) or len(valor) > limite or (obrigatorio and not valor.strip()):
        raise ErroValidacao(f'Confira {campo}: texto de até {limite} caracteres' + (' obrigatório.' if obrigatorio else '.'))
    av.verificar_sem_identificadores(valor)
    return valor.strip()


def _tokens(valor, campo):
    valor = _texto(valor, campo, 10000, True)
    # Ponto e vírgula ou quebra de linha; vírgula é separador decimal.
    tokens = re.split(r'[;\n]', valor)
    if not 1 <= len(tokens) <= 200 or any(not x.strip() for x in tokens):
        raise ErroValidacao('Informe de 1 a 200 respostas, sem omissões, separadas por ponto e vírgula ou por linha.')
    return [x.strip() for x in tokens]


def calcular(s, *, metodo, respostas, instrumento, medida, referencia, gabarito='', inversos='', minimo='', maximo=''):
    if metodo not in METODOS:
        raise ErroValidacao('Escolha soma, média ou contagem de acertos.')
    instrumento = _texto(instrumento, 'instrumento / versão', 200, True)
    medida = _texto(medida, 'medida', 200, True)
    referencia = _texto(referencia, 'referência da regra de cálculo', 1000, True)
    tokens = _tokens(respostas, 'respostas')
    inversos = _texto(inversos, 'itens invertidos', 1000)
    minimo, maximo = _texto(minimo, 'mínimo', 40), _texto(maximo, 'máximo', 40)
    gabarito = _texto(gabarito, 'gabarito', 10000)
    if metodo == 'acertos':
        if inversos or minimo or maximo:
            raise ErroValidacao('Itens invertidos e limites de escala são usados somente na soma ou média.')
        chave = _tokens(gabarito, 'gabarito')
        if len(chave) != len(tokens):
            raise ErroValidacao('Respostas e gabarito devem ter a mesma quantidade de itens.')
        itens = [{'item': i + 1, 'resposta': r, 'chave': c, 'valor': int(r.casefold() == c.casefold())}
                 for i, (r, c) in enumerate(zip(tokens, chave))]
        valor = sum(x['valor'] for x in itens)
        unidade = 'acertos'
    else:
        if gabarito:
            raise ErroValidacao('O gabarito é usado somente na contagem de acertos.')
        vals = [numero(x) for x in tokens]
        if any(x is None or abs(x) > 1_000_000 for x in vals):
            raise ErroValidacao('Soma/média exigem respostas numéricas finitas entre -1.000.000 e 1.000.000.')
        baixos, altos = numero(minimo), numero(maximo)
        if bool(minimo) != bool(maximo) or ((minimo or maximo) and (baixos is None or altos is None or baixos >= altos)):
            raise ErroValidacao('Informe os dois limites numéricos da escala, com mínimo menor que máximo.')
        if baixos is not None and any(not baixos <= x <= altos for x in vals):
            raise ErroValidacao('Há resposta fora dos limites informados da escala.')
        posicoes = []
        if inversos:
            if baixos is None:
                raise ErroValidacao('Itens invertidos exigem mínimo e máximo da escala.')
            try:
                posicoes = [int(x.strip()) for x in inversos.split(';')]
            except ValueError as exc:
                raise ErroValidacao('Informe posições inteiras, separadas por ponto e vírgula.') from exc
            if len(set(posicoes)) != len(posicoes) or any(x < 1 or x > len(vals) for x in posicoes):
                raise ErroValidacao('Itens invertidos devem ter posições únicas existentes na lista de respostas.')
        itens = [{'item': i + 1, 'resposta': tokens[i], 'invertido': i + 1 in posicoes,
                  'valor': baixos + altos - x if i + 1 in posicoes else x} for i, x in enumerate(vals)]
        valor = math.fsum(x['valor'] for x in itens)
        if metodo == 'media':
            valor /= len(itens)
        unidade = 'pontos brutos' if metodo == 'soma' else 'pontos por item'
    return {'tipo': 'calculo', 'versao': 1, 'instrumento': instrumento, 'medida': medida, 'metodo': metodo,
            'regra': METODOS[metodo], 'valor': valor, 'unidade': unidade, 'itens': itens,
            'referencia': referencia, 'minimo': minimo, 'maximo': maximo,
            'sintese': f'{METODOS[metodo]} de {len(itens)} itens: {valor:g} {unidade}. Regra informada pelo profissional.',
            'limites': ['Cálculo aritmético com a regra informada; não verifica a validade dessa regra para um teste comercial.',
                        'Sem conversão normativa, ponto de corte, classificação clínica ou diagnóstico automático.']}


def salvar(s, avaliacao_id, resultado, *, confirmo=False):
    if confirmo is not True:
        raise ErroValidacao('Confirme a conferência dos dados e das fontes antes de salvar.')
    av._avaliacao(s, avaliacao_id)
    titulo = {'calculo': 'Cálculo conferido', 'desenhos': 'Descrição visual integrada', 'integracao': 'Integração profissional'}[resultado['tipo']]
    serializado = json.dumps(resultado, ensure_ascii=False, allow_nan=False, sort_keys=True)
    conteudo = titulo + '\n' + resultado['sintese'] + MARCADOR + serializado
    r = av.adicionar_registro(s, avaliacao_id, tipo='Outro', data=av.hoje(), conteudo=conteudo)
    auditar(s, 'salvar_apoio_resultados', 'registro_avaliacao', r.id,
            sha256=hashlib.sha256(conteudo.encode()).hexdigest(), tipo=resultado['tipo'], versao=1)
    return r


def evidencias_salvas(s, a):
    registros = {r.id: r for r in a.registros if MARCADOR in r.conteudo}
    if not registros:
        return [], []
    eventos = list(s.scalars(select(RegistroAuditoria).where(RegistroAuditoria.acao == 'salvar_apoio_resultados',
        RegistroAuditoria.entidade == 'registro_avaliacao', RegistroAuditoria.entidade_id.in_(registros))))
    hashes = {e.entidade_id: json.loads(e.detalhes).get('sha256') for e in eventos}
    saida, alertas = [], []
    for id, r in registros.items():
        if hashes.get(id) != hashlib.sha256(r.conteudo.encode()).hexdigest():
            alertas.append(f'Registro {id}: evidência alterada ou sem origem de cálculo verificável; excluída do dashboard.')
            continue
        try:
            d = json.loads(r.conteudo.split(MARCADOR, 1)[1])
            if d.get('versao') != 1 or d.get('tipo') not in {'calculo', 'desenhos', 'integracao'}:
                raise ValueError()
        except (ValueError, TypeError, AttributeError):
            alertas.append(f'Registro {id}: formato de evidência não reconhecido.')
            continue
        saida.append({**d, 'registro_id': id, 'data': r.data.isoformat()})
    return saida, alertas


def dashboard(s, avaliacao_id):
    a = av._avaliacao(s, avaliacao_id, exigir_em_andamento=False)
    salvos, alertas = evidencias_salvas(s, a)
    linhas = []
    for ap in a.aplicacoes:
        situacao = av.pode_uso_profissional(s, ap.versao_id, finalidade_id=a.finalidade_id)
        for r in ap.resultados:
            p = numero(r.percentil)
            problemas = []
            if not r.referencia.strip():
                problemas.append('Referência normativa não informada.')
            if r.percentil.strip() and (p is None or not 0 <= p <= 100):
                problemas.append('Percentil textual, intervalar ou fora de 0–100: mantido na tabela, fora do gráfico.')
                p = None
            if not situacao.liberado:
                problemas.append('Elegibilidade atual da versão requer conferência: ' + situacao.motivo)
            linhas.append({'id': f'resultado-{r.id}', 'origem': 'transcrito', 'instrumento': ap.versao.rotulo,
                'versao_id': ap.versao_id, 'medida': r.medida, 'data': ap.data_aplicacao.isoformat(),
                'bruto': r.escore_bruto, 'padrao': r.escore_padrao, 'percentil': p,
                'percentil_original': r.percentil, 'classificacao': r.classificacao,
                'referencia': r.referencia, 'alertas': problemas})
    for d in salvos:
        if d['tipo'] == 'calculo':
            linhas.append({'id': f"calculo-{d['registro_id']}", 'origem': 'calculado_regra_informada',
                'instrumento': d['instrumento'], 'medida': d['medida'], 'data': d['data'],
                'bruto': str(d['valor']), 'padrao': '', 'percentil': None, 'percentil_original': '',
                'classificacao': '', 'referencia': d['referencia'], 'alertas': d['limites'],
                'regra': d['regra'], 'itens': len(d['itens']), 'unidade': d['unidade']})
    sugestoes = []
    for x in linhas:
        texto = f"{x['instrumento']} · {x['medida']}: "
        if x['percentil'] is not None:
            texto += f"percentil {x['percentil']:g} transcrito da referência informada. "
            texto += 'Confirme o grupo normativo e a direção da medida antes de atribuir significado ao desempenho.'
        elif x['origem'] != 'transcrito':
            texto += f"{x['bruto']} {x['unidade']} pela regra {x['regra']}. Falta conferir a interpretação na referência do instrumento."
        else:
            texto += 'resultado disponível na tabela, sem percentil numérico válido para o gráfico.'
        sugestoes.append({'evidencia_id': x['id'], 'texto': texto})
    return {'avaliacao_id': a.id, 'codigo': a.codigo, 'finalidade': a.finalidade.nome,
        'metricas': {'medidas': len(linhas), 'percentis_plotaveis': sum(x['percentil'] is not None for x in linhas),
                     'medidas_com_referencia': sum(bool(x['referencia'].strip()) for x in linhas),
                     'anexos': len(arq.listar(s, a.id))}, 'linhas': linhas, 'evidencias': salvos,
        'alertas': alertas, 'sugestoes': sugestoes,
        'padrao_avaliativo': [{'campo': c, 'titulo': t, 'orientacao': o} for c, t, o in PADRAO_AVALIATIVO],
        'orientacoes': ['Percentis são posições na distribuição normativa; não representam porcentagem de acertos.',
          'Medidas de construtos, direções e normas diferentes não geram uma média global ou classificação automática.',
          'Mudanças entre aplicações exigem examinar normas, intervalo, efeito de prática e erro de medida.',
          'Integre entrevistas, inquéritos e observações; registre convergências, divergências e hipóteses alternativas.']}


def descrever_imagem(conteudo, limiar=180):
    from PIL import Image, ImageOps
    if type(limiar) is not int or not 80 <= limiar <= 230:
        raise ErroValidacao('Use um limiar de leitura entre 80 e 230.')
    try:
        with Image.open(io.BytesIO(conteudo)) as original:
            if original.width * original.height > 16_000_000 or original.format not in {'PNG', 'JPEG', 'WEBP'}:
                raise ErroValidacao('Selecione uma imagem válida de até 16 megapixels.')
            original.load()
            imagem = ImageOps.exif_transpose(original).convert('RGBA')
            fundo = Image.new('RGBA', imagem.size, 'white')
            fundo.alpha_composite(imagem)
            im = fundo.convert('L')
            tamanho = im.size
            im.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            mascara = im.point(lambda p: 255 if p < limiar else 0, mode='1')
            bbox = mascara.getbbox()
            w, h = im.size
            area = w * h
            marcados = mascara.histogram()[255]
            razao = marcados / area
            limites = []
            if bbox is None:
                limites.append('Não foram encontrados pixels escuros com esse limiar. Confira imagem e contraste.')
            if razao > .6:
                limites.append('Grande parte da imagem é escura; fundo, sombras ou fotografia podem impedir a segmentação.')
            if bbox and (bbox[0] == 0 or bbox[1] == 0 or bbox[2] == w or bbox[3] == h):
                limites.append('Marcas atingem a borda: conferir enquadramento, recorte, texto ou sombra.')
            return {'largura_original': tamanho[0], 'altura_original': tamanho[1], 'limiar': limiar,
                'pixels_escuros_pct': round(100 * razao, 3),
                'caixa_pct': [round(100 * x / (w if i % 2 == 0 else h), 3) for i, x in enumerate(bbox)] if bbox else None,
                'limites': limites}
    except ErroValidacao:
        raise
    except Exception as exc:
        raise ErroValidacao('Não foi possível ler a imagem; use um desenho PNG, JPG ou WEBP válido.') from exc


def integrar_desenhos(s, avaliacao_id, *, itens, limiar=180):
    av._avaliacao(s, avaliacao_id, exigir_em_andamento=False)
    if not isinstance(itens, list) or not 1 <= len(itens) <= 6:
        raise ErroValidacao('Selecione de 1 a 6 desenhos do mesmo processo.')
    vistos, dados = set(), []
    for item in itens:
        if not isinstance(item, dict) or set(item) != {'anexo_id', 'papel'} or type(item['anexo_id']) is not int or not isinstance(item['papel'], str) or item['papel'] not in PAPEIS:
            raise ErroValidacao('Confira o anexo e a identificação de cada desenho.')
        if item['anexo_id'] in vistos:
            raise ErroValidacao('Não repita o mesmo anexo na integração.')
        vistos.add(item['anexo_id'])
        anexo = arq.carregar(s, item['anexo_id'])
        if anexo.avaliacao_id != avaliacao_id or anexo.categoria not in {'desenho', 'analise_grafica'} or not anexo.tipo.startswith('image/'):
            raise ErroValidacao('Selecione somente desenhos ou materiais gráficos em imagem deste processo.')
        info = descrever_imagem(anexo.conteudo, limiar)
        dados.append({'anexo_id': anexo.id, 'sha256': anexo.sha256, 'papel': item['papel'],
                      'rotulo': PAPEIS[item['papel']], 'descricao': anexo.descricao, **info})
    papeis = Counter(x['papel'] for x in dados)
    faltantes = [PAPEIS[p] for p in ('casa', 'arvore', 'pessoa') if not papeis[p]]
    sintese = f"Leitura descritiva de {len(dados)} imagens identificadas pelo profissional: " + ', '.join(x['rotulo'] for x in dados) + '.'
    if faltantes:
        sintese += ' Conjunto Casa–Árvore–Pessoa incompleto: falta ' + ', '.join(faltantes) + '.'
    return {'tipo': 'desenhos', 'versao': 1, 'itens': dados, 'faltantes': faltantes, 'sintese': sintese,
        'limites': ['Medidas relativas ao arquivo e ao limiar escolhido, sem calibração de tamanho físico ou pressão do traço.',
          'Pixels escuros incluem desenho, texto, sombras e fundo. A caixa delimita marcas, não reconhece objetos ou elementos do desenho.',
          'A leitura visual não infere personalidade, saúde mental, diagnóstico nem significado projetivo.',
          'Reconhecimento de respostas/texto por OCR e correção de folhas por imagem ainda não estão implementados.'],
        'proximos_passos': ['Confira o enquadramento e compare as imagens originais.',
          'Confronte descrições com o inquérito e registre a análise profissional com a referência utilizada.',
          'Descreva convergências, divergências e limites antes de integrar os desenhos a uma conclusão.']}


def integracao_profissional(s, avaliacao_id, *, demanda, hipotese, evidencias, divergencias, alternativas, limites, conduta, referencia, desenvolvimento=None):
    a = av._avaliacao(s, avaliacao_id)
    campos = {k: _texto(v, k, 6000, True) for k, v in locals().copy().items()
              if k in {'demanda', 'hipotese', 'evidencias', 'divergencias', 'alternativas', 'limites', 'conduta', 'referencia'}}
    # Integrações históricas permanecem legíveis. Novos registros estruturados
    # exigem o conjunto completo e preservam as fontes no momento da redação.
    desenvolvimento_validado = {}
    if desenvolvimento is not None:
        esperados = {c for c, _, _ in PADRAO_AVALIATIVO}
        if not isinstance(desenvolvimento, dict) or set(desenvolvimento) != esperados:
            raise ErroValidacao('Preencha todas as etapas do desenvolvimento da avaliação.')
        desenvolvimento_validado = {c: _texto(desenvolvimento[c], titulo, 6000, True)
                                   for c, titulo, _ in PADRAO_AVALIATIVO}
    desenvolvimento_texto = ''.join('\n' + titulo + ': ' + desenvolvimento_validado[c]
                                    for c, titulo, _ in PADRAO_AVALIATIVO) if desenvolvimento_validado else ''
    return {'tipo': 'integracao', 'versao': 1, 'campos': campos,
            'padrao_avaliativo_versao': 1 if desenvolvimento_validado else None,
            'desenvolvimento': desenvolvimento_validado,
            'sintese': 'Integração registrada pelo profissional: ' + campos['demanda'] + '\nHipótese em exame: ' + campos['hipotese'] +
                       desenvolvimento_texto + '\nEvidências: ' + campos['evidencias'] + '\nDivergências: ' + campos['divergencias'] +
                       '\nAlternativas: ' + campos['alternativas'] + '\nLimites: ' + campos['limites'] +
                       '\nConduta: ' + campos['conduta'] + '\nReferências: ' + campos['referencia'],
            'fontes_no_momento': {'resultados': [r.id for ap in a.aplicacoes for r in ap.resultados],
                                 'anexos': [x.id for x in arq.listar(s, a.id)],
                                 'registros': [r.id for r in a.registros]},
            'autoria': 'Profissional; o sistema organiza os campos sem produzir conclusão clínica automática.'}
