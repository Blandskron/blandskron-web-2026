# Runbook local

## Django

Desde la raíz del repositorio, abre PowerShell y prepara el entorno. Antes de migrar, configura las variables locales con la guía de [Configuración](CONFIG.md) y comprueba que la base es de desarrollo.

```powershell
cd blandskron
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

La vista previa está en `http://127.0.0.1:8000/`. Si la petición local pasa a HTTPS y falla, verifica el ajuste de redirección en el proceso de vista previa. Si Django rechaza el host, revisa `DJANGO_ALLOWED_HOSTS`.

## Docker Compose

Desde la raíz, con el entorno local preparado, ejecuta `docker compose up --build`. Compose publica el puerto 8000 y persiste la base en un volumen. El entrypoint aplica migraciones, recopila estáticos y arranca Gunicorn con tres workers. [Compose](../../docker-compose.yml) · [Entrypoint](../../docker-entrypoint.sh)

Si el problema es una capa de build obsoleta, recompila con `docker compose build --no-cache web` y recrea ese servicio con `docker compose up -d --force-recreate web`.

## Diagnóstico

- **Base o estáticos.** Comprobar migraciones y recopilación según [Pruebas](TESTS.md).
- **SMTP.** Revisar puerto, modo de cifrado y destinatario configurado con datos de prueba. [Configuración](CONFIG.md) · [Seguridad](SECURITY.md)
- **Producción.** Queda por confirmar el proveedor de despliegue, el procedimiento de publicación y reinicio, la observabilidad y el respaldo de SQLite.
