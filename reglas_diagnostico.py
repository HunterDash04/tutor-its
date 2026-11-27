"""
Definición de los estados cognitivos del ITS, compartida por la app, el simulador y el pipeline.

Estados (3), definidos a partir de final_result de OULAD:
  - Riesgo - Reforzar Fundamentos      (Fail + Withdrawn)
  - Aprendizaje Normal - Mantener Ruta (Pass)
  - Dominio Alto - Ruta Avanzada       (Distinction)

Fail y Withdrawn se agrupan porque los dos requieren remediación y, a mitad de curso, el
comportamiento observable no permite distinguirlos bien (en el experimento con 4 clases, el
F1 de Withdrawn fue 0.10).
"""
import numpy as np

ESTADO_RIESGO = 'Riesgo - Reforzar Fundamentos'
ESTADO_NORMAL = 'Aprendizaje Normal - Mantener Ruta'
ESTADO_DOMINIO = 'Dominio Alto - Ruta Avanzada'

MAPEO_ESTADO_COGNITIVO = {
    'Withdrawn': ESTADO_RIESGO,
    'Fail': ESTADO_RIESGO,
    'Pass': ESTADO_NORMAL,
    'Distinction': ESTADO_DOMINIO,
}


def etiquetar_estado_cognitivo(final_result):
    return MAPEO_ESTADO_COGNITIVO.get(final_result, ESTADO_NORMAL)


# GPA de referencia solo para poblar la base del simulador (calibra la dificultad inicial).
# No es variable del modelo predictivo: tiene un componente aleatorio y por eso se retiró
# del Modelo A.
EDUC_SCORE = {
    'No Formal quals': 0,
    'Lower Than A Level': 1,
    'A Level or Equivalent': 2,
    'HE Qualification': 3,
    'Post Graduate Qualification': 4,
}


def calcular_gpa_historico(highest_education, num_of_prev_attempts, id_student):
    base = 10 + EDUC_SCORE.get(highest_education, 1) * 2.0
    penalizacion = num_of_prev_attempts * 0.8
    rng = np.random.RandomState(int(id_student) % (2**31))
    ruido = rng.uniform(-1.0, 1.0)
    gpa = base - penalizacion + ruido
    return round(min(max(gpa, 8.0), 20.0), 1)


# Diagnóstico para las sesiones del simulador de consola. Son reglas explícitas, separadas
# del Modelo A, porque el simulador no tiene el historial de clics y notas de medio curso
# que usa ese modelo. Produce los mismos 3 estados.
UMBRAL_RIESGO_INTENTOS = 5
UMBRAL_RIESGO_ATRASO = 0
UMBRAL_RIESGO_TIEMPO = 450
UMBRAL_DOMINIO_TIEMPO = 150
UMBRAL_DOMINIO_INTENTOS = 2


def diagnosticar_estado_vivo(tiempo_segundos, n_intentos, exito_fallo, dias_atraso, porcentaje_progreso=None):
    if (exito_fallo == 0
            or n_intentos >= UMBRAL_RIESGO_INTENTOS
            or dias_atraso > UMBRAL_RIESGO_ATRASO
            or tiempo_segundos >= UMBRAL_RIESGO_TIEMPO):
        return ESTADO_RIESGO
    if (exito_fallo == 1
            and tiempo_segundos <= UMBRAL_DOMINIO_TIEMPO
            and n_intentos <= UMBRAL_DOMINIO_INTENTOS):
        return ESTADO_DOMINIO
    return ESTADO_NORMAL


# Diagnóstico en vivo calibrado con datos; es el que usa la app en lugar de
# diagnosticar_estado_vivo.
#
# Índice de rendimiento: media móvil exponencial de (éxito al primer envío - P(éxito) predicha
# por el recomendador). Indica si el estudiante rinde por encima o por debajo de lo esperado
# para la dificultad de los problemas que intentó. Los umbrales se calcularon con usuarios de
# Codeforces que no se usaron en el entrenamiento, para que la proporción de estados sea la de
# OULAD (los genera entrenar_recomendador.py en calibracion_diagnostico.json).
import json
import os

_CALIBRACION = None


def calibracion(ruta='calibracion_diagnostico.json'):
    global _CALIBRACION
    if _CALIBRACION is None:
        if not os.path.exists(ruta):
            raise FileNotFoundError(f'No se encontró {ruta}. Ejecuta entrenar_recomendador.py.')
        with open(ruta, encoding='utf-8') as f:
            _CALIBRACION = json.load(f)
    return _CALIBRACION


def actualizar_indice(indice, exito_primer_envio, p_exito):
    alfa = calibracion()['alfa']
    return alfa * ((1.0 if exito_primer_envio else 0.0) - p_exito) + (1 - alfa) * indice


def estado_por_indice(indice):
    c = calibracion()
    if indice < c['umbral_riesgo']:
        return ESTADO_RIESGO
    if indice > c['umbral_dominio']:
        return ESTADO_DOMINIO
    return ESTADO_NORMAL
