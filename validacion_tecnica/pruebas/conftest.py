"""Entorno de pruebas: copia aislada de la aplicación con una base SQLite propia."""
import os, shutil, sys, tempfile, pytest

REPO = os.environ.get('ITS_REPO', os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')))
TMP = tempfile.mkdtemp(prefix='its_val_')
APP = os.path.join(TMP, 'app')
shutil.copytree(REPO, APP, ignore=shutil.ignore_patterns('.git', '__pycache__', 'its_local.db', 'validacion_tecnica'))
os.environ['DATABASE_URL'] = 'sqlite:///' + os.path.join(TMP, 'pruebas.db')
os.chdir(APP)
sys.path.insert(0, APP)

@pytest.fixture(scope='session')
def app_dir():
    return APP
