# Pruebas y validación

Desde `blandskron/`, ejecuta `python manage.py check`. Para cualquier entrega, verifica los enlaces Markdown y revisa el diff. Si el cambio afecta código, corre la suite con el runner de Django.

```powershell
python manage.py test
```

Desde la raíz también funciona `docker compose run --rm --no-deps --entrypoint python web manage.py test`. Las pruebas usan SQLite temporal y SMTP simulado. El 6 de diciembre de 2026 pasaron las 114 pruebas y `manage.py check`.

## Cobertura por módulo

| Módulo | Qué verifica |
| --- | --- |
| `landing.tests`, `landing.test_integration` | Portada, entrada, contacto (guardado aunque falle SMTP), fichas, páginas legales, archivos públicos, política del navegador con HTTPS y páginas de error. |
| `landing.test_credentials` | Catálogo `/credenciales/`, filtros, paginación, permisos de descarga del PDF y `sync_credentials`; una sincronización sin `--replace` conserva los respaldos cuyo PDF ya no está en disco. |
| `blog.tests`, `blog.test_integration` | Listado, detalle, búsqueda, etiquetas, Markdown saneado, enlaces, recursos del artículo y registros no enrutables en el sitemap. |
| `blog.test_public_discovery` | Relacionados, umbral de tres artículos por tema, exclusión de archivados y paginación de temas y autores. |
| `blog.test_public_seo` | Canónicas, indexación, JSON-LD, sitemap y feeds leyendo solo la proyección pública y respetando los perfiles de autor. |
| `blog.test_agent_access`, `blog.test_drafts` | Credenciales revocables con vigencia de hasta 30 días o sin caducidad, permisos por recurso, borradores, revisiones e idempotencia. |
| `blog.test_editorial_api`, `blog.test_editorial_mcp` | REST v1 y MCP con la misma clave, límites del agente y recorrido agente → aprobación → publicación programada sin duplicados. |
| `blog.test_editorial_workflow` | Panel: roles delegados, aprobación, agenda, archivo y restauración, comparación de revisiones y medios privados. |

## Validación según el tipo de cambio

| Tipo de cambio | Validación adicional |
| --- | --- |
| Modelos o migraciones | `python manage.py makemigrations --check --dry-run` y `python manage.py migrate --check`. Aplicar migraciones en una base de prueba y ensayar la reversión cuando proceda. |
| CSS, JS o recursos | `python manage.py collectstatic --noinput` y comprobación visual con el servidor local. |
| Diseño, componentes o entrada | Comparación en navegador según la [skill del sistema de diseño](../../.agents/skills/blandskron-design-system/SKILL.md). |
| Accesibilidad | Salto al contenido, orden de Tab, menú con Escape, reflow a 320 px y zoom al 200 %, contraste de los pares de color afectados y movimiento reducido. [Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) · [Contraste mínimo](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) |
| Configuración de lanzamiento | `python manage.py check --deploy` con configuración representativa y debug desactivado. |
| Credenciales | Respaldar la base con `sqlite3.Connection.backup()`, sincronizar y comprobar `PRAGMA integrity_check`, `PRAGMA foreign_key_check` y los totales del catálogo. |

Registra el resultado o su bloqueo y conserva las pruebas existentes.

## Ensayo editorial local

Con una base y una credencial sintéticas, prueba por HTTPS la emisión desde el panel, la creación y edición por MCP, la lectura por REST, la privacidad de la vista previa y de las salidas públicas, la programación y la revocación. Toma una copia consistente con un borrador privado, una publicación y un trabajo futuro, introduce un cambio de control después de la copia y restaura en otra base. Compara IDs, revisiones, decisiones, revocaciones y estado de la cola. Verifica una versión anterior sobre el mismo esquema y ensaya la reversión de la migración en un clon separado. [Restauración y reversión](RUNBOOK.md#restauración-y-reversión-editorial)
