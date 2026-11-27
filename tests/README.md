# Pruebas automatizadas

```
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest tests -v
python -m pytest tests --cov=its_web --cov=motor_recomendacion --cov=reglas_diagnostico --cov-report=term
```

Cada prueba usa una base SQLite temporal y vacía; no se toca la base publicada ni hace falta ningún secreto.
Las pruebas de Codeforces usan respuestas simuladas, por lo que no necesitan internet.

| Archivo | Qué verifica |
|---|---|
| `test_seguridad.py` | Cifrado PBKDF2-SHA256 (600 000 iteraciones, sal aleatoria), verificación, hashes corruptos o alterados, actualización de cifrado antiguo, validación de usuario y contraseña, contraseña temporal |
| `test_reglas.py` | Estados cognitivos, calibración del diagnóstico en vivo (α = 0.2, umbrales), índice de rendimiento y cambio de estado |
| `test_motor.py` | Elo y estado del estudiante, categorías de Codeforces, probabilidades del modelo entrenado (validez, monotonía), política de la zona de desarrollo próximo (metas 0.75 / 0.60 / 0.45), no repetición de problemas |
| `test_db.py` | Usuarios, intentos, consentimiento, bloqueo tras 5 fallos (y su expiración), normalización de la URL de la base |
| `test_servicio.py` | Flujo de recomendar, registrar y diagnosticar; omitir, primer envío, persistencia, sesión larga, tiempo de respuesta (p95 < 1 s) |
| `test_codeforces.py` | Verificación de envíos, desfase de 60 s, veredictos, mensajes de error en español |
| `test_interfaz.py` | Registro, consentimiento, inicio de sesión, bloqueo, panel docente, práctica, cambio de contraseña (AppTest de Streamlit) |
| `test_demo.py` | Sembrado y borrado de estudiantes de demostración |

## Datos de demostración

`demo/sembrar_demo.py` crea estudiantes `demo_001`, `demo_002`, etc. con historiales simulados, para probar el
panel docente y las gráficas. Son datos simulados, no de estudiantes reales. La ayuda se ve con
`python demo/sembrar_demo.py -h`.
