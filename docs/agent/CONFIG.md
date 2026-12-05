# Configuración

Django carga variables del proceso y del `.env` junto a `manage.py`. Usa [example.env](../../example.env) como inventario y configura valores propios del entorno. Mantén las credenciales fuera de Git. [Ajustes de Django](../../blandskron/blandskron/settings.py)

| Área | Variables y comportamiento |
| --- | --- |
| Django | `DJANGO_DEBUG` está desactivado por defecto. Con debug desactivado, definir `DJANGO_SECRET_KEY` y `DJANGO_ALLOWED_HOSTS` para servir el sitio. |
| Panel | `DJANGO_ADMIN_PATH` define la ruta relativa del panel. El valor predeterminado es `blandskron-panel`. Django resuelve sus enlaces y la entrada de robots desde esa ruta. |
| Transporte | `DJANGO_SECURE_SSL_REDIRECT` está activo por defecto fuera del runner de pruebas. Para una vista previa HTTP en loopback, desactivarlo sólo en el proceso local. |
| SQLite y estáticos | `DJANGO_DB_PATH` controla la ruta de la base. El valor local por defecto es `blandskron/db.sqlite3` y Compose apunta a `/data/db.sqlite3`. WhiteNoise sirve los estáticos recopilados en `STATIC_ROOT`. |
| Agente editorial | `EDITORIAL_AGENT_STAGING_ENABLED` y `EDITORIAL_AGENT_PRODUCTION_ENABLED` están desactivados por defecto. La audiencia HTTPS termina en `/api/editorial/v1`. La bandera de producción exige el dominio Blandskron y `DJANGO_DEBUG=false`. Para desarrollo nativo, `EDITORIAL_AGENT_ALLOW_LOCAL_HTTP` permite HTTP únicamente con debug activo, audiencia de loopback y peticiones del mismo host por loopback. [Operación](RUNBOOK.md#credencial-editorial-de-staging) |
| SMTP | `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_SSL`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `EMAIL_SUBJECT_PREFIX`, `EMAIL_TIMEOUT` y `CONTACT_NOTIFY_EMAIL`. El puerto 465 fuerza SSL y desactiva TLS. |
| Superusuario de Docker | `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL` y `DJANGO_SUPERUSER_PASSWORD` se leen en el entrypoint cuando corresponde. [Entrypoint](../../docker-entrypoint.sh) |

Las comprobaciones de configuración aparecen en [Pruebas](TESTS.md). El host canónico y la configuración efectiva de producción se validan en el ciclo de lanzamiento sin exponer valores sensibles.
