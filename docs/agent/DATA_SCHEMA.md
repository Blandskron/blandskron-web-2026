# Datos y contratos

## Entidades

| Entidad | Datos y comportamiento |
| --- | --- |
| `landing.ContactMessage` | Nombre, correo, mensaje y fecha. El formulario existente valida consentimiento y guarda antes de intentar los envíos SMTP. |
| `blog.Tag` | Nombre y slug únicos. El slug se genera cuando falta. |
| `blog.Category` | Nombre y slug únicos. Se administra en Django. Cada publicación puede asociarse a una categoría. |
| `blog.Post` | Proyección pública. Conserva título, slug único, contenido Markdown, autor, fechas y etiquetas. La lista admite `q`, `category`, `tag` y `page`. |
| Proyectos | El registro versionado en Python contiene slugs, estado, tecnologías y enlaces. La portada y las fichas lo consumen sin una tabla de base de datos. [Registro](../../blandskron/landing/portfolio.py) |

Las migraciones nuevas deben preservar los datos existentes. Para corregir modelos, añade una migración y verifica su aplicación y reversión en una base de prueba. [Migración landing](../../blandskron/landing/migrations/0001_initial.py) · [Migración blog](../../blandskron/blog/migrations/0001_initial.py)

## Almacenamiento editorial privado

Los servicios de borrador guardan `EditorialArticle` y sus `ArticleRevision` en tablas privadas. Cada artículo editorial tiene un UUID estable, un principal propietario, un autor responsable y el número de revisión de trabajo. Las revisiones guardan el Markdown y los metadatos del contrato con versión, actor y fecha. Una edición efectiva añade una revisión. `DraftMutation` registra durante la ventana de idempotencia de 24 horas la huella de la solicitud y el resultado. El estado, la propiedad y la revisión esperada se verifican antes de escribir. [Servicios](../../blandskron/blog/drafts.py) · [Contrato de staging](../editorial/CONTRATO-STAGING.md)

El listado, la búsqueda, el detalle y el sitemap leen `Post`. Un slug propuesto en un borrador sigue privado aunque coincida con uno público. La migración `0005` copia una revisión inicial de cada `Post` existente y enlaza su proyección original. Preserva sus IDs, slugs, etiquetas y fechas. Identifica los registros históricos sin slug válido y registra su revisión sin marcarla como publicada. Los artículos históricos se siguen administrando desde **Artículos**. [Migración de datos](../../blandskron/blog/migrations/0005_snapshot_legacy_posts.py)

En **Artículos editoriales**, solo el superadministrador puede editar, aprobar, programar y publicar. Cada `EditorialDecision` identifica actor, acción, revisión y fecha. Una publicación copia título, resumen, Markdown, autor y etiquetas al `Post` público dentro de la misma transacción. Si el artículo ya tiene un `Post`, la publicación actualiza esa proyección conservando su ID y slug. Hasta entonces, la proyección sigue sirviendo la revisión pública anterior. [Flujo humano](../../blandskron/blog/editorial_workflow.py)

`PublicationJob` vincula el artículo y su revisión aprobada con el superadministrador que programó la publicación. Registra el instante de publicación previsto en UTC, el próximo intento, el número de intentos, el estado y el motivo de fallo o cancelación. La base permite un solo trabajo pendiente por artículo. La publicación, su decisión y el cierre del trabajo se confirman en una misma transacción. [Procesamiento de la cola](../../blandskron/blog/editorial_schedule.py) · [Operación](RUNBOOK.md#publicaciones-programadas)

## Rutas existentes

| Rutas | Contrato |
| --- | --- |
| `GET /` y `POST /` | Portada y formulario. La vista valida la entrada, persiste el mensaje y luego intenta el acuse y la notificación interna. |
| `/proyectos/<slug>/`, `/capacidades/<slug>` | Ficha de proyecto o capacidad. Responden con 404 si el slug es desconocido. |
| `/blog/`, `/blog/<slug>/` | El listado busca en título, resumen y Markdown, combina filtros por categoría y etiqueta y pagina ocho artículos. El detalle conserva sus slugs y genera el índice desde sus encabezados Markdown. |
| `/blog/rss.xml`, `/blog/atom.xml` | Feeds con enlaces canónicos, identificadores estables y extractos de hasta 20 publicaciones recientes. El sitemap registra `lastmod` a partir de la proyección pública. |
| `/terminos-y-condiciones`, `/politica-de-privacidad`, `/politica-de-cookies`, `/accesibilidad` | Páginas legales canónicas. |
| `/privacidad/` | Ruta histórica que redirige permanentemente a `/politica-de-privacidad`. |
| `/robots.txt`, `/sitemap.xml`, `/llm.txt`, `/humans.txt`, `/.well-known/security.txt` | Índices y archivos públicos legibles por máquinas. |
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

`templates/landing/base.html` se conserva como compatibilidad para templates antiguos; el layout activo es `templates/base.html`.

## Contrato previsto para credenciales

El catálogo del ciclo 5 tendrá listado paginado, filtros, selección destacada en portada y gestión en Django admin. Cada registro guarda nombre, categoría, emisor, emisión, expiración opcional, identificador, URL de verificación, insignia, estado editorial y respaldo opcional. El respaldo requiere acceso restringido y queda fuera de los estáticos públicos. La publicación de identificadores completos depende de autorización y revisión. [Roadmap](../BLANDSKRON-2027.md#roadmap-de-modernización)
