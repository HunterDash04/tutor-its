"""Pruebas de la interfaz con el marco de pruebas de Streamlit (AppTest) sobre una base temporal."""
import os

import pytest
from streamlit.testing.v1 import AppTest

from its_web import db, seguridad

TIEMPO = 90
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def nueva_app():
    at = AppTest.from_file(os.path.join(RAIZ, 'app.py'), default_timeout=TIEMPO)
    at.run()
    assert not at.exception
    return at


def _texto(at):
    return ' '.join([m.value for m in at.markdown] + [e.value for e in at.error] +
                    [i.value for i in at.info] + [s.value for s in at.success])


def _registrar(at, usuario, clave, clave2=None, acepta=True, nombre='Prueba'):
    at.text_input[2].set_value(usuario)          # pestaña "Crear cuenta": usuario, nombre, claves
    at.text_input[3].set_value(nombre)
    at.text_input[4].set_value(clave)
    at.text_input[5].set_value(clave if clave2 is None else clave2)
    at.checkbox[0].set_value(acepta)
    at.button[1].click().run()
    return at


def test_pantalla_de_acceso_muestra_inicio_de_sesion_y_registro():
    at = nueva_app()
    assert len(at.tabs) == 2 and at.tabs[0].label == 'Iniciar sesión'
    assert 'Tutor Inteligente de Programación' in _texto(at)


def test_registro_rechaza_clave_corta():
    at = _registrar(nueva_app(), 'nuevo', '1234')
    assert any('al menos 8' in e.value for e in at.error)
    assert db.buscar_usuario('nuevo') is None


def test_registro_rechaza_claves_distintas():
    at = _registrar(nueva_app(), 'nuevo', 'clave-segura-1', 'otra-clave-123')
    assert any('no coinciden' in e.value for e in at.error)


def test_registro_exige_aceptar_el_aviso_de_privacidad():
    at = _registrar(nueva_app(), 'nuevo', 'clave-segura-1', acepta=False)
    assert any('aviso de privacidad' in e.value for e in at.error)
    assert db.buscar_usuario('nuevo') is None


def test_registro_rechaza_usuario_invalido_y_repetido():
    at = _registrar(nueva_app(), 'a b', 'clave-segura-1')
    assert any('entre 3 y 30' in e.value for e in at.error)
    db.crear_usuario('existente', seguridad.hashear('clave-segura-1'))
    at = _registrar(nueva_app(), 'existente', 'clave-segura-1')
    assert any('ya existe' in e.value for e in at.error)


def test_registro_correcto_guarda_cuenta_y_consentimiento_y_pide_calibracion():
    at = _registrar(nueva_app(), 'nuevo', 'clave-segura-1')
    assert not at.exception
    u = db.buscar_usuario('nuevo')
    assert u and u['rol'] == 'estudiante' and u['hash'].startswith('pbkdf2_sha256$')
    assert 'clave-segura-1' not in u['hash']
    with db.motor_bd().connect() as c:
        assert c.execute(db.consentimientos.select()).mappings().first()['usuario_id'] == u['id']
    assert 'calibrar tu punto de partida' in _texto(at)


def test_calibracion_inicial_asigna_habilidad_segun_el_promedio():
    at = _registrar(nueva_app(), 'nuevo', 'clave-segura-1')
    at.number_input[0].set_value(18.0)
    at.button[0].click().run()
    assert not at.exception
    u = db.buscar_usuario('nuevo')
    assert u['gpa'] == 18.0 and u['habilidad_inicial'] == 1400.0
    assert len(at.tabs) >= 3     # Practicar, Mi progreso, Mi cuenta


def test_inicio_de_sesion_correcto_entra_a_la_aplicacion():
    uid = db.crear_usuario('ana', seguridad.hashear('clave-segura-1'), 'Ana')
    db.actualizar_usuario(uid, gpa=14.0, habilidad_inicial=1150.0)
    at = nueva_app()
    at.text_input[0].set_value('ana'); at.text_input[1].set_value('clave-segura-1')
    at.button[0].click().run()
    assert not at.exception and at.session_state['uid'] == uid
    assert 'Tu siguiente ejercicio' in _texto(at)
    assert len(db.intentos_de(uid)) == 1       # se generó la primera recomendación


def test_clave_incorrecta_informa_intentos_restantes():
    db.crear_usuario('ana', seguridad.hashear('clave-segura-1'))
    at = nueva_app()
    at.text_input[0].set_value('ana'); at.text_input[1].set_value('mala')
    at.button[0].click().run()
    assert any('Te quedan 4 intento' in e.value for e in at.error)
    assert 'uid' not in at.session_state


def test_cinco_fallos_bloquean_la_cuenta_incluso_con_la_clave_correcta():
    db.crear_usuario('ana', seguridad.hashear('clave-segura-1'))
    at = nueva_app()
    for _ in range(5):
        at.text_input[0].set_value('ana'); at.text_input[1].set_value('mala')
        at.button[0].click().run()
    assert any('bloqueada' in e.value for e in at.error)
    at.text_input[0].set_value('ana'); at.text_input[1].set_value('clave-segura-1')
    at.button[0].click().run()
    assert any('Demasiados intentos' in e.value for e in at.error)
    assert 'uid' not in at.session_state


def test_usuario_inexistente_recibe_el_mismo_mensaje_que_clave_incorrecta():
    at = nueva_app()
    at.text_input[0].set_value('nadie'); at.text_input[1].set_value('lo-que-sea-123')
    at.button[0].click().run()
    assert any('Usuario o contraseña incorrectos' in e.value for e in at.error)


def test_el_docente_ve_el_panel_y_el_estudiante_no():
    docente = db.crear_usuario('profe', seguridad.hashear('clave-docente-1'), 'Docente', rol='docente')
    est = db.crear_usuario('ana', seguridad.hashear('clave-segura-1'), 'Ana')
    db.actualizar_usuario(est, gpa=14.0, habilidad_inicial=1150.0)
    at = nueva_app()
    at.text_input[0].set_value('profe'); at.text_input[1].set_value('clave-docente-1')
    at.button[0].click().run()
    assert not at.exception and 'Panel docente' in ' '.join(t.value for t in at.title)
    assert any(m.label == 'Estudiantes' for m in at.metric)

    at2 = nueva_app()
    at2.text_input[0].set_value('ana'); at2.text_input[1].set_value('clave-segura-1')
    at2.button[0].click().run()
    assert 'Panel docente' not in ' '.join(t.value for t in at2.title)


def test_cerrar_sesion_vuelve_a_la_pantalla_de_acceso():
    uid = db.crear_usuario('ana', seguridad.hashear('clave-segura-1'), 'Ana')
    db.actualizar_usuario(uid, gpa=14.0, habilidad_inicial=1150.0)
    at = nueva_app()
    at.text_input[0].set_value('ana'); at.text_input[1].set_value('clave-segura-1')
    at.button[0].click().run()
    boton = next(b for b in at.sidebar.button if b.label == 'Cerrar sesión')
    boton.click().run()
    assert 'uid' not in at.session_state and len(at.tabs) == 2


def _entrar(usuario='ana', clave='clave-segura-1', gpa=14.0):
    uid = db.crear_usuario(usuario, seguridad.hashear(clave), 'Ana')
    db.actualizar_usuario(uid, gpa=gpa, habilidad_inicial=1150.0)
    at = nueva_app()
    at.text_input[0].set_value(usuario); at.text_input[1].set_value(clave)
    at.button[0].click().run()
    assert not at.exception
    return at, uid


def test_registrar_un_ejercicio_resuelto_actualiza_el_historial():
    at, uid = _entrar()
    at.radio(key='res_manual').set_value('Sí')
    at.number_input(key='envios_manual').set_value(2)
    next(b for b in at.button if b.label == 'Registrar').click().run()
    assert not at.exception
    hechos = [i for i in db.intentos_de(uid) if i['resultado']]
    assert len(hechos) == 1 and hechos[0]['resultado'] == 'resuelto' and hechos[0]['envios'] == 2
    assert len(db.intentos_de(uid)) == 2          # y ya hay un nuevo ejercicio pendiente
    assert any('Nuevo estado' in i.value for i in at.info)


def test_saltar_un_ejercicio_no_cuenta_como_practica():
    at, uid = _entrar()
    next(b for b in at.button if b.label == 'Saltar este ejercicio').click().run()
    assert not at.exception
    assert db.intentos_de(uid)[0]['resultado'] == 'omitido'
    assert any('No afecta' in i.value for i in at.info)


def test_cambio_de_contrasena_valida_la_actual_y_la_nueva():
    at, uid = _entrar()
    campos = {t.label: t for t in at.text_input}
    campos['Contraseña actual'].set_value('equivocada')
    campos['Nueva contraseña (mínimo 8 caracteres)'].set_value('nueva-clave-99')
    campos['Repite la nueva contraseña'].set_value('nueva-clave-99')
    next(b for b in at.button if b.label == 'Cambiar contraseña').click().run()
    assert any('actual no es correcta' in e.value for e in at.error)
    assert seguridad.verificar('clave-segura-1', db.usuario_por_id(uid)['hash'])

    campos = {t.label: t for t in at.text_input}
    campos['Contraseña actual'].set_value('clave-segura-1')
    campos['Nueva contraseña (mínimo 8 caracteres)'].set_value('corta')
    campos['Repite la nueva contraseña'].set_value('corta')
    next(b for b in at.button if b.label == 'Cambiar contraseña').click().run()
    assert any('al menos 8' in e.value for e in at.error)

    campos = {t.label: t for t in at.text_input}
    campos['Contraseña actual'].set_value('clave-segura-1')
    campos['Nueva contraseña (mínimo 8 caracteres)'].set_value('nueva-clave-99')
    campos['Repite la nueva contraseña'].set_value('nueva-clave-99')
    next(b for b in at.button if b.label == 'Cambiar contraseña').click().run()
    h = db.usuario_por_id(uid)['hash']
    assert seguridad.verificar('nueva-clave-99', h) and not seguridad.verificar('clave-segura-1', h)
