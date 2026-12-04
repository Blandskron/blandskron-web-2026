# Datos y contratos

## Entidades

| Entidad | Datos y comportamiento |
| --- | --- |
| `landing.ContactMessage` | Nombre, correo, mensaje y fecha. El formulario existente valida consentimiento y guarda antes de intentar los envíos SMTP. |
| `blog.Tag` | Nombre y slug únicos. El slug se genera cuando falta. |
| `blog.Post` | Título, slug único, contenido Markdown, autor, fechas y etiquetas opcionales. La lista admite `q` y `tag`. |
| Proyectos | El registro versionado en Python contiene slugs, estado, tecnologías y enlaces. La portada y las fichas lo consumen sin una tabla de base de datos. [Registro](../../blandskron/landing/portfolio.py) |

Las migraciones nuevas deben preservar los datos existentes. Para corregir modelos, añade una migración y verifica su aplicación y reversión en una base de prueba. [Migración landing](../../blandskron/landing/migrations/0001_initial.py) · [Migración blog](../../blandskron/blog/migrations/0001_initial.py)

## Rutas existentes

| Rutas | Contrato |
| --- | --- |
| `GET /` y `POST /` | Portada y formulario. La vista valida la entrada, persiste el mensaje y luego intenta el acuse y la notificación interna. |
| `/proyectos/<slug>/`, `/capacidades/<slug>` | Ficha de proyecto o capacidad. Responden con 404 si el slug es desconocido. |
| `/blog/`, `/blog/<slug>/` | Listado, búsqueda, etiquetas y detalle editorial. |
| `/terminos-y-condiciones`, `/politica-de-privacidad`, `/politica-de-cookies`, `/accesibilidad` | Páginas legales canónicas. |
| `/privacidad/` | Ruta histórica que redirige permanentemente a `/politica-de-privacidad`. |
| `/robots.txt`, `/sitemap.xml`, `/llm.txt`, `/humans.txt`, `/.well-known/security.txt` | Índices y archivos públicos legibles por máquinas. |
| `/blandskron-panel/`, `/mantenimiento/`, `/offline/` | Administración y pantallas operativas. |

Fuente de verdad. [Rutas del sitio](../../blandskron/blandskron/urls.py) · [Landing](../../blandskron/landing/urls.py) · [Blog](../../blandskron/blog/urls.py)

## Contrato previsto para credenciales

El catálogo del ciclo 5 tendrá listado paginado, filtros, selección destacada en portada y gestión en Django admin. Cada registro guarda nombre, categoría, emisor, emisión, expiración opcional, identificador, URL de verificación, insignia, estado editorial y respaldo opcional. El respaldo requiere acceso restringido y queda fuera de los estáticos públicos. La publicación de identificadores completos depende de autorización y revisión. [Roadmap](../BLANDSKRON-2027.md#roadmap-de-modernización)
