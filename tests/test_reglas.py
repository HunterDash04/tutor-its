import pytest

import reglas_diagnostico as r


def test_mapeo_de_resultados_de_oulad_a_tres_estados():
    assert r.etiquetar_estado_cognitivo('Fail') == r.ESTADO_RIESGO
    assert r.etiquetar_estado_cognitivo('Withdrawn') == r.ESTADO_RIESGO
    assert r.etiquetar_estado_cognitivo('Pass') == r.ESTADO_NORMAL
    assert r.etiquetar_estado_cognitivo('Distinction') == r.ESTADO_DOMINIO
    assert r.etiquetar_estado_cognitivo('desconocido') == r.ESTADO_NORMAL


def test_calibracion_contiene_los_valores_reportados_en_la_tesis():
    c = r.calibracion()
    assert c['alfa'] == pytest.approx(0.2)
    assert c['umbral_riesgo'] == pytest.approx(-0.048, abs=1e-3)
    assert c['umbral_dominio'] == pytest.approx(0.173, abs=1e-3)
    assert c['umbral_riesgo'] < 0 < c['umbral_dominio']
    assert sum(c['prevalencia_objetivo'].values()) == pytest.approx(1.0, abs=1e-2)
    assert c['razon_verosimilitud'] == pytest.approx(18.0, abs=0.1)
    assert c['p_valor'] < 0.001


def test_estado_por_indice_respeta_los_umbrales():
    c = r.calibracion()
    assert r.estado_por_indice(c['umbral_riesgo'] - 0.001) == r.ESTADO_RIESGO
    assert r.estado_por_indice(c['umbral_riesgo']) == r.ESTADO_NORMAL
    assert r.estado_por_indice(0.0) == r.ESTADO_NORMAL
    assert r.estado_por_indice(c['umbral_dominio']) == r.ESTADO_NORMAL
    assert r.estado_por_indice(c['umbral_dominio'] + 0.001) == r.ESTADO_DOMINIO


def test_indice_es_media_movil_exponencial():
    alfa = r.calibracion()['alfa']
    # éxito inesperado (p=0.2): residuo +0.8
    assert r.actualizar_indice(0.0, True, 0.2) == pytest.approx(alfa * 0.8)
    # fallo inesperado (p=0.9): residuo -0.9
    assert r.actualizar_indice(0.0, False, 0.9) == pytest.approx(alfa * -0.9)
    # con residuo cero el índice decae hacia 0 por el factor (1 - alfa)
    assert r.actualizar_indice(0.5, True, 1.0) == pytest.approx(0.5 * (1 - alfa))


def test_exitos_sostenidos_llevan_a_dominio_y_fallos_a_riesgo():
    arriba = abajo = 0.0
    for _ in range(15):
        arriba = r.actualizar_indice(arriba, True, 0.55)
        abajo = r.actualizar_indice(abajo, False, 0.55)
    assert r.estado_por_indice(arriba) == r.ESTADO_DOMINIO
    assert r.estado_por_indice(abajo) == r.ESTADO_RIESGO


def test_rendimiento_igual_al_esperado_mantiene_el_indice_cerca_de_cero():
    # 3 de cada 5 con p = 0.6: el rendimiento coincide con lo predicho, así que el índice promedia ~0
    patron = [True, True, False, True, False]
    idx, valores = 0.0, []
    for i in range(200):
        idx = r.actualizar_indice(idx, patron[i % 5], 0.6)
        valores.append(idx)
    assert abs(sum(valores[50:]) / len(valores[50:])) < 0.03


def test_un_fallo_inesperado_aislado_cruza_el_umbral_de_riesgo():
    # Con alfa = 0.2 y umbral de -0.048, un solo fallo con p = 0.6 desde un índice de 0 ya
    # cae en Riesgo; el estado se recupera con los aciertos siguientes.
    idx = r.actualizar_indice(0.0, False, 0.6)
    assert r.estado_por_indice(idx) == r.ESTADO_RIESGO
    for _ in range(3):
        idx = r.actualizar_indice(idx, True, 0.6)
    assert r.estado_por_indice(idx) == r.ESTADO_NORMAL


@pytest.mark.parametrize('seg,n,ok,atraso,esperado', [
    (100, 1, 1, 0, r.ESTADO_DOMINIO),
    (300, 3, 1, 0, r.ESTADO_NORMAL),
    (100, 1, 0, 0, r.ESTADO_RIESGO),
    (100, 5, 1, 0, r.ESTADO_RIESGO),
    (100, 1, 1, 2, r.ESTADO_RIESGO),
    (450, 1, 1, 0, r.ESTADO_RIESGO),
])
def test_reglas_del_simulador_de_consola(seg, n, ok, atraso, esperado):
    assert r.diagnosticar_estado_vivo(seg, n, ok, atraso) == esperado


def test_gpa_historico_acotado_y_determinista():
    a = r.calcular_gpa_historico('HE Qualification', 1, 12345)
    assert a == r.calcular_gpa_historico('HE Qualification', 1, 12345)
    assert 8.0 <= a <= 20.0
    assert 8.0 <= r.calcular_gpa_historico('No Formal quals', 9, 1) <= 20.0
