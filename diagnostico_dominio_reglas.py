"""
Diagnóstico del dominio por tema con reglas explícitas.

Sustituye al antiguo Modelo B (un RandomForestClassifier), que predecía 'dominio_tema' con
las mismas variables usadas para construir esa etiqueta (tasa_exito, atraso_prom_dias e
intentos_prom_tema). Eso era fuga de información y explicaba su accuracy cercana al 100 %.

Aquí la misma lógica se aplica como un conjunto de reglas deterministas: no hay entrenamiento
ni archivo .pkl, y cada diagnóstico se puede rastrear hasta los valores que lo produjeron.
Los umbrales siguen los criterios de rendimiento con que OULAD define final_result
(aprobación con 40 % o más, penalización por reintentos y demoras).
"""

UMBRAL_MIN_INTERACCIONES = 2

UMBRAL_DEBILIDAD_TASA_EXITO = 0.40
UMBRAL_DEBILIDAD_ATRASO_DIAS = 2
UMBRAL_DEBILIDAD_INTENTOS = 5

UMBRAL_FORTALEZA_TASA_EXITO = 0.75
UMBRAL_FORTALEZA_ATRASO_DIAS = 0
UMBRAL_FORTALEZA_INTENTOS = 2


def diagnosticar_dominio_tema(tasa_exito, atraso_prom_dias, intentos_prom_tema, n_interacciones):
    """
    Determina el nivel de dominio del estudiante en un tema específico
    a partir de sus métricas de comportamiento agregadas en dicho tema.

    Parámetros
    ----------
    tasa_exito : float          Proporción de ejercicios resueltos con éxito en el tema (0-1).
    atraso_prom_dias : float    Promedio de días de atraso en las entregas del tema.
    intentos_prom_tema : float  Promedio de intentos por ejercicio en el tema.
    n_interacciones : int       Número de interacciones registradas en el tema.

    Retorna
    -------
    str : etiqueta de diagnóstico ('Fortaleza', 'Debilidad', 'Neutro',
          o 'Neutro - Datos Insuficientes')
    """
    if n_interacciones < UMBRAL_MIN_INTERACCIONES:
        return "Neutro - Datos Insuficientes"

    if (tasa_exito <= UMBRAL_DEBILIDAD_TASA_EXITO
            or atraso_prom_dias > UMBRAL_DEBILIDAD_ATRASO_DIAS
            or intentos_prom_tema >= UMBRAL_DEBILIDAD_INTENTOS):
        return "Debilidad"

    if (tasa_exito >= UMBRAL_FORTALEZA_TASA_EXITO
            and atraso_prom_dias <= UMBRAL_FORTALEZA_ATRASO_DIAS
            and intentos_prom_tema <= UMBRAL_FORTALEZA_INTENTOS):
        return "Fortaleza"

    return "Neutro"


def diagnosticar_dataframe(df_agg):
    """
    Aplica el diagnóstico a un DataFrame agregado por (id_estudiante, categoria_macro)
    con las columnas: tasa_exito, atraso_prom_dias, intentos_prom_tema, n_interacciones.
    Devuelve el mismo DataFrame con la columna 'dominio_tema' añadida.
    """
    df_agg = df_agg.copy()
    df_agg['dominio_tema'] = df_agg.apply(
        lambda row: diagnosticar_dominio_tema(
            row['tasa_exito'], row['atraso_prom_dias'],
            row['intentos_prom_tema'], row['n_interacciones']
        ),
        axis=1
    )
    return df_agg
