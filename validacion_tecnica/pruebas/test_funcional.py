"""Adecuación funcional: casos P01–P18 de la Tabla de pruebas funcionales (ISO/IEC 25010)."""
import pytest
from utilidades import *
from its_web import db, seguridad, codeforces, servicio

def _usuario(u):
    return db.buscar_usuario(u)

def _intentos(u):
    return db.intentos_de(_usuario(u)['id'])

# HU-06 / privacidad
def test_P01_registro_sin_aceptar_aviso():
    u = nuevo_usuario()
    at = registrar(u, acepta=False)
    assert any('aceptar el aviso' in e.value for e in at.error)
    assert _usuario(u) is None

def test_P02_registro_valido_con_consentimiento():
    u = nuevo_usuario()
    at = registrar(u)
    usr = _usuario(u)
    assert usr is not None and usr['rol'] == 'estudiante'
    from sqlalchemy import select
    with db.motor_bd().connect() as c:
        filas = c.execute(select(db.consentimientos).where(db.consentimientos.c.usuario_id == usr['id'])).fetchall()
    assert len(filas) == 1 and filas[0].version_aviso

# HU-01
@pytest.mark.parametrize('gpa,esperada', [(18.0, 1400.0), (15.0, 1150.0), (10.0, 900.0)])
def test_P03_calibracion_inicial(gpa, esperada):
    u, at = estudiante_listo(gpa)
    assert _usuario(u)['habilidad_inicial'] == esperada
    it = _intentos(u)[0]                      # primer ejercicio elegido con esa habilidad
    assert abs(it['rating'] - esperada) <= 800

# HU-02
def test_P04_recomendacion_con_explicacion_y_enlace():
    u, at = estudiante_listo()
    it = _intentos(u)[0]
    t = textos(at)
    assert it['id_problema'] in t and 'Dificultad' in t and 'Probabilidad estimada' in t
    assert 0.0 < it['p_exito'] < 1.0 and it['meta'] == 0.60
    enlaces = [b for b in at.get('link_button')]
    assert enlaces and 'codeforces.com' in enlaces[0].proto.url

# HU-03
def test_P05_registro_manual_y_tiempo():
    u, at = estudiante_listo()
    registrar_resultado(at, True, 2)
    it = _intentos(u)[0]
    assert it['resultado'] == 'resuelto' and it['envios'] == 2 and it['modo'] == 'manual'
    assert it['tiempo_s'] is not None and it['tiempo_s'] >= 0 and it['estado_resultante']
    assert len(_intentos(u)) == 2            # se generó el siguiente ejercicio

# HU-04
def test_P06_P07_adaptacion_del_estado():
    u, at = estudiante_listo()
    registrar_resultado(at, False, 3); registrar_resultado(at, False, 2)
    its = _intentos(u)
    assert its[1]['estado_resultante'].startswith('Riesgo')
    assert its[2]['estado_previo'].startswith('Riesgo') and its[2]['meta'] == 0.75   # P06
    for _ in range(6):
        registrar_resultado(at, True, 1)
        if _intentos(u)[-2]['estado_resultante'].startswith('Aprendizaje Normal'):
            break
    assert _intentos(u)[-2]['estado_resultante'].startswith('Aprendizaje Normal')   # P07

# Verificación en Codeforces (API simulada)
class APIFalsa:
    def __init__(self, envios=None, error=None):
        self.envios, self.error = envios or [], error
    def __call__(self, metodo, **params):
        if self.error:
            raise codeforces.ErrorCodeforces(self.error)
        if metodo == 'user.info':
            return [{'handle': params['handles'].strip()}]
        return self.envios

def _envio(pid, veredicto, t):
    return {'problem': {'contestId': int(''.join(ch for ch in pid if ch.isdigit())), 'index': ''.join(ch for ch in pid if ch.isalpha())},
            'verdict': veredicto, 'creationTimeSeconds': t}

def test_P08_verificacion_envio_aceptado(monkeypatch):
    monkeypatch.setattr(codeforces, '_llamar', APIFalsa())
    u, at = estudiante_listo(handle='Alumno_CF')
    it = _intentos(u)[0]
    t0 = it['mostrado_en']
    monkeypatch.setattr(codeforces, '_llamar', APIFalsa([_envio(it['id_problema'], 'WRONG_ANSWER', t0 + 60),
                                                         _envio(it['id_problema'], 'OK', t0 + 300)]))
    boton(at, 'Verificar en Codeforces').click().run()
    it = _intentos(u)[0]
    assert it['resultado'] == 'resuelto' and it['envios'] == 2 and it['modo'] == 'codeforces' and it['tiempo_s'] == 300

def test_P09_verificacion_sin_envios(monkeypatch):
    monkeypatch.setattr(codeforces, '_llamar', APIFalsa())
    u, at = estudiante_listo(handle='Alumno_CF2')
    boton(at, 'Verificar en Codeforces').click().run()
    assert any('Todavía no hay envíos' in w.value for w in at.warning)
    assert _intentos(u)[0]['registrado_en'] is None

def test_P10_usuario_codeforces_inexistente(monkeypatch):
    monkeypatch.setattr(codeforces, '_llamar', APIFalsa(error='Ese usuario no existe en Codeforces.'))
    u = nuevo_usuario(); at = registrar(u)
    calibrar(at, 15.0, handle='no_existe_xyz')
    assert any('no existe' in e.value for e in at.error)
    assert _usuario(u)['habilidad_inicial'] is None    # no se guarda un perfil con un handle inválido

# HU-02: saltar
def test_P11_saltar_ejercicio():
    u, at = estudiante_listo()
    hab = _usuario(u)['habilidad_inicial']
    boton(at, 'Saltar este ejercicio').click().run()
    its = _intentos(u)
    assert its[0]['resultado'] == 'omitido' and its[0]['estado_resultante'] is None
    assert its[0]['habilidad_despues'] == hab and len(its) == 2

# Cuentas
def test_P12_persistencia_entre_sesiones():
    u, at = estudiante_listo()
    registrar_resultado(at, True, 1)
    pendiente = _intentos(u)[-1]['id_problema']
    at2 = ingresar(u, 'clave1234')
    assert pendiente in textos(at2)
    assert len(_intentos(u)) == 2           # no se crea una recomendación nueva al volver

def test_P13_contrasena_incorrecta():
    u, _ = estudiante_listo()
    at = ingresar(u, 'incorrecta99')
    assert any('incorrectos' in e.value for e in at.error)
    assert 'uid' not in at.session_state

def test_P14_cambio_de_contrasena():
    u, at = estudiante_listo()
    ti = at.text_input
    ti[-3].input('clave1234'); ti[-2].input('nueva56789'); ti[-1].input('nueva56789')
    boton(at, 'Cambiar contraseña').click().run()
    assert any('actualizada' in s.value for s in at.success)
    assert any('incorrectos' in e.value for e in ingresar(u, 'clave1234').error)
    assert 'uid' in ingresar(u, 'nueva56789').session_state

# HU-05 / roles
def _docente():
    nombre = nuevo_usuario() + '_doc'
    db.crear_usuario(nombre, seguridad.hashear('docente12345'), 'Docente', rol='docente')
    return nombre

def test_P16_panel_docente_sin_metricas_de_modelos():
    estudiante_listo()
    at = ingresar(_docente(), 'docente12345')
    t = textos(at)
    assert 'Panel docente' in t and len(at.dataframe) >= 1
    for termino in ('AUC', 'F1', 'accuracy', 'Brier', 'log-loss'):
        assert termino not in t

def test_P17_restablecimiento_por_docente():
    u, _ = estudiante_listo()
    at = ingresar(_docente(), 'docente12345')
    at.selectbox[0].set_value(u).run()
    boton(at, 'Generar contraseña temporal').click().run()
    temporal = at.code[0].value
    assert len(temporal) == 10
    assert 'uid' in ingresar(u, temporal).session_state

def test_P18_separacion_de_vistas_por_rol():
    u, at = estudiante_listo()
    assert 'Panel docente' not in textos(at)
    assert [t.label for t in at.tabs][:3] == ['Practicar', 'Mi progreso', 'Mi cuenta']
    atd = ingresar(_docente(), 'docente12345')
    assert 'Practicar' not in [t.label for t in atd.tabs]
