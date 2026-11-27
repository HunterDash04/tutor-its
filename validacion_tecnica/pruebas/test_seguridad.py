"""Seguridad (ISO/IEC 25010) contrastada con OWASP Top 10:2025."""
import hashlib, os, re, subprocess
from sqlalchemy import select
from utilidades import *
from its_web import db, seguridad

REPO = os.environ.get('ITS_REPO', os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')))

def test_S01_contrasenas_cifradas_sin_texto_plano():           # A04 Cryptographic Failures
    u, _ = estudiante_listo()
    h = db.buscar_usuario(u)['hash']
    alg, it, sal, dig = h.split('$')
    assert alg == 'pbkdf2_sha256' and int(it) == seguridad.ITERACIONES >= 600_000 and len(bytes.fromhex(sal)) == 16 and len(dig) == 64
    with db.motor_bd().connect() as c:
        todo = ' '.join(str(v) for t in (db.usuarios, db.intentos, db.consentimientos)
                        for fila in c.execute(select(t)).fetchall() for v in fila)
    assert 'clave1234' not in todo

def test_S02_sal_aleatoria_por_usuario():
    hs = {seguridad.hashear('misma_clave') for _ in range(20)}
    assert len(hs) == 20 and all(seguridad.verificar('misma_clave', h) for h in hs)

def test_S03_inyeccion_sql_en_inicio_de_sesion():               # A05 Injection
    estudiante_listo()
    with db.motor_bd().connect() as c:
        antes = len(c.execute(select(db.usuarios)).fetchall())
    for carga in ["' OR '1'='1", "admin'--", "x'; DROP TABLE usuarios;--", '" OR ""="']:
        at = ingresar(carga, carga)
        assert 'uid' not in at.session_state
    with db.motor_bd().connect() as c:
        assert len(c.execute(select(db.usuarios)).fetchall()) == antes

def test_S04_validacion_de_entradas_en_registro():               # A07 Authentication Failures
    for usuario in ["a'; --", '<script>', 'ab', 'x' * 31, 'nombre con espacio']:
        assert seguridad.validar_usuario(usuario)
    assert seguridad.validar_clave('corta1')
    at = registrar(nuevo_usuario(), clave='corta1')
    assert any('8 caracteres' in e.value for e in at.error)

def test_S05_sin_sesion_no_se_expone_informacion():               # A01 Broken Access Control
    estudiante_listo()
    at = sesion()
    t = textos(at)
    assert not at.dataframe and 'Panel docente' not in t and 'Practicar' not in [x.label for x in at.tabs]

def test_S06_el_estudiante_no_accede_a_datos_de_otros():         # A01
    u1, _ = estudiante_listo(); u2, at2 = estudiante_listo()
    assert u1 not in textos(at2) and all(u1 not in str(d.value) for d in at2.dataframe)

def _blobs_historial():
    revs = subprocess.run(['git', '-C', REPO, 'rev-list', '--all', '--objects'], capture_output=True, text=True).stdout.split('\n')
    for linea in revs:
        partes = linea.split(' ', 1)
        if len(partes) == 2:
            tipo = subprocess.run(['git', '-C', REPO, 'cat-file', '-t', partes[0]], capture_output=True, text=True).stdout.strip()
            if tipo == 'blob':
                yield partes[1], subprocess.run(['git', '-C', REPO, 'cat-file', '-p', partes[0]], capture_output=True).stdout

def test_S07_sin_secretos_en_el_repositorio():                   # A02 Security Misconfiguration
    # credenciales reales: usuario:clave@host, tokens de Neon (npg_...) o claves asignadas en texto
    patron = re.compile(rb'(postgres(ql)?://[^\s\'"./]+:[^\s\'"@.]{6,}@[\w.-]+|npg_[A-Za-z0-9]{8,}|(clave|password|passwd)\s*=\s*["\'][^"\'.]{6,}["\'])', re.I)
    hallazgos, rutas = [], set()
    for ruta, contenido in _blobs_historial():
        rutas.add(ruta)
        # las baterías de pruebas usan contraseñas de prueba a propósito (no son credenciales)
        if ruta.startswith(('tests/', 'validacion_tecnica/')):
            continue
        # se descartan los valores de ejemplo de la guía de despliegue (no son credenciales)
        reales = [m.group(0) for m in patron.finditer(contenido) if 'una-contrase'.encode() not in m.group(0)]
        if reales:
            hallazgos.append((ruta, reales))
    assert not hallazgos, hallazgos
    assert not any(r.endswith('secrets.toml') or r.endswith('.env') for r in rutas)

def test_S08_comparacion_de_hash_en_tiempo_constante():
    src = open('its_web/seguridad.py', encoding='utf-8').read()
    assert 'hmac.compare_digest' in src and 'secrets.choice' in src

def test_S09_registro_del_consentimiento_ley_29733():
    u, _ = estudiante_listo()
    from its_web.privacidad import VERSION_AVISO, TEXTO_AVISO
    with db.motor_bd().connect() as c:
        f = c.execute(select(db.consentimientos).where(db.consentimientos.c.usuario_id == db.buscar_usuario(u)['id'])).first()
    assert f.version_aviso == VERSION_AVISO and f.aceptado_en > 0 and '29733' in TEXTO_AVISO


def _intentar(u, clave):
    at = ingresar(u, clave)
    return at, ' '.join(e.value for e in at.error)

def test_S10_bloqueo_tras_cinco_intentos_fallidos():               # A07 Authentication Failures
    u, _ = estudiante_listo()
    for k in range(1, 5):
        _, msg = _intentar(u, f'mala{k}xxxx')
        assert f'Te quedan {5 - k} intento' in msg
    _, msg = _intentar(u, 'mala5xxxx')
    assert 'bloqueada por 15 min' in msg
    at, msg = _intentar(u, 'clave1234')                      # ni con la contraseña correcta
    assert 'bloqueada' in msg and 'uid' not in at.session_state
    # al vencer el bloqueo se puede ingresar y el contador vuelve a cero
    with db.motor_bd().begin() as c:
        c.execute(db.bloqueos.update().where(db.bloqueos.c.usuario == u).values(bloqueado_hasta=db.ahora() - 1))
    at, _ = _intentar(u, 'clave1234')
    assert 'uid' in at.session_state and db.segundos_bloqueo(u) == 0
    _, msg = _intentar(u, 'otra_mala1')
    assert 'Te quedan 4 intento' in msg

def test_S11_usuario_inexistente_recibe_el_mismo_trato():         # evita revelar qué cuentas existen
    fantasma = nuevo_usuario() + '_x'
    for _ in range(5):
        _, msg = _intentar(fantasma, 'cualquiera1')
    assert 'bloqueada' in msg and db.buscar_usuario(fantasma) is None

def test_S12_el_docente_desbloquea_al_restablecer():
    u, _ = estudiante_listo()
    for _ in range(5):
        _intentar(u, 'malamala1')
    assert db.segundos_bloqueo(u) > 0
    doc = nuevo_usuario() + '_doc'
    db.crear_usuario(doc, seguridad.hashear('docente12345'), 'Docente', rol='docente')
    at = ingresar(doc, 'docente12345')
    at.selectbox[0].set_value(u).run()
    boton(at, 'Generar contraseña temporal').click().run()
    temporal = at.code[0].value
    assert db.segundos_bloqueo(u) == 0 and 'uid' in ingresar(u, temporal).session_state

def test_S13_contrasenas_antiguas_se_actualizan_al_ingresar():    # migración de 200 000 a 600 000 iteraciones
    import hashlib, os as _os
    sal = _os.urandom(16)
    antiguo = f"pbkdf2_sha256$200000${sal.hex()}${hashlib.pbkdf2_hmac('sha256', b'clave_vieja1', sal, 200_000).hex()}"
    u = nuevo_usuario()
    db.crear_usuario(u, antiguo, 'Cuenta antigua')
    assert seguridad.necesita_actualizar(antiguo)
    at = ingresar(u, 'clave_vieja1')
    nuevo = db.buscar_usuario(u)['hash']
    assert 'uid' in at.session_state and nuevo.split('$')[1] == str(seguridad.ITERACIONES)
    assert 'uid' in ingresar(u, 'clave_vieja1').session_state
