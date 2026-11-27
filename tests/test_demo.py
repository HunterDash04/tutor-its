import importlib.util
import os

from its_web import db, servicio
from reglas_diagnostico import ESTADO_DOMINIO, ESTADO_NORMAL, ESTADO_RIESGO


def _cargar():
    ruta = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'demo', 'sembrar_demo.py')
    spec = importlib.util.spec_from_file_location('sembrar_demo', ruta)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def test_sembrar_y_borrar_datos_de_demostracion(bd_temporal):
    m = _cargar()
    m.sembrar(4, 6, 'ClaveDeDemo1', 7)
    est = db.listar_estudiantes()
    assert len(est) == 4 and all(u['usuario'].startswith('demo_') for u in est)
    intentos = db.todos_los_intentos()
    assert len(intentos) >= 12 and all(i['registrado_en'] for i in intentos)
    estados = {servicio.resumen(u)['estado_cognitivo'] for u in est}
    assert estados <= {ESTADO_RIESGO, ESTADO_NORMAL, ESTADO_DOMINIO}
    m.borrar()
    assert db.listar_estudiantes() == [] and db.todos_los_intentos() == []
