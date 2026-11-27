"""
Crea estudiantes de demostración en la base de datos de la aplicación.

Cada estudiante responde a los ejercicios que le recomienda el motor con la probabilidad que
predice el modelo, más un sesgo propio (unos rinden mejor y otros peor de lo esperado). Sirve
para probar el panel docente, las gráficas de progreso y la carga. Son datos simulados, no de
estudiantes reales. Todos los usuarios llevan el prefijo "demo_", para distinguirlos y borrarlos.

Uso (desde la raíz del repositorio):
    python demo/sembrar_demo.py --clave "UnaClaveDeDemo1" --estudiantes 40 --ejercicios 25
    python demo/sembrar_demo.py --borrar

Por defecto escribe en la base local its_local.db. Para usar la base publicada (Neon) hay que
definir DATABASE_URL y agregar --confirmar-base-publicada.
"""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from its_web import db, seguridad, servicio                      # noqa: E402
from topicos_codeforces import categorias_de                       # noqa: E402

PREFIJO = 'demo_'
NOMBRES = ['Lucía', 'Mateo', 'Valeria', 'Diego', 'Camila', 'Sebastián', 'Fernanda', 'Adrián', 'Daniela',
           'Gabriel', 'Renata', 'Joaquín', 'Alejandra', 'Nicolás', 'Paula', 'Andrés', 'Mariana', 'Rodrigo',
           'Sofía', 'Bruno']


def borrar():
    from sqlalchemy import delete, select
    with db.motor_bd().begin() as c:
        ids = [r[0] for r in c.execute(select(db.usuarios.c.id).where(db.usuarios.c.usuario.like(PREFIJO + '%')))]
        for t in (db.intentos, db.consentimientos):
            c.execute(delete(t).where(t.c.usuario_id.in_(ids)))
        c.execute(delete(db.bloqueos).where(db.bloqueos.c.usuario.like(PREFIJO + '%')))
        c.execute(delete(db.usuarios).where(db.usuarios.c.id.in_(ids)))
    print(f'Se borraron {len(ids)} estudiantes de demostración.')


def sembrar(n, ejercicios, clave, semilla):
    rng = np.random.default_rng(semilla)
    motor = servicio.cargar_motor('motor_recomendacion.pkl')
    hash_ = seguridad.hashear(clave)           # una sola derivación (600 000 iteraciones) para todos
    base_t = db.ahora() - 21 * 86400
    creados = 0
    for k in range(n):
        usuario = f'{PREFIJO}{k + 1:03d}'
        if db.buscar_usuario(usuario):
            continue
        gpa = float(np.clip(rng.normal(14, 2.5), 8, 20).round(1))
        hab0, _ = servicio.habilidad_inicial(gpa)
        sesgo = rng.normal(0, 0.6)                          # >0 rinde mejor de lo que el modelo espera, <0 peor
        n_ej = int(np.clip(rng.normal(ejercicios, ejercicios * 0.35), 3, ejercicios * 2))
        uid = db.crear_usuario(usuario, hash_, f'{NOMBRES[k % len(NOMBRES)]} (demo {k + 1})')
        t = base_t + int(rng.integers(0, 14 * 86400))
        db.actualizar_usuario(uid, gpa=gpa, habilidad_inicial=hab0, creado_en=t, ultimo_acceso=t)
        db.registrar_consentimiento(uid, 'demo')
        u = db.usuario_por_id(uid)
        for _ in range(n_ej):
            it = servicio.recomendacion_actual(motor, u)
            # probabilidad real de acertar al primer envío: la que predice el modelo (que está calibrada),
            # desplazada por el sesgo propio de cada estudiante (unos rinden por encima y otros por debajo)
            logit = np.log(it['p_exito'] / (1 - it['p_exito'])) + sesgo
            p_real = 1 / (1 + np.exp(-logit))
            if rng.random() < 0.06:
                res, env = 'omitido', None
            elif rng.random() < p_real:
                res, env = 'resuelto', 1          # p_real es la probabilidad de acertar al primer envío
            else:
                res, env = 'no_resuelto', int(rng.integers(1, 6))
            t += int(rng.integers(300, 3600 * 6))
            servicio.registrar(u, {**it, 'mostrado_en': t - int(rng.integers(120, 2400))}, res, env, 'manual', int(rng.integers(120, 2400)))
            db.actualizar_intento(it['id'], mostrado_en=t - 600, registrado_en=t)
            db.actualizar_usuario(uid, ultimo_acceso=t)
        creados += 1
        if creados % 10 == 0:
            print(f'  {creados} estudiantes…')
    print(f'Listo: {creados} estudiantes de demostración; intentos en total: {len(db.todos_los_intentos())}.')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--estudiantes', type=int, default=40)
    ap.add_argument('--ejercicios', type=int, default=25, help='promedio de ejercicios por estudiante')
    ap.add_argument('--clave', help='contraseña común de las cuentas demo (mínimo 8 caracteres)')
    ap.add_argument('--semilla', type=int, default=2026,
                    help='fija habilidades y respuestas; el motor elige al azar entre sus 5 mejores ejercicios, así que la secuencia exacta varía')
    ap.add_argument('--borrar', action='store_true', help='elimina todas las cuentas demo_*')
    ap.add_argument('--confirmar-base-publicada', action='store_true')
    a = ap.parse_args()
    url = db._url()
    if not url.startswith('sqlite') and not a.confirmar_base_publicada:
        sys.exit('DATABASE_URL apunta a una base que no es local. Si es lo que quieres, agrega --confirmar-base-publicada.')
    print('Base:', url.split('@')[-1])
    if a.borrar:
        borrar()
    else:
        if not a.clave or seguridad.validar_clave(a.clave):
            sys.exit('Indica --clave con al menos 8 caracteres.')
        sembrar(a.estudiantes, a.ejercicios, a.clave, a.semilla)
