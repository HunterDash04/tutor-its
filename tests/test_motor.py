import math

import numpy as np
import pandas as pd
import pytest

from motor_recomendacion import (CATEGORIAS, ELO_INICIAL, FEATURES_RECOMENDADOR, META_POR_ESTADO,
                                 EstadoEstudiante, prob_elo)
from reglas_diagnostico import ESTADO_DOMINIO, ESTADO_NORMAL, ESTADO_RIESGO
from topicos_codeforces import categorias_de, url_problema


# Elo y estado del estudiante
def test_prob_elo_es_probabilidad_y_monotona():
    assert prob_elo(1000, 1000) == pytest.approx(0.5)
    assert prob_elo(1400, 1000) == pytest.approx(10 / 11, abs=1e-6)
    assert prob_elo(1000, 800) > prob_elo(1000, 1000) > prob_elo(1000, 1200)
    assert all(0 < prob_elo(h, r) < 1 for h in (500, 1500, 3000) for r in (800, 2000, 3500))


def test_exito_inesperado_sube_la_habilidad_y_el_fallo_la_baja():
    e = EstadoEstudiante(1000)
    e.actualizar(1400, ['Grafos'], True)
    assert e.habilidad > 1000
    f = EstadoEstudiante(1000)
    f.actualizar(800, ['Grafos'], False)
    assert f.habilidad < 1000


def test_actualizar_lleva_las_cuentas_por_categoria():
    e = EstadoEstudiante()
    e.actualizar(1000, ['Grafos', 'Árboles'], True, 'P1')
    e.actualizar(1000, ['Grafos'], False, 'P2')
    assert (e.exitos_cat['Grafos'], e.fallos_cat['Grafos']) == (1, 1)
    assert (e.exitos_cat['Árboles'], e.fallos_cat['Árboles']) == (1, 0)
    assert e.n == 2 and e.exitos == 1 and e.vistos == {'P1', 'P2'}


def test_problema_sin_rating_no_cambia_la_habilidad_pero_si_las_cuentas():
    e = EstadoEstudiante(1000)
    e.actualizar(float('nan'), ['Grafos'], True)
    assert e.habilidad == 1000 and e.exitos_cat['Grafos'] == 1


def test_dominio_por_categoria_esta_suavizado_en_0_1():
    e = EstadoEstudiante()
    d0 = e.dominio_por_categoria()
    assert set(d0) == set(CATEGORIAS) and all(v == pytest.approx(0.6) for v in d0.values())
    for _ in range(30):
        e.actualizar(1000, ['Grafos'], False)
    d = e.dominio_por_categoria()
    assert 0 < d['Grafos'] < 0.2 and d['Árboles'] == pytest.approx(0.6)


def test_el_paso_de_aprendizaje_disminuye_con_la_experiencia():
    nuevo, veterano = EstadoEstudiante(1000), EstadoEstudiante(1000)
    veterano.n = 500
    nuevo.actualizar(1200, ['Grafos'], True)
    veterano.actualizar(1200, ['Grafos'], True)
    assert (nuevo.habilidad - 1000) > (veterano.habilidad - 1000)


# Tópicos
def test_categorias_de_etiquetas_de_codeforces():
    assert categorias_de('dp;greedy;math') == ['Programación Dinámica', 'Algoritmos Voraces',
                                                'Matemáticas y Teoría de Números']
    assert categorias_de('math;number theory') == ['Matemáticas y Teoría de Números']  # sin repetir
    assert categorias_de('') == [] and categorias_de(None) == [] and categorias_de('etiqueta rara') == []


def test_todas_las_categorias_mapeadas_existen():
    from topicos_codeforces import ETIQUETA_A_CATEGORIA
    assert set(ETIQUETA_A_CATEGORIA.values()) <= set(CATEGORIAS)


def test_url_problema_apunta_al_enunciado_oficial():
    assert url_problema('2267D').startswith('https://codeforces.com/')
    assert '2267' in url_problema('2267D') and url_problema('2267D').endswith('D')


# Modelo entrenado
def test_catalogo_cargado_y_con_categorias(motor):
    c = motor.catalogo
    assert len(c) > 5000
    assert (c['categorias'].str.len() > 0).all()
    assert {'id_problema', 'nombre', 'rating', 'etiquetas'} <= set(c.columns)


def test_probabilidades_son_validas(motor):
    est = EstadoEstudiante(1150)
    cand = motor.catalogo.sample(200, random_state=0)
    p = motor.probabilidades(est, cand)
    assert len(p) == 200 and np.all((p >= 0) & (p <= 1)) and not np.isnan(p).any()


def test_problemas_mas_dificiles_tienen_menor_probabilidad(motor):
    est = EstadoEstudiante(1150)
    cat = motor.catalogo[motor.catalogo['rating'].notna()]
    facil = cat[cat['rating'] <= 900].sample(150, random_state=1)
    dificil = cat[cat['rating'] >= 1800].sample(150, random_state=1)
    assert motor.probabilidades(est, facil).mean() > motor.probabilidades(est, dificil).mean() + 0.2


def test_estudiante_habil_tiene_mayor_probabilidad_que_uno_novato(motor):
    cat = motor.catalogo[motor.catalogo['rating'].between(1100, 1400)].sample(150, random_state=2)
    assert motor.probabilidades(EstadoEstudiante(1700), cat).mean() > \
           motor.probabilidades(EstadoEstudiante(800), cat).mean()


def test_las_variables_coinciden_con_las_del_entrenamiento(motor):
    est = EstadoEstudiante(1150)
    f = est.variables(1200.0, ['Grafos'], motor._stats('1A'), motor.colab)
    assert list(pd.DataFrame([f])[FEATURES_RECOMENDADOR].columns) == FEATURES_RECOMENDADOR
    assert len(FEATURES_RECOMENDADOR) == 17


def test_svd_proyecta_en_cuatro_factores(motor):
    assert motor.colab.Vt.shape == (4, len(CATEGORIAS))


# Política ZDP
def test_metas_por_estado_son_75_60_45():
    assert META_POR_ESTADO == {'Riesgo': 0.75, 'Aprendizaje Normal': 0.60, 'Dominio Alto': 0.45}


@pytest.mark.parametrize('estado,clave', [(ESTADO_RIESGO, 'Riesgo'), (ESTADO_NORMAL, 'Aprendizaje Normal'),
                                          (ESTADO_DOMINIO, 'Dominio Alto')])
def test_recomendacion_cerca_de_la_meta_del_estado(motor, estado, clave):
    est = EstadoEstudiante(1150)
    for i, cat in enumerate(['Grafos', 'Árboles', 'Cadenas de Texto']):
        est.actualizar(1100, [cat], i % 2 == 0)
    meta_esperada = META_POR_ESTADO[clave]
    desv = []
    for s in range(20):
        prob, cat, meta = motor.recomendar(est, estado, rng=np.random.default_rng(s))
        assert meta == meta_esperada
        desv.append(abs(prob['p_exito'] - meta))
    assert np.mean(desv) < 0.08       # el problema elegido queda cerca de la probabilidad objetivo


def test_riesgo_y_normal_eligen_la_categoria_mas_debil_y_dominio_una_poco_practicada(motor):
    est = EstadoEstudiante(1150)
    for _ in range(6):
        est.actualizar(1100, ['Grafos'], False)
    for _ in range(6):
        est.actualizar(1100, ['Árboles'], True)
    assert motor.categoria_objetivo(est, ESTADO_RIESGO) == 'Grafos'
    assert motor.categoria_objetivo(est, ESTADO_NORMAL) == 'Grafos'
    assert motor.categoria_objetivo(est, ESTADO_DOMINIO) not in ('Grafos', 'Árboles')


def test_sin_historial_se_empieza_por_implementacion(motor):
    assert motor.categoria_objetivo(EstadoEstudiante(1000), ESTADO_NORMAL) == 'Implementación y Simulación'


def test_nunca_recomienda_un_problema_ya_visto(motor):
    est = EstadoEstudiante(1150)
    vistos = []
    for s in range(40):
        prob, cat, _ = motor.recomendar(est, ESTADO_NORMAL, rng=np.random.default_rng(s))
        assert prob['id_problema'] not in est.vistos
        vistos.append(prob['id_problema'])
        est.actualizar(prob['rating'], categorias_de(prob['etiquetas']), s % 2 == 0, prob['id_problema'])
    assert len(set(vistos)) == 40


def test_el_problema_recomendado_pertenece_a_la_categoria_objetivo(motor):
    est = EstadoEstudiante(1150)
    prob, cat, _ = motor.recomendar(est, ESTADO_NORMAL, rng=np.random.default_rng(0))
    assert cat in categorias_de(prob['etiquetas']) and not math.isnan(prob['rating'])
