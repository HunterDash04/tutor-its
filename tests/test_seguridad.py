import re

from its_web import seguridad


def test_hash_tiene_formato_y_iteraciones_vigentes():
    h = seguridad.hashear('una-clave-larga')
    esquema, it, sal, dig = h.split('$')
    assert esquema == 'pbkdf2_sha256'
    assert int(it) == seguridad.ITERACIONES == 600_000
    assert len(bytes.fromhex(sal)) == 16 and len(bytes.fromhex(dig)) == 32


def test_misma_clave_produce_hashes_distintos_por_la_sal():
    assert seguridad.hashear('repetida-123') != seguridad.hashear('repetida-123')


def test_verificar_acepta_la_clave_correcta_y_rechaza_otras():
    h = seguridad.hashear('correcta-123')
    assert seguridad.verificar('correcta-123', h)
    assert not seguridad.verificar('Correcta-123', h)
    assert not seguridad.verificar('', h)


def test_verificar_no_falla_con_hashes_corruptos():
    for malo in ['', 'texto', 'a$b$c', 'pbkdf2_sha256$x$zz$yy', None]:
        assert seguridad.verificar('cualquiera', malo) is False


def test_hash_alterado_no_verifica():
    h = seguridad.hashear('correcta-123')
    esquema, it, sal, dig = h.split('$')
    alterado = '$'.join([esquema, it, sal, ('0' if dig[0] != '0' else '1') + dig[1:]])
    assert not seguridad.verificar('correcta-123', alterado)


def test_actualizacion_de_cifrado_antiguo():
    assert seguridad.necesita_actualizar('pbkdf2_sha256$100000$aa$bb')
    assert not seguridad.necesita_actualizar(seguridad.hashear('x' * 8))
    assert seguridad.necesita_actualizar('basura') is False


def test_hash_antiguo_sigue_verificando_hasta_actualizarse():
    import hashlib, os
    sal = os.urandom(16)
    viejo = f"pbkdf2_sha256$100000${sal.hex()}${hashlib.pbkdf2_hmac('sha256', b'vieja-clave', sal, 100000).hex()}"
    assert seguridad.verificar('vieja-clave', viejo)
    assert seguridad.necesita_actualizar(viejo)


def test_validar_usuario():
    assert seguridad.validar_usuario('joar_01') is None
    assert seguridad.validar_usuario('a.b') is None
    for malo in ['ab', 'x' * 31, 'con espacio', 'ñandú', 'a;b', "o'brien", '', None]:
        assert seguridad.validar_usuario(malo) is not None


def test_validar_clave_minimo_8():
    assert seguridad.validar_clave('1234567') is not None
    assert seguridad.validar_clave('12345678') is None
    assert seguridad.validar_clave(None) is not None


def test_clave_temporal_es_aleatoria_y_alfanumerica():
    claves = {seguridad.clave_temporal() for _ in range(50)}
    assert len(claves) == 50
    assert all(re.fullmatch(r'[A-Za-z0-9]{10}', c) for c in claves)
    assert seguridad.validar_clave(next(iter(claves))) is None
