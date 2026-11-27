import time

import numpy as np
import pytest

from its_web import db, servicio
from reglas_diagnostico import ESTADO_DOMINIO, ESTADO_NORMAL, ESTADO_RIESGO, calibracion


def test_habilidad_inicial_segun_gpa():
    assert servicio.habilidad_inicial(20) == (1400.0, 'Alto rendimiento')
    assert servicio.habilidad_inicial(17.0) == (1400.0, 'Alto rendimiento')
    assert servicio.habilidad_inicial(16.9) == (1150.0, 'Promedio')
    assert servicio.habilidad_inicial(13.0) == (1150.0, 'Promedio')
    assert servicio.habilidad_inicial(12.9) == (900.0, 'Nivelación')
    assert servicio.habilidad_inicial(0) == (900.0, 'Nivelación')


def _registrar_siguiente(motor, u, resultado, envios=1):
    it = servicio.recomendacion_actual(motor, u)
    return it, servicio.registrar(u, it, resultado, envios, 'manual')


def test_usuario_nuevo_recibe_una_recomendacion_y_queda_pendiente(motor, estudiante):
    it = servicio.recomendacion_actual(motor, estudiante)
    assert it['registrado_en'] is None and it['estado_previo'] == ESTADO_NORMAL
    assert it['meta'] == 0.60 and 0 < it['p_exito'] < 1 and it['mostrado_en'] > 0
    # volver a pedirla devuelve la misma, no crea otra
    assert servicio.recomendacion_actual(motor, estudiante)['id'] == it['id']
    assert len(db.intentos_de(estudiante['id'])) == 1


def test_registrar_resultado_guarda_diagnostico_y_habilidad(motor, estudiante):
    it, diag = _registrar_siguiente(motor, estudiante, 'resuelto', 1)
    guardado = db.intentos_de(estudiante['id'])[0]
    assert guardado['resultado'] == 'resuelto' and guardado['envios'] == 1 and guardado['modo'] == 'manual'
    assert guardado['estado_resultante'] == diag and guardado['habilidad_despues'] > 0
    assert guardado['tiempo_s'] >= 0 and guardado['registrado_en'] is not None


def test_tras_registrar_se_genera_una_recomendacion_nueva_distinta(motor, estudiante):
    a, _ = _registrar_siguiente(motor, estudiante, 'resuelto')
    b = servicio.recomendacion_actual(motor, estudiante)
    assert b['id'] != a['id'] and b['id_problema'] != a['id_problema']


def test_omitir_no_modifica_habilidad_ni_estado(motor, estudiante):
    _, diag = _registrar_siguiente(motor, estudiante, 'omitido', None)
    assert diag is None
    est, estado, _ = servicio.reconstruir(db.usuario_por_id(estudiante['id']), db.intentos_de(estudiante['id']))
    assert est.habilidad == estudiante['habilidad_inicial'] and estado == ESTADO_NORMAL and est.n == 0
    assert len(est.vistos) == 1        # pero ese problema no se vuelve a ofrecer


def test_exito_con_mas_de_un_envio_no_cuenta_como_primer_envio(motor, estudiante):
    _registrar_siguiente(motor, estudiante, 'resuelto', 3)
    r = servicio.resumen(estudiante)
    assert r['n_resueltos'] == 1 and r['n_primer_envio'] == 0


def test_fallos_seguidos_llevan_a_riesgo_y_exitos_a_dominio(motor, estudiante):
    for _ in range(12):
        _registrar_siguiente(motor, estudiante, 'no_resuelto', 3)
    assert servicio.resumen(estudiante)['estado_cognitivo'] == ESTADO_RIESGO
    # el siguiente problema se pide con la meta de riesgo (0.75)
    assert servicio.recomendacion_actual(motor, estudiante)['meta'] == 0.75

    otro = db.crear_usuario('beto', 'h', 'Beto')
    db.actualizar_usuario(otro, habilidad_inicial=1150.0)
    b = db.usuario_por_id(otro)
    for _ in range(12):
        _registrar_siguiente(motor, b, 'resuelto', 1)
    assert servicio.resumen(b)['estado_cognitivo'] == ESTADO_DOMINIO
    assert servicio.recomendacion_actual(motor, b)['meta'] == 0.45


def test_el_estado_guardado_coincide_con_el_indice_calibrado(motor, estudiante):
    for _ in range(6):
        _registrar_siguiente(motor, estudiante, 'resuelto', 1)
    est, estado, _ = servicio.reconstruir(estudiante, db.intentos_de(estudiante['id']))
    c = calibracion()
    esperado = ESTADO_DOMINIO if est.indice_rendimiento > c['umbral_dominio'] else \
        ESTADO_RIESGO if est.indice_rendimiento < c['umbral_riesgo'] else ESTADO_NORMAL
    assert estado == esperado


def test_reconstruir_es_determinista(motor, estudiante):
    for i in range(8):
        _registrar_siguiente(motor, estudiante, 'resuelto' if i % 3 else 'no_resuelto', 1 + i % 2)
    h = db.intentos_de(estudiante['id'])
    a, ea, _ = servicio.reconstruir(estudiante, h)
    b, eb, _ = servicio.reconstruir(estudiante, h)
    assert (a.habilidad, a.indice_rendimiento, ea) == (b.habilidad, b.indice_rendimiento, eb)


def test_resumen_para_el_panel_de_progreso(motor, estudiante):
    for i in range(5):
        _registrar_siguiente(motor, estudiante, 'resuelto' if i < 3 else 'no_resuelto', 1)
    r = servicio.resumen(estudiante)
    assert r['n_hechos'] == 5 and r['n_resueltos'] == 3
    assert len(r['dominio']) == 11 and r['mas_debil'] in set(r['dominio']['Categoría'])
    assert (r['dominio']['Problemas'] > 0).any()


def test_resumen_sin_historial_no_falla(estudiante):
    r = servicio.resumen(estudiante)
    assert r['n_hechos'] == 0 and r['mas_debil'] is None and r['estado_cognitivo'] == ESTADO_NORMAL


def test_el_motivo_explica_la_recomendacion_segun_el_estado():
    assert 'debajo de lo esperado' in servicio.motivo(ESTADO_RIESGO, 'Grafos', 0.75)
    assert 'superaron lo esperado' in servicio.motivo(ESTADO_DOMINIO, 'Grafos', 0.45)
    assert 'acorde a lo esperado' in servicio.motivo(ESTADO_NORMAL, 'Grafos', 0.6)
    assert '75%' in servicio.motivo(ESTADO_RIESGO, 'Grafos', 0.75)


def test_sesion_larga_sin_repetir_problemas(motor, estudiante):
    ids = []
    rng = np.random.default_rng(3)
    for _ in range(60):
        it, _ = _registrar_siguiente(motor, estudiante, 'resuelto' if rng.random() < 0.6 else 'no_resuelto', 1)
        ids.append(it['id_problema'])
    assert len(set(ids)) == 60


def test_el_ciclo_recomendar_y_registrar_responde_en_menos_de_un_segundo(motor, estudiante):
    tiempos = []
    for _ in range(15):
        t0 = time.perf_counter()
        _registrar_siguiente(motor, estudiante, 'resuelto', 1)
        tiempos.append(time.perf_counter() - t0)
    assert np.percentile(tiempos, 95) < 1.0


def test_historial_persiste_entre_sesiones_de_la_aplicacion(motor, estudiante):
    for _ in range(4):
        _registrar_siguiente(motor, estudiante, 'resuelto', 1)
    antes = servicio.resumen(estudiante)
    db._engine.dispose(); db._engine = None        # simula reiniciar la aplicación (base en archivo)
    despues = servicio.resumen(db.usuario_por_id(estudiante['id']))
    assert (antes['habilidad'], antes['n_hechos']) == (despues['habilidad'], despues['n_hechos'])
