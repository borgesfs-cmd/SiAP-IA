from siap.fluxo import calcular


def test_avaliacao_vazia_nao_aparece_completa():
    p = calcular("  ", [], [], [])
    assert len(p.pendencias) == 4
    assert not p.resultados_completos
    assert not p.documentos_completos


def test_uma_aplicacao_sem_resultado_mantem_pendencia():
    p = calcular("Demanda sintética", [1], [[1], []], ["emitido"])
    assert not p.resultados_completos
    assert p.aplicacoes_com_resultados == 1
    assert len(p.pendencias) == 1


def test_rascunho_nao_equivale_a_documento_emitido():
    p = calcular("Demanda sintética", [1], [[1]], ["rascunho", "emitido"])
    assert not p.documentos_completos
    assert p.documentos_emitidos == 1


def test_registros_presentes_nao_geram_pendencias_administrativas():
    p = calcular("Demanda sintética", [1], [[1], [2]], ["emitido"])
    assert p.resultados_completos
    assert p.documentos_completos
    assert not p.pendencias
