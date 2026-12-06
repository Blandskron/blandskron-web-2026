# Runbook local

## Configuración y variables de entorno

Django carga variables del proceso y del `.env` junto a `manage.py`. Usa [example.env](../../blandskron/example.env) como inventario y configura valores propios del entorno. Mantén las credenciales fuera de Git. [Ajustes de Django](../../blandskron/blandskron/settings.py)

| Área | Variables y comportamiento |
| --- | --- |
| Django | `DJANGO_DEBUG` está desactivado por defecto. Con debug desactivado, definir `DJANGO_SECRET_KEY` y `DJANGO_ALLOWED_HOSTS` para servir el sitio. |
| Panel | `DJANGO_ADMIN_PATH` define la ruta relativa del panel. El valor predeterminado es `blandskron-panel`. Django resuelve sus enlaces y la entrada de robots desde esa ruta. |
| Transporte | `DJANGO_SECURE_SSL_REDIRECT` está activo por defecto fuera del runner de pruebas. Para una vista previa HTTP en loopback, desactivarlo sólo en el proceso local. |
| SQLite y estáticos | `DJANGO_DB_PATH` controla la ruta de la base. Una ruta relativa se resuelve junto a `manage.py`, sea cual sea el directorio de trabajo: `DJANGO_DB_PATH=db_blandskron.sqlite3` apunta a `blandskron/db_blandskron.sqlite3` en local y en cPanel. Sin valor se usa `blandskron/db.sqlite3`. Compose fija la ruta absoluta `/data/db.sqlite3`. WhiteNoise sirve los estáticos recopilados en `STATIC_ROOT`. |
| Agente editorial | `EDITORIAL_AGENT_STAGING_ENABLED` y `EDITORIAL_AGENT_PRODUCTION_ENABLED` están desactivados por defecto. La audiencia HTTPS termina en `/api/editorial/v1`. En producción se usan `EDITORIAL_AGENT_PRODUCTION_ENABLED=true` y `EDITORIAL_AGENT_AUDIENCE=https://www.blandskron.com/api/editorial/v1`; la bandera exige el dominio Blandskron y `DJANGO_DEBUG=false`. Para desarrollo nativo, `EDITORIAL_AGENT_ALLOW_LOCAL_HTTP` permite HTTP únicamente con debug activo, audiencia de loopback y peticiones del mismo host por loopback, con la bandera de producción desactivada. [Agente editorial](#agente-editorial) |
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

Desde la raíz, con el entorno local preparado, ejecuta `docker compose up --build`. Compose carga `blandskron/.env`, publica el puerto 8000 solo en `127.0.0.1` y persiste la base (`sqlite_data`) y los estáticos recopilados (`static_volume`) en volúmenes. El entrypoint aplica migraciones, recopila estáticos y arranca Gunicorn con tres workers. [Compose](../../docker-compose.yml) · [Entrypoint](../../docker-entrypoint.sh)

Si el problema es una capa de build obsoleta, recompila con `docker compose build --no-cache web` y recrea ese servicio con `docker compose up -d --force-recreate web`.

## Actualización en cPanel

La carpeta `blandskron/` es la aplicación completa que corre en cPanel: arranca con [passenger_wsgi.py](../../blandskron/passenger_wsgi.py) y usa su `.env`, `db_blandskron.sqlite3` y `staticfiles/`. Los agentes de desarrollo no intervienen en cPanel.

### Preparar en local

Antes de cada subida, desde `blandskron/` y con el bloque de desarrollo del `.env` comentado:

```powershell
python manage.py migrate
python manage.py collectstatic --noinput --clear
python manage.py check --deploy
```

`migrate` deja la base local con el esquema final. `collectstatic` genera `staticfiles/` con nombres con hash y su manifiesto, que WhiteNoise necesita con debug desactivado. Detén el servidor local antes de copiar la base.

### Subir y reiniciar

1. Respalda la base del servidor si quieres conservar una copia: la base local la reemplaza.
2. Copia la carpeta `blandskron/` completa, incluidos `.env`, `db_blandskron.sqlite3` y `staticfiles/`. La carpeta `env/` de la raíz del repositorio no se sube.
3. Instala las dependencias en el entorno Python de la aplicación: `pip install -r requirements.txt`.
4. Reinicia la aplicación desde **Setup Python App**.

El cron de `publish_due_articles` por minuto se configura una sola vez en cPanel. Después de reiniciar, verifica portada, blog, `/credenciales/` y el panel por HTTPS. Para el agente editorial, `https://www.blandskron.com/.well-known/blandskron-editorial.json` debe listar las URLs con `www` y una petición con la clave a `https://www.blandskron.com/api/editorial/v1/context` debe responder `200`. Un `401` con una clave vigente indica que el servidor no pasa la cabecera `Authorization` a Django.

## Contenido y migraciones

La portada y las fichas de proyectos se editan en los parciales y el [registro de proyectos](../../blandskron/landing/portfolio.py). Las credenciales y los artículos se administran en Django con sus flujos respectivos. [Sistema de diseño](../../.agents/skills/blandskron-design-system/SKILL.md) · [Credenciales profesionales](#catálogo-de-credenciales-profesionales) · [Panel editorial](#revisión-y-publicación-en-el-panel)

Antes de aplicar una migración, conserva la versión anterior y un respaldo consistente. Prueba la versión anterior sobre una copia del esquema vigente. Revertir `landing.0002` elimina la tabla de credenciales. Para recuperar las filas, restaura el respaldo que ya contenga esa migración y verifica el catálogo junto con las URLs públicas y el estado editorial. [Procedimiento de restauración](#restauración-y-reversión-editorial)

## Diagnóstico

- **Base o estáticos.** Comprobar migraciones y recopilación según [Pruebas](TESTS.md).
- **SMTP.** Revisar puerto, modo de cifrado y destinatario configurado con datos de prueba. [Configuración](#configuración-y-variables-de-entorno) · [Seguridad](SECURITY.md)
- **Producción.** Se aloja en cPanel y la opera el propietario de forma manual: despliegue, cron de `publish_due_articles`, respaldos, proxy y cabeceras, Search Console y analítica. Los agentes de desarrollo trabajan solo en el entorno local y en Docker.

## Catálogo de credenciales profesionales

En Django admin, abre **Landing → Credenciales profesionales**. Crea el registro en borrador y completa nombre, categoría, emisor y fecha de emisión. Añade vencimiento cuando conste en la fuente y opcionalmente el nombre del archivo `.webp` de `static/certificados/vistas/` en `preview_filename`. Para publicar, verifica la evidencia y agrega un enlace HTTPS autorizado (seleccionando `verification_kind`: certificado individual, perfil en la plataforma o LinkedIn) o un PDF privado de hasta 5 MB. El estado **Publicada** permite mostrar el registro desde la fecha de emisión. **Destacar en portada** lo incluye entre los tres más recientes destacados. Cambia a **Archivada** para retirarlo.

Para sincronizar el catálogo versionado desde `blandskron/`, ejecuta `python manage.py sync_credentials`. Para incorporar certificados nuevos, convierte cada PDF a WebP de 1150 px de ancho en `static/certificados/vistas/` con el mismo nombre base que el PDF, declara la entrada en el catálogo y ejecuta `python manage.py sync_credentials --attach-pdf`. El comando guarda en `evidence_pdf` el PDF de `static/certificados/` cuyo nombre coincide y no modifica el respaldo de los registros sin PDF en disco. No uses `--replace` cuando los PDF originales ya se eliminaron: borra todas las filas y los respaldos guardados en la base se pierden. Después de verificar los respaldos, elimina los PDF de `static/certificados/` antes de ejecutar `collectstatic` para que no queden publicados. [Catálogo base](../../blandskron/landing/credentials_catalog.py) · [Comando](../../blandskron/landing/management/commands/sync_credentials.py)

La descarga del respaldo está disponible en la ficha del panel para el personal con permiso sobre el modelo. El PDF forma parte de la base y de sus copias. Mantén el CV completo y los archivos de respaldo privado fuera de los recursos públicos. [Contrato de datos](DATA_SCHEMA.md#catálogo-de-credenciales)

## Agente editorial

Un agente externo escribe borradores en el sitio con una API key. En producción, el `.env` activa la API para el dominio canónico:

```dotenv
EDITORIAL_AGENT_PRODUCTION_ENABLED=true
EDITORIAL_AGENT_AUDIENCE=https://www.blandskron.com/api/editorial/v1
EDITORIAL_AGENT_STAGING_ENABLED=false
EDITORIAL_AGENT_ALLOW_LOCAL_HTTP=false
```

La API solo atiende HTTPS en `www.blandskron.com`: una petición a `blandskron.com` sin `www` se rechaza con `403`. Al agente le entregas la clave y la URL `https://www.blandskron.com`; con ella descubre el manifiesto, MCP y REST. Lo que escribe queda como borrador privado hasta que lo apruebes y publiques desde el panel. [Revisión y publicación](#revisión-y-publicación-en-el-panel)

El superadministrador activo tiene acceso a **Agentes editoriales** y **Claves API editoriales** por su rol. En **Claves API editoriales → Añadir**, selecciona un agente con un autor responsable activo, elige la vigencia y copia la clave. Las opciones son 1 hora, 24 horas, 7, 15 o 30 días, o **Sin caducidad**: usa una clave temporal para un agente en prueba y una sin caducidad solo para un agente de confianza, que sirve hasta que la revoques. También puedes emitirla desde la ficha del agente. El valor completo se muestra una sola vez y la base conserva su huella. Entrega la clave mediante el almacén de credenciales del agente. El agente la envía como `Authorization: Bearer <clave>`. Para retirarla, selecciona su ID y ejecuta **Revocar las claves API seleccionadas**.

El panel permite preparar claves cuando hay una audiencia configurada y muestra si el servicio está desactivado. La configuración de la audiencia determina dónde podrá usarse la clave. La revocación está disponible mientras el servicio está desactivado y también para claves emitidas en una audiencia anterior de la misma base.

El sitio enlaza el manifiesto público `/.well-known/blandskron-editorial.json` desde el HTML y desde `/llms.txt`. El manifiesto contiene la URL de MCP y las rutas REST, la guía y el esquema de borrador. Con la clave, el agente consulta el contexto para elegir categoría y etiquetas y luego guarda su borrador. Cada creación o edición por REST lleva una cabecera `Idempotency-Key` válida según el [esquema del borrador](../../blandskron/blog/schemas/drafts.v1.schema.json).

Desde `blandskron/`, la persona operadora también puede emitir una credencial para un principal editorial.

```powershell
python manage.py editorial_agent issue agente-editorial --author-id 42 --ttl-hours 168
python manage.py editorial_agent issue agente-de-confianza --author-id 42 --no-expiry
```

`--ttl-hours` acepta de 1 a 720 horas (30 días) y vale 24 si se omite. `--no-expiry` emite una clave sin caducidad. Al vencer una clave temporal, emite otra para el mismo agente; sus borradores siguen siendo suyos. El comando muestra el bearer una vez en la salida estándar y escribe su identificador y vencimiento en la salida de diagnóstico. Entregar el bearer al agente por un canal seguro y conservar el identificador para revocarlo. Usar una terminal privada y evitar que la salida estándar acabe en registros. La base guarda la huella del bearer.

```powershell
python manage.py editorial_agent revoke <id-de-credencial>
```

La revocación se comprueba en la siguiente solicitud. Emitir otra credencial para el mismo principal conserva la propiedad de sus borradores y cada credencial se revoca por su propio ID. El panel usa una sesión humana. REST y MCP usan la misma clave bearer, con las mismas reglas de propiedad y revisión. Para el cliente MCP usa `https://www.blandskron.com/mcp`. [Adaptador MCP](../../blandskron/blog/editorial_mcp.py) · [API REST](../../blandskron/blog/editorial_api.py)

## Lectura pública y perfiles de autor

En **Perfiles públicos de autor**, el superadmin vincula la cuenta con un nombre y slug elegidos por su titular. Puede añadir una biografía y activar **Publicar perfil y firma** cuando tenga su consentimiento. El nombre aparece en los artículos y feeds y enlaza al archivo de publicaciones del autor. Al desactivar el perfil, el blog vuelve a usar la firma **Blandskron**.

**Explorar temas** aparece cuando una categoría o etiqueta reúne tres artículos públicos. El detalle recomienda hasta tres lecturas por etiquetas compartidas o categoría. Las páginas temáticas y los artículos relacionados excluyen publicaciones archivadas. Los filtros y URLs de artículos que ya existían siguen disponibles.

## Roles editoriales en Django

La migración `blog.0014` crea tres grupos. Como superadministrador, abre **Usuarios**, activa **Es staff** en la cuenta y añade el grupo editorial correspondiente. Quita el grupo para retirar su permiso. Las funciones se acumulan si asignas más de un grupo. Mantén los permisos de administración de cuentas reservados a quien deba gestionarlas.

| Grupo | Acceso en Artículos |
| --- | --- |
| **Editorial · Autor invitado** | Crea borradores a su nombre y edita sus artículos de origen humano mientras estén en borrador. Puede consultar su historial. |
| **Editorial · Revisor** | Consulta el historial, edita y aprueba borradores, incluidos los que llegaron por REST o MCP. La aprobación cierra la edición de la revisión y retira el acceso del agente. |
| **Editorial · Publicador** | Consulta la revisión vigente de artículos aprobados o publicados. Publica, programa, reprograma o cancela una revisión aprobada. |

El superadministrador conserva las tres funciones, la aprobación y publicación en una sola acción, el archivo y la restauración, el catálogo de medios privados y las claves de agentes. REST y MCP mantienen el alcance de los borradores propios del agente. [Pruebas](TESTS.md#cobertura-por-módulo)

## Revisión y publicación en el panel

1. Entra a la URL del panel como superadministrador y abre **Artículos**. Allí se listan los artículos publicados y los borradores. Busca por título, autor o agente propietario, o filtra por estado. Usa **Añadir artículo** para crear un borrador humano.
2. Abre el borrador y usa **Guardar borrador** para crear una revisión privada. **Vista previa privada** muestra la revisión guardada. El historial identifica a quien editó, aprobó o publicó y permite abrir la vista previa de revisiones anteriores.
3. Usa **Aprobar y publicar ahora** para resolver ambas acciones juntas. Para programar, pulsa **Aprobar revisión** y luego elige la fecha. La aprobación transfiere el borrador al flujo humano. Una edición posterior requiere aprobar la revisión nueva. La publicación valida el autor responsable, el Markdown y la disponibilidad del slug. Los bloques especiales de texto requieren incorporar su contenido al Markdown y vaciar el campo de bloques antes de aprobar. Retira también las imágenes privadas de la revisión de trabajo.
4. Para corregir un artículo público, guarda y aprueba otra revisión. Hasta publicarla, el sitio sigue mostrando la revisión pública anterior. La corrección se aplica en la misma URL.

La vista previa requiere una sesión editorial con acceso a esa revisión y desactiva la caché y la indexación. Las imágenes privadas se muestran únicamente al superadministrador. La API del agente conserva únicamente los permisos sobre sus borradores propios. [Permisos del agente](../../blandskron/blog/agent_access.py)

## Comparación de revisiones y medios privados

En el historial de **Artículos**, abre **Comparar revisiones** y elige dos versiones. La comparación muestra cambios en Markdown y en los metadatos del borrador. **Comparar con la revisión actual** abre el resultado desde la fila de una versión anterior.

En **Medios privados**, añade una imagen JPEG, PNG o WebP estática de hasta 5 MB y 4096 × 4096 píxeles. En el artículo, selecciona el medio en **Portada privada** y escribe su texto alternativo. Para añadir un bloque, copia el UUID del catálogo y usa el formato `[{"id":"diagrama","type":"image","assetId":"UUID-del-catálogo","textAlternative":"Descripción del diagrama"}]` en **Bloques especiales (JSON)**. La vista previa muestra la portada antes del Markdown y los bloques de imagen después, en el orden indicado en el borrador.

Guardar una revisión con medios privados transfiere la edición al panel. El superadministrador puede retirar las imágenes de la revisión de trabajo para aprobarla y seguir consultándolas en el historial. El respaldo de SQLite incluye el catálogo. [Contrato de datos](DATA_SCHEMA.md#almacenamiento-editorial-privado)

## Publicaciones programadas

En el panel, aprueba la revisión y elige la fecha y hora local de Santiago. La programación muestra el desplazamiento UTC; si el cambio de hora repite un horario, selecciona su primera o segunda ocurrencia. Si la hora se omite por el cambio estacional, elige otra. La cola guarda el instante en UTC. Mientras esté pendiente puedes reprogramarla, cancelarla o publicar ahora. Guardar una revisión nueva cancela la programación anterior.

Configura una ejecución por minuto del comando desde el planificador del entorno, con el mismo código, configuración y base que usa Django. En un entorno con Docker Compose, este comando ejecuta un lote desde la raíz del proyecto.

```sh
docker compose exec -T web python manage.py publish_due_articles
```

Si el entorno Django se ejecuta directamente, usa `python manage.py publish_due_articles` con el intérprete y el directorio de la aplicación. Gunicorn atiende solicitudes y la ejecución periódica corresponde al planificador del entorno. El comando procesa hasta 100 trabajos por lote de forma predeterminada. Usa `--limit` para ajustar el tamaño.

El comando vuelve a comprobar la revisión y el permiso de publicar de la persona que la programó. Si perdió el permiso, cancela el trabajo. Un error transitorio registrado se reintenta tras 1, 2, 4 y 8 minutos. Una transacción bloqueada queda pendiente para la siguiente ejecución. El lote informa cuántas publicaciones, reintentos, cancelaciones, fallos y omisiones hubo. Una programación fallida se puede volver a crear desde el panel después de revisar su mensaje. Repetir el comando conserva una sola publicación y una sola decisión por revisión.

## Archivo y restauración editorial

En el panel, abre **Artículos** y selecciona una publicación. **Archivar publicación** la retira del blog, devuelve `404` en su URL y cancela cualquier publicación programada pendiente. Puedes consultar las revisiones y previsualizarlas desde el panel. **Restaurar como borrador** copia la última versión publicada y deja privada la nueva revisión. Cuando esté lista, aprueba y publica desde el panel para recuperar la misma URL. La programación cancelada queda en el historial y puedes programar la revisión restaurada una vez aprobada.

En producción, verifica que el proxy y sus cachés dejen de servir el artículo, el listado, el sitemap y los feeds anteriores al archivo. Comprueba también que la URL vuelva a servir la revisión correcta tras publicar de nuevo. Si hay publicaciones archivadas, una versión anterior del código que ignore `withdrawn_at` podría volver a mostrarlas. Para revertir la aplicación en ese estado, usa una versión compatible con la retirada o mantén el sitio fuera de servicio durante la recuperación hasta verificar la visibilidad esperada. [Pruebas](TESTS.md#cobertura-por-módulo)

## Migración del almacenamiento editorial

Las migraciones `blog.0004` y `blog.0005` crean el almacenamiento privado y copian las revisiones históricas. Después de migrar, comparar el listado, sitemap y URLs de artículos conocidos con la línea base. Preparar una copia consistente de la base antes de una reversión. Volver hasta `0003` retira las tablas editoriales y, por tanto, sus borradores y revisiones. La migración de copia puede reaplicarse sobre `0004` conservando los snapshots ya registrados. [Datos y contratos](DATA_SCHEMA.md#almacenamiento-editorial-privado)

La migración `blog.0007` añade decisiones de aprobación y publicación, atribución de las ediciones humanas y resumen en la proyección pública. Una copia previa a una reversión conserva el registro editorial completo. [Migración del flujo](../../blandskron/blog/migrations/0007_editorial_workflow.py)

Las migraciones `blog.0008` y `blog.0009` añaden categorías y clasifican publicaciones históricas con etiquetas reconocidas. Si una publicación histórica carece de una coincidencia, conserva la categoría vacía. Para artículos del nuevo flujo, selecciona la categoría en **Artículos editoriales** y publica la revisión. El índice de cada artículo se genera a partir del Markdown. [Migración de categorías](../../blandskron/blog/migrations/0009_seed_categories.py)

La migración `blog.0010` crea la cola de publicación con un trabajo pendiente como máximo por artículo. Incluye la tabla en el respaldo antes de revertirla. [Migración de programación](../../blandskron/blog/migrations/0010_publication_jobs.py)

La migración `blog.0016` permite claves API sin caducidad. Para revertirla, revoca y elimina antes las claves sin vencimiento, porque la columna vuelve a ser obligatoria.

La migración `blog.0011` incorpora los artículos históricos con URL válida al panel unificado. Conserva los IDs y slugs públicos y registra la versión pública actual en el historial cuando difiere del snapshot anterior. Revertir la migración conserva los historiales creados. [Migración de unificación](../../blandskron/blog/migrations/0011_unify_editorial_admin.py)

## Restauración y reversión editorial

1. Identifica la revisión de la aplicación, la migración aplicada, la base activa y el último punto de recuperación. Antes de un cambio, verifica que puedes arrancar la versión anterior y protege una copia consistente junto con su fecha UTC, configuración de referencia y ubicación de medios, cuando existan.
2. Si necesitas revertir, pausa el ejecutor de publicaciones y las escrituras editoriales antes de cambiar de base o versión. Conserva la base del incidente. Para SQLite, genera la copia con la API de respaldo, como `sqlite3.Connection.backup()`, y restáurala en un archivo nuevo. Valida `PRAGMA integrity_check` y `PRAGMA foreign_key_check` antes de apuntar Django a la copia. [API de respaldo de SQLite](https://sqlite.org/backup.html) · [API de Python](https://docs.python.org/3.13/library/sqlite3.html#sqlite3.Connection.backup)
3. Para un rollback de aplicación con esquema compatible, arranca la imagen o versión anterior sobre una copia con el esquema vigente. Comprueba las migraciones, las URLs históricas, el artículo publicado y el estado de revisiones, decisiones y trabajos. Si necesitas revertir también el esquema, ensaya primero en un clon. Bajar de `blog.0010` a `blog.0009` elimina la cola de publicaciones. Reaplicar la migración crea una cola vacía. Para recuperar sus trabajos, vuelve a una copia compatible que ya los contenga.
4. Compara los cambios posteriores al punto restaurado, incluidas publicaciones y revocaciones de claves. Verifica las revocaciones antes de reabrir MCP o REST y revisa las fechas y autorizaciones de los trabajos pendientes antes de reactivar el ejecutor. Evita aplicar automáticamente trabajos vencidos hasta completar esa conciliación.
5. Valida por HTTPS panel, rutas históricas, listado, búsqueda, sitemap, feeds y acceso a borradores desde los clientes acordados. Registra el tiempo desde el inicio de la recuperación hasta el servicio verificado y qué escrituras posteriores al respaldo requieren recuperación manual. Conserva una ruta de regreso a la versión candidata y la autorización del responsable.

El ensayo local usa datos sintéticos y TLS directo en Gunicorn. [Ensayo editorial local](TESTS.md#ensayo-editorial-local)
