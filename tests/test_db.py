import pytest
from sqlalchemy.exc import IntegrityError

from its_web import db


def test_crear_y_buscar_usuario_sin_distinguir_mayusculas(bd_temporal):
    uid = db.crear_usuario('  Maria.Lopez ', 'hash', 'María')
    u = db.buscar_usuario('MARIA.LOPEZ')
    assert u['id'] == uid and u['usuario'] == 'maria.lopez' and u['rol'] == 'estudiante'
    assert db.buscar_usuario('inexistente') is None


def test_usuario_unico(bd_temporal):
    db.crear_usuario('ana', 'h')
    with pytest.raises(IntegrityError):
        db.crear_usuario('ANA', 'h2')


def test_actualizar_usuario_y_listar_solo_estudiantes(bd_temporal):
    a = db.crear_usuario('ana', 'h')
    db.crear_usuario('docente1', 'h', rol='docente')
    db.actualizar_usuario(a, gpa=15.0, habilidad_inicial=1150.0)
    lista = db.listar_estudiantes()
    assert [u['usuario'] for u in lista] == ['ana'] and lista[0]['gpa'] == 15.0


def test_intentos_se_devuelven_en_orden_cronologico(bd_temporal):
    uid = db.crear_usuario('ana', 'h')
    for i, t in enumerate([300, 100, 200]):
        db.crear_intento(usuario_id=uid, id_problema=f'P{i}', mostrado_en=t)
    assert [i['id_problema'] for i in db.intentos_de(uid)] == ['P1', 'P2', 'P0']


def test_los_intentos_de_un_usuario_no_se_mezclan_con_otro(bd_temporal):
    a, b = db.crear_usuario('ana', 'h'), db.crear_usuario('beto', 'h')
    db.crear_intento(usuario_id=a, id_problema='A1', mostrado_en=1)
    db.crear_intento(usuario_id=b, id_problema='B1', mostrado_en=1)
    assert [i['id_problema'] for i in db.intentos_de(a)] == ['A1']
    assert len(db.todos_los_intentos()) == 2


def test_actualizar_intento(bd_temporal):
    uid = db.crear_usuario('ana', 'h')
    iid = db.crear_intento(usuario_id=uid, id_problema='P1', mostrado_en=1)
    db.actualizar_intento(iid, resultado='resuelto', envios=2, registrado_en=50)
    i = db.intentos_de(uid)[0]
    assert (i['resultado'], i['envios'], i['registrado_en']) == ('resuelto', 2, 50)


def test_intento_requiere_usuario_y_momento(bd_temporal):
    with pytest.raises(IntegrityError):
        db.crear_intento(id_problema='P1', mostrado_en=1)


def test_consentimiento_queda_registrado(bd_temporal):
    uid = db.crear_usuario('ana', 'h')
    db.registrar_consentimiento(uid, '2026-10')
    with db.motor_bd().connect() as c:
        filas = c.execute(db.consentimientos.select()).mappings().all()
    assert len(filas) == 1 and filas[0]['version_aviso'] == '2026-10' and filas[0]['usuario_id'] == uid


# Bloqueo por intentos fallidos
def test_bloqueo_tras_cinco_fallos(bd_temporal):
    assert db.segundos_bloqueo('ana') == 0
    for restantes in (4, 3, 2, 1):
        assert db.registrar_fallo('ana', 5, 15) == restantes
        assert db.segundos_bloqueo('ana') == 0
    assert db.registrar_fallo('ana', 5, 15) == 0
    assert 14 * 60 < db.segundos_bloqueo('ana') <= 15 * 60


def test_el_bloqueo_se_levanta_con_limpiar_fallos(bd_temporal):
    for _ in range(5):
        db.registrar_fallo('ana', 5, 15)
    db.limpiar_fallos('ana')
    assert db.segundos_bloqueo('ana') == 0
    assert db.registrar_fallo('ana', 5, 15) == 4      # el conteo empieza de nuevo


def test_el_bloqueo_expira_con_el_tiempo(bd_temporal, monkeypatch):
    for _ in range(5):
        db.registrar_fallo('ana', 5, 15)
    ahora = db.ahora()
    monkeypatch.setattr(db, 'ahora', lambda: ahora + 15 * 60 + 1)
    assert db.segundos_bloqueo('ana') == 0


def test_bloqueo_tambien_para_usuarios_inexistentes_y_sin_distinguir_mayusculas(bd_temporal):
    for _ in range(5):
        db.registrar_fallo('Fantasma', 5, 15)
    assert db.segundos_bloqueo('fantasma') > 0     # no revela qué cuentas existen
    assert db.segundos_bloqueo('otro') == 0


def test_los_bloqueos_son_independientes_por_usuario(bd_temporal):
    for _ in range(5):
        db.registrar_fallo('ana', 5, 15)
    assert db.segundos_bloqueo('beto') == 0 and db.registrar_fallo('beto', 5, 15) == 4


def test_url_postgres_antigua_se_normaliza(monkeypatch, tmp_path):
    seleccionada = {}

    def falso(url, **kw):
        seleccionada['url'] = url
        raise RuntimeError('detener')
    monkeypatch.setenv('DATABASE_URL', 'postgres://u:p@host/db')
    monkeypatch.setattr(db, 'create_engine', falso)
    db._engine = None
    with pytest.raises(RuntimeError):
        db.motor_bd()
    assert seleccionada['url'].startswith('postgresql://')
    db._engine = None
