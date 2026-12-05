# Runbook local

## Configuración y variables de entorno

Django carga variables del proceso y del `.env` junto a `manage.py`. Usa [example.env](../../blandskron/example.env) como inventario y configura valores propios del entorno. Mantén las credenciales fuera de Git. [Ajustes de Django](../../blandskron/blandskron/settings.py)

| Área | Variables y comportamiento |
| --- | --- |
| Django | `DJANGO_DEBUG` está desactivado por defecto. Con debug desactivado, definir `DJANGO_SECRET_KEY` y `DJANGO_ALLOWED_HOSTS` para servir el sitio. |
| Panel | `DJANGO_ADMIN_PATH` define la ruta relativa del panel. El valor predeterminado es `blandskron-panel`. Django resuelve sus enlaces y la entrada de robots desde esa ruta. |
| Transporte | `DJANGO_SECURE_SSL_REDIRECT` está activo por defecto fuera del runner de pruebas. Para una vista previa HTTP en loopback, desactivarlo sólo en el proceso local. |
| SQLite y estáticos | `DJANGO_DB_PATH` controla la ruta de la base. El valor local por defecto es `blandskron/db.sqlite3` y Compose apunta a `/data/db.sqlite3`. WhiteNoise sirve los estáticos recopilados en `STATIC_ROOT`. |
| Agente editorial | `EDITORIAL_AGENT_STAGING_ENABLED` y `EDITORIAL_AGENT_PRODUCTION_ENABLED` están desactivados por defecto. La audiencia HTTPS termina en `/api/editorial/v1`. La bandera de producción exige el dominio Blandskron y `DJANGO_DEBUG=false`. Para desarrollo nativo, `EDITORIAL_AGENT_ALLOW_LOCAL_HTTP` permite HTTP únicamente con debug activo, audiencia de loopback y peticiones del mismo host por loopback. [Credencial editorial de staging](#credencial-editorial-de-staging) |
| SMTP | `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_SSL`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `EMAIL_SUBJECT_PREFIX`, `EMAIL_TIMEOUT` y `CONTACT_NOTIFY_EMAIL`. El puerto 465 fuerza SSL y desactiva TLS. |
| Superusuario de Docker | `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL` y `DJANGO_SUPERUSER_PASSWORD` se leen en el entrypoint cuando corresponde. [Entrypoint](../../docker-entrypoint.sh) |

Las comprobaciones de configuración aparecen en [Pruebas](TESTS.md). El host canónico y la configuración efectiva de producción se validan en el ciclo de lanzamiento sin exponer valores sensibles.

## Django

Desde la raíz del repositorio, abre PowerShell y prepara el entorno. Antes de migrar, configura las variables locales según la tabla anterior y comprueba que la base es de desarrollo.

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
- **SMTP.** Revisar puerto, modo de cifrado y destinatario configurado con datos de prueba. [Configuración](#configuración-y-variables-de-entorno) · [Seguridad](SECURITY.md)
- **Producción.** El propietario confirmó cPanel y la consulta pública observó LiteSpeed. Quedan por confirmar el runtime y la revisión activos, el procedimiento de publicación y reinicio, la observabilidad y el respaldo efectivo. [Plan editorial](../BLANDSKRON-2027-EDITORIAL.md#estado-de-implementación-y-pendientes) · [Certificación de staging](../editorial/CONTRATO-STAGING.md#certificación-en-staging)

## Credencial editorial de staging

En el archivo de configuración privado del entorno aislado, habilitar la API y fijar su audiencia. Docker Compose carga estas variables mediante `env_file`. Sustituir el host de ejemplo por el de staging y asegurar que Django reconozca HTTPS a través del proxy de confianza.

```dotenv
EDITORIAL_AGENT_STAGING_ENABLED=true
EDITORIAL_AGENT_AUDIENCE=https://staging.example.com/api/editorial/v1
```

El arranque de Docker aplica las migraciones. El superadministrador activo tiene acceso a **Agentes editoriales** y **Claves API editoriales** por su rol. En **Claves API editoriales → Añadir**, selecciona un agente con un autor responsable activo, indica la vigencia y copia la clave. También puedes emitirla desde la ficha del agente. El valor completo se muestra una sola vez y la base conserva su huella. Entrega la clave mediante el almacén de credenciales del agente. El agente la envía como `Authorization: Bearer <clave>`. Para retirarla, selecciona su ID y ejecuta **Revocar las claves API seleccionadas**.

El panel permite preparar claves cuando hay una audiencia configurada y muestra si el servicio está desactivado. La configuración de la audiencia determina dónde podrá usarse la clave. La revocación está disponible mientras el servicio está desactivado y también para claves emitidas en una audiencia anterior de la misma base.

El sitio enlaza el manifiesto público `/.well-known/blandskron-editorial.json` desde el HTML y desde `/llms.txt`. El manifiesto contiene la URL de MCP y las rutas REST, la guía y el esquema de borrador. Con la clave, el agente consulta el contexto para elegir categoría y etiquetas y luego guarda su borrador. Para usar esta integración en el dominio público, configurar su audiencia HTTPS y habilitar explícitamente `EDITORIAL_AGENT_PRODUCTION_ENABLED` después del ensayo de staging.

Desde `blandskron/`, la persona operadora también puede emitir una credencial para un principal editorial.

```powershell
python manage.py editorial_agent issue agente-editorial --author-id 42 --ttl-hours 24
```

La vigencia predeterminada es de 24 horas y el máximo de staging es de siete días. El comando muestra el bearer una vez en la salida estándar y escribe su identificador y vencimiento en la salida de diagnóstico. Entregar el bearer al agente por un canal seguro y conservar el identificador para revocarlo. Usar una terminal privada y evitar que la salida estándar acabe en registros. La base guarda la huella del bearer.

```powershell
python manage.py editorial_agent revoke <id-de-credencial>
```

La revocación se comprueba en la siguiente solicitud. Emitir otra credencial para el mismo principal conserva la propiedad de sus borradores y cada credencial se revoca por su propio ID. El panel usa una sesión humana. REST y MCP usan la misma clave bearer, con las mismas reglas de propiedad y revisión. Para el cliente MCP usa la URL HTTPS de staging con el path exacto `/mcp`. [Contrato y conexión MCP de staging](../editorial/CONTRATO-STAGING.md) · [OpenAPI](../editorial/drafts.v1.openapi.json)

## Revisión y publicación en el panel

1. Entra a la URL del panel como superadministrador y abre **Artículos**. Allí se listan los artículos publicados y los borradores. Busca por título, autor o agente propietario, o filtra por estado. Usa **Añadir artículo** para crear un borrador humano.
2. Abre el borrador y usa **Guardar borrador** para crear una revisión privada. **Vista previa privada** muestra la revisión guardada. El historial identifica a quien editó, aprobó o publicó y permite abrir la vista previa de revisiones anteriores.
3. Usa **Aprobar y publicar ahora** para resolver ambas acciones juntas. Para programar, pulsa **Aprobar revisión** y luego elige la fecha. La aprobación transfiere el borrador al flujo humano. Una edición posterior requiere aprobar la revisión nueva. La publicación valida el autor responsable, el Markdown y la disponibilidad del slug. Los bloques especiales requieren incorporar su contenido al Markdown y vaciar el campo de bloques antes de aprobar.
4. Para corregir un artículo público, guarda y aprueba otra revisión. Hasta publicarla, el sitio sigue mostrando la revisión pública anterior. La corrección se aplica en la misma URL.

La vista previa requiere sesión de superadministrador, desactiva el almacenamiento en caché y la indexación y no carga imágenes del borrador. La API del agente conserva únicamente los permisos sobre sus borradores propios. [Contrato de permisos](../editorial/CONTRATO-STAGING.md#credencial-y-permisos)

## Publicaciones programadas

En el panel, aprueba la revisión y elige la fecha y hora local de Santiago. La programación muestra el desplazamiento UTC; si el cambio de hora repite un horario, selecciona su primera o segunda ocurrencia. Si la hora se omite por el cambio estacional, elige otra. La cola guarda el instante en UTC. Mientras esté pendiente puedes reprogramarla, cancelarla o publicar ahora. Guardar una revisión nueva cancela la programación anterior.

Configura una ejecución por minuto del comando desde el planificador del entorno, con el mismo código, configuración y base que usa Django. En un entorno con Docker Compose, este comando ejecuta un lote desde la raíz del proyecto.

```sh
docker compose exec -T web python manage.py publish_due_articles
```

Si el entorno Django se ejecuta directamente, usa `python manage.py publish_due_articles` con el intérprete y el directorio de la aplicación. Gunicorn atiende solicitudes y la ejecución periódica corresponde al planificador del entorno. El comando procesa hasta 100 trabajos por lote de forma predeterminada. Usa `--limit` para ajustar el tamaño.

El comando vuelve a comprobar la revisión y la autorización del superadministrador que la programó. Un error transitorio registrado se reintenta tras 1, 2, 4 y 8 minutos. Una transacción bloqueada queda pendiente para la siguiente ejecución. El lote informa cuántas publicaciones, reintentos, cancelaciones, fallos y omisiones hubo. Una programación fallida se puede volver a crear desde el panel después de revisar su mensaje. Repetir el comando conserva una sola publicación y una sola decisión por revisión.

## Migración del almacenamiento editorial

Las migraciones `blog.0004` y `blog.0005` crean el almacenamiento privado y copian las revisiones históricas. Después de migrar en staging, comparar el listado, sitemap y URLs de artículos conocidos con la línea base. Preparar una copia consistente de la base antes de una reversión. Volver hasta `0003` retira las tablas editoriales y, por tanto, sus borradores y revisiones. La migración de copia puede reaplicarse sobre `0004` conservando los snapshots ya registrados. [Datos y contratos](DATA_SCHEMA.md#almacenamiento-editorial-privado)

La migración `blog.0007` añade decisiones de aprobación y publicación, atribución de las ediciones humanas y resumen en la proyección pública. Una copia previa a una reversión conserva el registro editorial completo. [Migración del flujo](../../blandskron/blog/migrations/0007_editorial_workflow.py)

Las migraciones `blog.0008` y `blog.0009` añaden categorías y clasifican publicaciones históricas con etiquetas reconocidas. Si una publicación histórica carece de una coincidencia, conserva la categoría vacía. Para artículos del nuevo flujo, selecciona la categoría en **Artículos editoriales** y publica la revisión. El índice de cada artículo se genera a partir del Markdown. [Migración de categorías](../../blandskron/blog/migrations/0009_seed_categories.py)

La migración `blog.0010` crea la cola de publicación con un trabajo pendiente como máximo por artículo. Incluye la tabla en el respaldo antes de revertirla. [Migración de programación](../../blandskron/blog/migrations/0010_publication_jobs.py)

La migración `blog.0011` incorpora los artículos históricos con URL válida al panel unificado. Conserva los IDs y slugs públicos y registra la versión pública actual en el historial cuando difiere del snapshot anterior. Revertir la migración conserva los historiales creados. [Migración de unificación](../../blandskron/blog/migrations/0011_unify_editorial_admin.py)

## Restauración y reversión editorial

1. Identifica la revisión de la aplicación, la migración aplicada, la base activa y el último punto de recuperación. Antes de un cambio, verifica que puedes arrancar la versión anterior y protege una copia consistente junto con su fecha UTC, configuración de referencia y ubicación de medios, cuando existan.
2. Si necesitas revertir, pausa el ejecutor de publicaciones y las escrituras editoriales antes de cambiar de base o versión. Conserva la base del incidente. Para SQLite, genera la copia con la API de respaldo, como `sqlite3.Connection.backup()`, y restáurala en un archivo nuevo. Valida `PRAGMA integrity_check` y `PRAGMA foreign_key_check` antes de apuntar Django a la copia. [API de respaldo de SQLite](https://sqlite.org/backup.html) · [API de Python](https://docs.python.org/3.13/library/sqlite3.html#sqlite3.Connection.backup)
3. Para un rollback de aplicación con esquema compatible, arranca la imagen o versión anterior sobre una copia con el esquema vigente. Comprueba las migraciones, las URLs históricas, el artículo publicado y el estado de revisiones, decisiones y trabajos. Si necesitas revertir también el esquema, ensaya primero en un clon. Bajar de `blog.0010` a `blog.0009` elimina la cola de publicaciones. Reaplicar la migración crea una cola vacía. Para recuperar sus trabajos, vuelve a una copia compatible que ya los contenga.
4. Compara los cambios posteriores al punto restaurado, incluidas publicaciones y revocaciones de claves. Verifica las revocaciones antes de reabrir MCP o REST y revisa las fechas y autorizaciones de los trabajos pendientes antes de reactivar el ejecutor. Evita aplicar automáticamente trabajos vencidos hasta completar esa conciliación.
5. Valida por HTTPS panel, rutas históricas, listado, búsqueda, sitemap, feeds y acceso a borradores desde los clientes acordados. Registra el tiempo desde el inicio de la recuperación hasta el servicio verificado y qué escrituras posteriores al respaldo requieren recuperación manual. Conserva una ruta de regreso a la versión candidata y la autorización del responsable.

El ensayo local usa datos sintéticos y TLS directo en Gunicorn. El procedimiento debe repetirse con el proxy, el runtime y el mecanismo de respaldo efectivos de staging. [Validación del ciclo 10](TESTS.md#preparación-de-lanzamiento-editorial)
