"""Eficiencia de desempeño (comportamiento temporal y capacidad) del lado del servidor."""
import json, os, shutil, statistics, subprocess, sys, tempfile, time
BASE = os.path.dirname(os.path.abspath(__file__))
import numpy as np
REPO = os.environ.get('ITS_REPO', os.path.normpath(os.path.join(BASE, '..')))
TMP = tempfile.mkdtemp(prefix='its_perf_'); APP = os.path.join(TMP, 'app')
shutil.copytree(REPO, APP, ignore=shutil.ignore_patterns('.git', '__pycache__', 'validacion_tecnica'))
os.environ['DATABASE_URL'] = 'sqlite:///' + os.path.join(TMP, 'perf.db')
os.chdir(APP); sys.path.insert(0, APP)
res = {}
def resumen(v):
    v = np.array(v) * 1000
    return {'n': len(v), 'mediana_ms': round(float(np.median(v)), 1), 'p95_ms': round(float(np.percentile(v, 95)), 1),
            'max_ms': round(float(v.max()), 1)}

# 1) carga del modelo en un proceso nuevo (arranque en frío de la aplicación)
cargas = []
for _ in range(5):
    out = subprocess.run([sys.executable, '-c', 'import time;t=time.perf_counter();from its_web import servicio;'
                          'servicio.cargar_motor();print(time.perf_counter()-t)'], capture_output=True, text=True, cwd=APP)
    cargas.append(float(out.stdout.strip()))
res['carga_modelo'] = resumen(cargas)

# 2) recomendación y registro según el tamaño del historial
from its_web import db, servicio, seguridad
motor = servicio.cargar_motor()
rng = np.random.default_rng(1)
rec, reg, por_tramo = [], [], {'0-49': [], '50-99': [], '100-199': [], '200-299': []}
for k in range(3):
    uid = db.crear_usuario(f'perf{k}', seguridad.hashear('clave1234'))
    db.actualizar_usuario(uid, gpa=15.0, habilidad_inicial=1150.0)
    u = db.usuario_por_id(uid)
    for n in range(300):
        t = time.perf_counter(); it = servicio.recomendacion_actual(motor, u); dt_rec = time.perf_counter() - t
        t = time.perf_counter(); servicio.registrar(u, it, 'resuelto' if rng.random() < .6 else 'no_resuelto', 1, 'manual', 60)
        dt_reg = time.perf_counter() - t
        rec.append(dt_rec); reg.append(dt_reg)
        tramo = '0-49' if n < 50 else '50-99' if n < 100 else '100-199' if n < 200 else '200-299'
        por_tramo[tramo].append(dt_rec + dt_reg)
res['recomendacion'] = resumen(rec); res['registro'] = resumen(reg)
res['ciclo_por_historial'] = {k: resumen(v) for k, v in por_tramo.items()}

# 3) interacción completa en la aplicación (re-ejecución del script de Streamlit tras registrar un resultado)
sys.path.insert(0, os.path.join(BASE, 'pruebas'))
from utilidades import estudiante_listo, registrar_resultado
tiempos = []
_, at = estudiante_listo()
for i in range(30):
    t = time.perf_counter(); registrar_resultado(at, i % 2 == 0, 1); tiempos.append(time.perf_counter() - t)
res['interaccion_app_registrar'] = resumen(tiempos)

# 4) capacidad: usuarios concurrentes (hilos) con un ciclo recomendación+registro cada uno
from concurrent.futures import ThreadPoolExecutor
def ciclo(i):
    uid = db.crear_usuario(f'conc{i}_{time.time_ns()}', seguridad.hashear('clave1234'))
    db.actualizar_usuario(uid, gpa=15.0, habilidad_inicial=1150.0); u = db.usuario_por_id(uid)
    ts = []
    for _ in range(10):
        t = time.perf_counter(); it = servicio.recomendacion_actual(motor, u)
        servicio.registrar(u, it, 'resuelto', 1, 'manual', 30); ts.append(time.perf_counter() - t)
    return ts
for nc in (1, 10, 25):
    t0 = time.perf_counter()
    with ThreadPoolExecutor(nc) as ex:
        tt = [x for l in ex.map(ciclo, range(nc)) for x in l]
    res[f'concurrencia_{nc}'] = {**resumen(tt), 'errores': 0, 'duracion_s': round(time.perf_counter() - t0, 1)}
import platform
res['entorno'] = {'cpu': os.cpu_count(), 'python': platform.python_version(), 'bd': 'SQLite (local)'}
json.dump(res, open(os.path.join(BASE, 'resultados', 'rendimiento.json'), 'w'), indent=1, ensure_ascii=False)
print(json.dumps(res, indent=1, ensure_ascii=False))
