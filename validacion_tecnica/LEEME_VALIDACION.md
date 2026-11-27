# Validación técnica del producto (VI.4 de la tesis)

Batería reproducible que respalda la sección VI.4. Se ejecuta sobre una copia aislada del repositorio
con una base SQLite temporal: no toca la base de datos de Neon ni la aplicación publicada.

## Requisitos
```
pip install -r ../requirements.txt pytest playwright pip-audit radon
python -m playwright install chromium
```

## Ejecución (desde esta carpeta)
| Qué | Comando | Resultado en la tesis |
|---|---|---|
| 37 pruebas automatizadas (funcionales, seguridad, fiabilidad, integración) | `cd pruebas` y luego `python -m pytest -v` | Tablas 20, 21 y 23; VI.4 |
| Tiempos de respuesta y usuarios simultáneos | `python rendimiento.py` | Tabla 22 y Figura 31 |
| Recorrido en navegador real (escritorio y teléfono) | `python navegador.py` | Figura 32 |
| Figura de rendimiento | `python fig_rend.py` | Figura 31 |
| Vulnerabilidades de dependencias | `pip-audit -r ../requirements.txt -s pypi` | Tabla 23 (A03) |
| Complejidad ciclomática | `radon cc -s -a ../app.py ../motor_recomendacion.py ../its_web` | VI.4 (mantenibilidad) |

La prueba I01 compara el modelo desplegado con el generado en la evaluación. Para ejecutarla, indique los archivos
que produjo `pipeline/entrenar_recomendador.py`; si no se indican, la prueba se omite:
```
set ITS_MODELO_EVALUADO=ruta\motor_recomendacion.pkl
set ITS_CALIB_EVALUADA=ruta\calibracion_diagnostico.json
```

Los tiempos dependen del equipo: los de la tesis se midieron con 2 núcleos, Python 3.13 y SQLite (6/10/2026).
La carpeta `resultados/` contiene las salidas de esa ejecución (JSON, reporte JUnit, auditoría y capturas).
