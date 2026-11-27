import pytest

from its_web import codeforces as cf


def envio(pid, veredicto, t):
    return {'problem': {'contestId': int(pid[:-1]), 'index': pid[-1]}, 'verdict': veredicto, 'creationTimeSeconds': t}


@pytest.fixture
def api(monkeypatch):
    def usar(respuesta):
        monkeypatch.setattr(cf, '_llamar', lambda metodo, **p: respuesta)
    return usar


def test_resuelto_al_segundo_envio(api):
    api([envio('1A', 'OK', 1300), envio('1A', 'WRONG_ANSWER', 1100), envio('2B', 'OK', 1200)])
    r = cf.verificar_envios('x', '1A', 1000)
    assert r == {'encontrado': True, 'resuelto': True, 'envios': 2, 'tiempo_s': 300, 'ultimo_veredicto': 'Aceptado'}


def test_sin_envios_posteriores_a_la_recomendacion(api):
    api([envio('1A', 'OK', 500)])        # anterior a que se recomendara
    assert cf.verificar_envios('x', '1A', 1000) == {'encontrado': False}


def test_se_toleran_60_segundos_de_desfase(api):
    api([envio('1A', 'OK', 950)])
    assert cf.verificar_envios('x', '1A', 1000)['resuelto'] is True


def test_no_resuelto_informa_ultimo_veredicto_en_espanol(api):
    api([envio('1A', 'WRONG_ANSWER', 1100), envio('1A', 'TIME_LIMIT_EXCEEDED', 1200)])
    r = cf.verificar_envios('x', '1A', 1000)
    assert r['resuelto'] is False and r['envios'] == 2 and r['ultimo_veredicto'] == 'Tiempo límite excedido'


def test_errores_de_compilacion_y_envios_ignorados_no_cuentan(api):
    api([envio('1A', 'COMPILATION_ERROR', 1050), envio('1A', 'TESTING', 1060), envio('1A', 'OK', 1100)])
    assert cf.verificar_envios('x', '1A', 1000)['envios'] == 1


def test_otro_problema_no_se_confunde(api):
    api([envio('10A', 'OK', 1100)])
    assert cf.verificar_envios('x', '1A', 1000) == {'encontrado': False}


def test_validar_handle_devuelve_mayusculas_correctas(api):
    api([{'handle': 'Tourist'}])
    assert cf.validar_handle('  tourist ') == 'Tourist'


def test_traduccion_de_errores():
    assert 'no existe' in cf._traducir_error('handles: User with handle x not found')
    assert 'demasiadas consultas' in cf._traducir_error('Call limit exceeded')
    assert 'no pudo procesar' in cf._traducir_error('otra cosa')


def test_respuesta_con_error_lanza_excepcion_en_espanol(monkeypatch):
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'{"status":"FAILED","comment":"handles: User with handle zz not found"}'
    monkeypatch.setattr(cf.urllib.request, 'urlopen', lambda *a, **k: R())
    with pytest.raises(cf.ErrorCodeforces, match='no existe'):
        cf.validar_handle('zz')


def test_sin_conexion_se_informa_sin_filtrar_detalles(monkeypatch):
    def caida(*a, **k):
        raise OSError('Name or service not known')
    monkeypatch.setattr(cf.urllib.request, 'urlopen', caida)
    with pytest.raises(cf.ErrorCodeforces, match='No se pudo conectar'):
        cf.validar_handle('x')
