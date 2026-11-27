"""Configuración común de las pruebas.

Cada prueba usa una base SQLite temporal y vacía: nunca se toca la base publicada.
Ejecutar desde la raíz del repositorio:  python -m pytest tests -v
"""
import os
import sys

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)   # el motor y la calibración se cargan con rutas relativas


@pytest.fixture(autouse=True)
def bd_temporal(tmp_path, monkeypatch):
    from its_web import db
    monkeypatch.setenv('DATABASE_URL', f'sqlite:///{tmp_path / "prueba.db"}')
    db._engine = None
    yield db
    if db._engine is not None:
        db._engine.dispose()
    db._engine = None


@pytest.fixture(scope='session')
def motor():
    from its_web import servicio
    return servicio.cargar_motor('motor_recomendacion.pkl')


@pytest.fixture
def estudiante(bd_temporal):
    """Estudiante calibrado (habilidad inicial 1150) listo para usarse."""
    from its_web import seguridad
    uid = bd_temporal.crear_usuario('ana', seguridad.hashear('clave-segura-1'), 'Ana')
    bd_temporal.actualizar_usuario(uid, gpa=14.0, habilidad_inicial=1150.0)
    return bd_temporal.usuario_por_id(uid)
