"""Fiabilidad e integración del modelo en el producto."""
import hashlib, json, os, urllib.error
import numpy as np
import pytest
from utilidades import *
from its_web import db, servicio, codeforces
from motor_recomendacion import MotorRecomendacion, META_POR_ESTADO

EVALUADO = os.environ.get('ITS_MODELO_EVALUADO', '')
CALIB_EVALUADA = os.environ.get('ITS_CALIB_EVALUADA', '')
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()

# Fiabilidad
def test_R01_estado_reproducible_tras_reinicio():
    u, at = estudiante_listo()
    for r in (False, False, True, True, False):
        registrar_resultado(at, r, 1 if r else 2)
    usr = db.buscar_usuario(u)
    e1, c1, p1 = servicio.reconstruir(usr, db.intentos_de(usr['id']))
    db._engine = None                                  # simula un reinicio del servidor (nueva conexión)
    e2, c2, p2 = servicio.reconstruir(db.buscar_usuario(u), db.intentos_de(usr['id']))
    assert c1 == c2 and abs(e1.habilidad - e2.habilidad) < 1e-9 and p1['id'] == p2['id']

@pytest.mark.parametrize('falla,mensaje', [
    (OSError('sin red'), 'No se pudo conectar'),
    (None, 'demasiadas consultas'),
])
def test_R02_tolerancia_a_fallas_de_codeforces(monkeypatch, falla, mensaje):
    import urllib.request
    class Resp:
        def __enter__(s): return s
        def __exit__(s, *a): return False
        def read(s): return json.dumps({'status': 'FAILED', 'comment': 'Call limit exceeded'}).encode()
    def abrir(*a, **k):
        if falla: raise falla
        return Resp()
    monkeypatch.setattr(urllib.request, 'urlopen', abrir)
    with pytest.raises(codeforces.ErrorCodeforces, match=mensaje):
        codeforces.validar_handle('alguien')
    # en la interfaz, el error se muestra sin interrumpir la aplicación
    u = nuevo_usuario(); at = registrar(u)
    calibrar(at, 15.0, handle='alguien')
    assert not at.exception and any(mensaje in e.value for e in at.error)

# Integración del modelo
def test_I01_modelo_publicado_es_el_evaluado():
    if not EVALUADO:
        pytest.skip('Defina ITS_MODELO_EVALUADO e ITS_CALIB_EVALUADA con los archivos generados por entrenar_recomendador.py')
    assert sha('motor_recomendacion.pkl') == sha(EVALUADO)
    assert sha('calibracion_diagnostico.json') == sha(CALIB_EVALUADA)

def test_I02_probabilidad_de_la_app_igual_a_la_del_modelo():
    motor = MotorRecomendacion('motor_recomendacion.pkl')
    difs = []
    for gpa in (10.0, 15.0, 18.0):
        u, at = estudiante_listo(gpa)
        for paso in range(8):
            usr = db.buscar_usuario(u)
            hist = db.intentos_de(usr['id'])
            est, _, pend = servicio.reconstruir(usr, hist[:-1] + [dict(hist[-1], registrado_en=None)])
            fila = motor.catalogo[motor.catalogo['id_problema'] == pend['id_problema']]
            p_offline = float(motor.probabilidades(est, fila)[0])
            difs.append(abs(p_offline - pend['p_exito']))
            registrar_resultado(at, paso % 3 != 0, 1 if paso % 3 else 3)
    assert max(difs) < 1e-9, max(difs)
    test_I02_probabilidad_de_la_app_igual_a_la_del_modelo.difs = difs

def test_I03_politica_zdp_elige_entre_los_cinco_mas_cercanos_a_la_meta():
    motor = MotorRecomendacion('motor_recomendacion.pkl')
    from motor_recomendacion import EstadoEstudiante
    rng = np.random.default_rng(7)
    for estado in ('Riesgo - x', 'Aprendizaje Normal - x', 'Dominio Alto - x'):
        for hab in (900.0, 1150.0, 1400.0):
            est = EstadoEstudiante(hab)
            elegido, cat, meta = motor.recomendar(est, estado, rng=rng)
            assert meta == META_POR_ESTADO[estado.split(' - ')[0]]
            assert cat in elegido['categorias']
            cand = motor.catalogo[motor.catalogo['categorias'].apply(lambda cs: cat in cs) & motor.catalogo['rating'].notna()]
            cand = cand.assign(_d=(cand['rating'] - hab).abs()).nsmallest(400, '_d')
            p = motor.probabilidades(est, cand)
            umbral = np.sort(np.abs(p - meta))[4]
            assert abs(elegido['p_exito'] - meta) <= umbral + 1e-12
