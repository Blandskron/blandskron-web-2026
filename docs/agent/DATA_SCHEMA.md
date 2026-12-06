# Datos y contratos

## Entidades

| Entidad | Datos y comportamiento |
| --- | --- |
| `landing.ContactMessage` | Nombre, correo, mensaje y fecha. El formulario existente valida consentimiento y guarda antes de intentar los envíos SMTP. |
| `landing.Credential` | Credenciales profesionales con publicación, vigencia y respaldo privado. [Migración](../../blandskron/landing/migrations/0002_credential.py) |
| `blog.Tag` | Nombre y slug únicos. El slug se genera cuando falta. |
| `blog.Category` | Nombre y slug únicos. Se administra en Django. Cada publicación puede asociarse a una categoría. |
| `blog.AuthorProfile` | Perfil público voluntario. Vincula una cuenta con nombre, slug y biografía elegidos para publicar. El estado inicial es privado. [Migración](../../blandskron/blog/migrations/0015_public_author_profile.py) |
| `blog.Post` | Proyección del blog. Conserva título, slug único, contenido Markdown, autor, fechas y etiquetas. `withdrawn_at` registra cuándo se retiró de la web. La lista admite `q`, `category`, `tag` y `page`. |
| Proyectos | El registro versionado en Python contiene slugs, estado, tecnologías y enlaces. La portada y las fichas lo consumen sin una tabla de base de datos. [Registro](../../blandskron/landing/portfolio.py) |

Las migraciones nuevas deben preservar los datos existentes. Para corregir modelos, añade una migración y verifica su aplicación y reversión en una base de prueba. [Migración landing](../../blandskron/landing/migrations/0001_initial.py) · [Migración blog](../../blandskron/blog/migrations/0001_initial.py)

## Almacenamiento editorial privado

`EditorialAgentCredential` guarda la huella SHA-256 de la API key, la audiencia, la fecha de emisión, el vencimiento y la revocación. Un vencimiento vacío significa que la clave no caduca y sirve hasta que se revoca. [Migración](../../blandskron/blog/migrations/0016_credential_optional_expiry.py)

Los servicios de borrador guardan `EditorialArticle` y sus `ArticleRevision` en tablas privadas. Cada artículo editorial tiene un UUID estable, un principal propietario, un autor responsable y el número de revisión de trabajo. Las revisiones guardan el Markdown y los metadatos del contrato con versión, actor y fecha. Una edición efectiva añade una revisión. `DraftMutation` registra durante la ventana de idempotencia de 24 horas la huella de la solicitud y el resultado. El estado, la propiedad y la revisión esperada se verifican antes de escribir. [Servicios](../../blandskron/blog/drafts.py) · [API REST](../../blandskron/blog/editorial_api.py) · [Esquema JSON](../../blandskron/blog/schemas/drafts.v1.schema.json)

El listado, la búsqueda, el detalle y el sitemap leen `Post`. Un slug propuesto en un borrador sigue privado aunque coincida con uno público. La migración `0005` copia una revisión inicial de cada `Post` existente y enlaza su proyección original. Preserva sus IDs, slugs, etiquetas y fechas. Identifica los registros históricos sin slug válido y registra su revisión sin marcarla como publicada. Los artículos históricos se siguen administrando desde **Artículos**. [Migración de datos](../../blandskron/blog/migrations/0005_snapshot_legacy_posts.py)

En **Artículos**, los grupos de Django delegan la autoría, la revisión y la publicación a cuentas staff activas. El panel y el motor editorial comprueban ambos el permiso y el alcance sobre el artículo. La primera revisión distingue el origen humano o de agente aunque posteriormente cambie `owner_principal`. Cada `EditorialDecision` identifica actor, acción, revisión y fecha. Una publicación copia título, resumen, Markdown, autor y etiquetas al `Post` dentro de la misma transacción. Si el artículo ya tiene un `Post`, lo actualiza conservando su ID y slug. La revisión anterior sigue visible mientras su proyección esté activa. [Roles editoriales](RUNBOOK.md#roles-editoriales-en-django) · [Flujo humano](../../blandskron/blog/editorial_workflow.py)

Archivar asigna `withdrawn_at`, conserva el slug reservado y cancela los trabajos pendientes en la misma transacción. Listado, búsqueda, detalle, sitemap y feeds excluyen estas proyecciones. Restaurar copia la última revisión publicada a una revisión nueva y privada, conserva las ediciones intermedias en el historial y deja `withdrawn_at` hasta que el superadministrador apruebe y publique de nuevo. [Migración](../../blandskron/blog/migrations/0012_editorial_archive.py)

`PublicationJob` vincula el artículo y su revisión aprobada con la cuenta que programó la publicación. Registra el instante de publicación previsto en UTC, el próximo intento, el número de intentos, el estado y el motivo de fallo o cancelación. La base permite un solo trabajo pendiente por artículo. La publicación, su decisión y el cierre del trabajo se confirman en una misma transacción. [Procesamiento de la cola](../../blandskron/blog/editorial_schedule.py) · [Operación](RUNBOOK.md#publicaciones-programadas)

`MediaAsset` guarda un UUID, nombre, dimensiones, fecha, superadministrador que cargó el medio y su WebP normalizado dentro de SQLite. El panel sirve los bytes con sesión de superadministrador y `private, no-store`. El archivo original y sus metadatos se descartan tras la conversión. Los IDs de `hero` y los bloques de imagen viven en las revisiones privadas. Al adjuntar un medio se retira la propiedad del agente en la misma transacción. REST y MCP rechazan referencias a medios privados y la aprobación exige una revisión sin ellos. Las imágenes y sus IDs perduran para las vistas previas históricas. [Migración](../../blandskron/blog/migrations/0013_editorial_media.py) · [Operación](RUNBOOK.md#comparación-de-revisiones-y-medios-privados)

## Rutas existentes

El blog ofrece `/blog/temas/categoria/<slug>/` y `/blog/temas/etiqueta/<slug>/` desde tres artículos públicos por tema. `/blog/autores/<slug>/` requiere un perfil activado y al menos un artículo público. Las tres rutas se paginan. El sitemap aplica las mismas condiciones. La firma del artículo y los feeds usan el nombre consentido o la firma editorial Blandskron. [Operación de perfiles](RUNBOOK.md#lectura-pública-y-perfiles-de-autor)

| Rutas | Contrato |
| --- | --- |
| `GET /` y `POST /` | Portada y formulario. La vista valida la entrada, persiste el mensaje y luego intenta el acuse y la notificación interna. |
| `/proyectos/<slug>/`, `/capacidades/<slug>` | Ficha de proyecto o capacidad. Responden con 404 si el slug es desconocido. |
| `/blog/`, `/blog/<slug>/` | El listado busca en título, resumen y Markdown, combina filtros por categoría y etiqueta y pagina ocho artículos. El detalle conserva sus slugs y genera el índice desde sus encabezados Markdown. |
| `/blog/rss.xml`, `/blog/atom.xml` | Feeds con enlaces canónicos, identificadores estables y extractos de hasta 20 publicaciones recientes. El sitemap registra `lastmod` a partir de la proyección pública. |
| `/credenciales/` | Catálogo público de credenciales con filtros y paginación. |
| `/terminos-y-condiciones`, `/politica-de-privacidad`, `/politica-de-cookies`, `/accesibilidad` | Páginas legales canónicas. |
| `/privacidad/` | Ruta histórica que redirige permanentemente a `/politica-de-privacidad`. |
| `/robots.txt`, `/sitemap.xml`, `/llm.txt`, `/llms.txt`, `/humans.txt`, `/.well-known/security.txt` | Índices y archivos públicos legibles por máquinas. |
| `/.well-known/blandskron-editorial.json`, `/editorial/draft.schema.json` | Manifiesto editorial público y esquema JSON del borrador. |
| `/api/editorial/v1/`, `/mcp` | API REST y endpoint MCP del agente editorial. Requieren clave bearer y la bandera del entorno. El contrato del borrador es el [esquema JSON](../../blandskron/blog/schemas/drafts.v1.schema.json), servido en `/editorial/draft.schema.json`. |
| `/blandskron-panel/`, `/mantenimiento/`, `/offline/` | Administración y pantallas operativas. |

Fuente de verdad. [Rutas del sitio](../../blandskron/blandskron/urls.py) · [Landing](../../blandskron/landing/urls.py) · [Blog](../../blandskron/blog/urls.py)

Los enlaces web externos abren una pestaña nueva con `noopener noreferrer`. Enlaces a Blandskron con o sin `www`, al host actual, rutas relativas y anclas abren en la misma pestaña. Los enlaces de correo y teléfono conservan su comportamiento nativo.

## Organización de templates

- `templates/base.html`: layout global.
- `templates/partials/`: head y scripts compartidos.
- `templates/landing/`: landing, legales, capacidades y partials visuales.
- `templates/blog/`: listado y detalle editorial.
- `templates/errors/`: respuestas 403, 404, 500 y 503.
- `templates/errors/offline.html`: pantalla independiente para pérdida de conexión.

El layout activo es `templates/base.html`. Ningún template extiende `templates/landing/base.html`.

## Catálogo de credenciales

`landing.Credential` guarda nombre, categoría, emisor, fecha de emisión, vencimiento opcional, identificador privado, URL pública de verificación, tipo de enlace (`verification_kind`), imagen de vista previa (`preview_filename` en `static/certificados/vistas/`), estado editorial y selección destacada. El catálogo `/credenciales/` muestra registros publicados cuya emisión ya ocurrió, agrupados por plataforma con búsqueda por nombre o emisor, filtros por plataforma (`emisor`), categoría y vigencia, y ocho resultados por página. La fecha de vencimiento se incluye en el período vigente y se evalúa en el horario del sitio. [Modelo](../../blandskron/landing/models.py) · [Migración](../../blandskron/landing/migrations/0003_credential_preview_filename_and_more.py) · [Vista pública](../../blandskron/landing/views.py)

El respaldo PDF opcional se guarda en la base y se descarga como adjunto desde el panel con permiso de ver o editar la credencial. El identificador y el respaldo quedan fuera del catálogo, la búsqueda pública y el sitemap. Para publicar se requiere una URL HTTPS pública autorizada o un respaldo privado. La selección de portada aplica el mismo filtro de publicación y muestra hasta tres registros. [Panel](../../blandskron/landing/admin.py) · [Catálogo base](../../blandskron/landing/credentials_catalog.py)
