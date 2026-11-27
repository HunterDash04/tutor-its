import itertools, os
from streamlit.testing.v1 import AppTest

_c = itertools.count(1)

def nuevo_usuario():
    return f'est{os.getpid()}_{next(_c)}'

def sesion():
    at = AppTest.from_file(os.path.join(os.getcwd(), 'app.py'), default_timeout=180)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at

def registrar(usuario, clave='clave1234', acepta=True, nombre='Estudiante Prueba'):
    at = sesion()
    f = at.tabs[1]
    f.text_input[0].input(usuario); f.text_input[1].input(nombre)
    f.text_input[2].input(clave); f.text_input[3].input(clave)
    if acepta:
        f.checkbox[0].check()
    f.button[0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    return at

def ingresar(usuario, clave):
    at = sesion()
    f = at.tabs[0]
    f.text_input[0].input(usuario); f.text_input[1].input(clave)
    f.button[0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    return at

def calibrar(at, gpa=15.0, handle=''):
    at.number_input[0].set_value(gpa)
    if handle:
        at.text_input[1].input(handle)
    at.button[0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    return at

def boton(at, etiqueta):
    return next(b for b in at.button if b.label.startswith(etiqueta))

def registrar_resultado(at, resuelto, envios=1):
    at.radio(key='res_manual').set_value('Sí' if resuelto else 'No')
    at.number_input(key='envios_manual').set_value(envios)
    boton(at, 'Registrar').click().run()
    assert not at.exception, [e.value for e in at.exception]
    return at

def estudiante_listo(gpa=15.0, handle=''):
    u = nuevo_usuario()
    at = registrar(u)
    calibrar(at, gpa, handle)
    return u, at

def textos(at):
    out = []
    for coll in (at.markdown, at.info, at.success, at.warning, at.error, at.caption, at.subheader, at.title):
        out += [x.value for x in coll]
    return '\n'.join(map(str, out))
