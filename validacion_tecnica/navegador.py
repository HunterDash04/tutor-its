"""Prueba de extremo a extremo en navegador real (Chromium) en escritorio y móvil."""
import json, os, shutil, socket, subprocess, sys, tempfile, time
BASE = os.path.dirname(os.path.abspath(__file__))
from playwright.sync_api import sync_playwright
REPO = os.environ.get('ITS_REPO', os.path.normpath(os.path.join(BASE, '..')))
TMP = tempfile.mkdtemp(prefix='its_nav_'); APP = os.path.join(TMP, 'app')
shutil.copytree(REPO, APP, ignore=shutil.ignore_patterns('.git', '__pycache__', 'validacion_tecnica'))
env = dict(os.environ, DATABASE_URL='sqlite:///' + os.path.join(TMP, 'nav.db'))
PORT = 8599
srv = subprocess.Popen([sys.executable, '-m', 'streamlit', 'run', 'app.py', '--server.port', str(PORT),
                        '--server.headless', 'true', '--browser.gatherUsageStats', 'false'],
                       cwd=APP, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(60):
    try: socket.create_connection(('127.0.0.1', PORT), 1).close(); break
    except OSError: time.sleep(1)
URL = f'http://127.0.0.1:{PORT}'
SHOTS = os.path.join(BASE, 'resultados', 'capturas'); os.makedirs(SHOTS, exist_ok=True)
DISP = {'escritorio': dict(viewport={'width': 1366, 'height': 768}),
        'movil': dict(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=2)}
res = {}
def esperar_texto(page, texto, timeout=60000):
    page.get_by_text(texto, exact=False).first.wait_for(timeout=timeout)
with sync_playwright() as p:
    nav = p.chromium.launch()
    for nombre, opts in DISP.items():
        r = {}
        for rep in range(3):
            ctx = nav.new_context(**opts); page = ctx.new_page()
            t = time.perf_counter(); page.goto(URL); esperar_texto(page, 'Iniciar sesión')
            page.get_by_label('Usuario').first.wait_for()
            r.setdefault('carga_login_s', []).append(time.perf_counter() - t)
            if rep == 0: page.screenshot(path=f'{SHOTS}/{nombre}_1_acceso.png', full_page=True)
            page.get_by_role('tab', name='Crear cuenta').click()
            usuario = f'{nombre[:3]}nav{rep}'
            page.get_by_label('Elige un usuario').fill(usuario)
            page.get_by_label('Nombre completo').fill('Prueba Navegador')
            page.get_by_label('Contraseña (mínimo 8 caracteres)').fill('clave1234')
            page.get_by_label('Repite la contraseña').fill('clave1234')
            page.get_by_text('He leído y acepto').click()
            t = time.perf_counter(); page.get_by_role('button', name='Crear cuenta').click()
            esperar_texto(page, 'calibrar tu punto de partida')
            r.setdefault('registro_s', []).append(time.perf_counter() - t)
            t = time.perf_counter(); page.get_by_role('button', name='Empezar').click()
            esperar_texto(page, 'Tu siguiente ejercicio')
            r.setdefault('primera_recomendacion_s', []).append(time.perf_counter() - t)
            if rep == 0: page.screenshot(path=f'{SHOTS}/{nombre}_2_practicar.png', full_page=True)
            for k in range(3):
                h3 = lambda: page.locator('h3').filter(has_text='·').first.inner_text()
                antes = h3()
                t = time.perf_counter(); page.get_by_role('button', name='Registrar').click()
                page.wait_for_function('a => [...document.querySelectorAll("h3")].some(e => e.innerText.includes("·") && e.innerText !== a)', arg=antes, timeout=60000)
                esperar_texto(page, 'Resultado registrado')
                r.setdefault('registrar_resultado_s', []).append(time.perf_counter() - t)
            desborde = page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
            r.setdefault('desborde_horizontal_px', []).append(desborde)
            page.get_by_role('tab', name='Mi progreso').click(); esperar_texto(page, 'Tu ruta de aprendizaje')
            if rep == 0: page.screenshot(path=f'{SHOTS}/{nombre}_3_progreso.png', full_page=True)
            ctx.close()
        res[nombre] = {k: ({'mediana': round(sorted(v)[len(v)//2], 2), 'max': round(max(v), 2)} if not k.startswith('desborde') else max(v)) for k, v in r.items()}
        res[nombre]['n_por_medida'] = {k: len(v) for k, v in r.items()}
    res['navegador'] = f'Chromium {nav.version}'
    nav.close()
srv.terminate()
json.dump(res, open(os.path.join(BASE, 'resultados', 'navegador.json'), 'w'), indent=1, ensure_ascii=False)
print(json.dumps(res, indent=1, ensure_ascii=False))
