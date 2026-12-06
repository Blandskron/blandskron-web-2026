# Pruebas y validación

Desde `blandskron/`, ejecuta `python manage.py check`. Para cualquier entrega, verifica los enlaces Markdown y revisa el diff. Si el cambio afecta código, corre la suite con el runner Django.

```powershell
python manage.py test
```

También se puede ejecutar desde la raíz con `docker compose run --rm --no-deps --entrypoint python web manage.py test`. Las pruebas de `landing` y `blog` cubren modelos, vistas, enlaces y flujos HTTP con SQLite temporal y SMTP simulado.

El SEO del blog se verifica con `python manage.py test blog.test_public_seo`. La prueba analiza XML y JSON-LD, verifica canónicas y directivas de indexación y comprueba que el sitemap, los feeds y los metadatos usen la proyección pública. La validación externa con el dominio, Search Console y la revisión de accesibilidad se ejecutan en staging.

| Tipo de cambio | Validación adicional |
| --- | --- |
| Modelos o migraciones | `python manage.py makemigrations --check --dry-run` y `python manage.py migrate --check` según el estado esperado. Aplicar migraciones en una base de prueba y ensayar reversión cuando proceda. |
| CSS, JS o recursos | `python manage.py collectstatic --noinput` y comprobación visual con el servidor local. |
| Diseño, componentes o entrada | Comparación con el oscuro de referencia, prueba del separador original y checklist visual/funcional del [roadmap](../ROADMAP.md). |
| Configuración de lanzamiento | `python manage.py check --deploy` con configuración representativa. Distinguir resultados locales de staging o producción. |

Registra el resultado o su bloqueo y conserva las pruebas existentes.

## Archivo y restauración editorial

`python manage.py test blog.test_editorial_workflow` cubre el archivo desde el panel, la retirada del detalle, búsqueda, sitemap y feeds, y la cancelación de la programación. Comprueba que restaurar crea una revisión privada a partir de la última publicación, que el agente no puede leerla ni editarla, y que solo el superadministrador puede operar mediante formularios con CSRF. La republicación requiere nueva aprobación y conserva el ID, el slug y la fecha original. Ejecutar con SQLite temporal de Docker y verificar por separado el comportamiento del proxy y la caché de staging. [Operación](RUNBOOK.md#archivo-y-restauración-editorial)

## Comparación de revisiones y medios privados

Las pruebas de `blog.test_editorial_workflow` verifican la comparación de revisiones del mismo artículo, el escape de HTML, los permisos del panel, la carga con CSRF, el rechazo de archivos inválidos, la eliminación de metadatos, la orientación de la imagen, la vista previa histórica y el rechazo de publicación con medios privados. `blog.test_editorial_mcp` y las pruebas REST verifican que el agente pueda usar sus borradores de texto y pierda acceso al artículo cuando un superadministrador adjunta un medio privado. [Operación](RUNBOOK.md#comparación-de-revisiones-y-medios-privados)

Validación local del 6 de diciembre de 2026 con SQLite desechable en Docker. Chrome 158 revisó la comparación y la vista previa a 320 y 1440 px en claro y oscuro. Se comprobó el recorrido con Tab entre los selectores, la carga de la imagen, el texto alternativo y el ajuste al ancho. La referencia del panel fue su hoja de estilos previa, incluida la marca, los botones y el foco.

## Carga de credenciales de CertiProf, Coursera y Platzi

Se validó la migración `landing.0003` (`preview_filename` y `verification_kind`) junto con la carga de los 24 certificados con vista previa `.webp` en `blandskron/static/certificados/vistas/` mediante `python manage.py sync_credentials --replace` sobre la base local configurada por `DJANGO_DB_PATH` (previo respaldo con `sqlite3.Connection.backup()`).

- **CertiProf (5 certificaciones):** vistas `.webp` asociadas, fechas de emisión y vencimiento extraídas de los certificados y enlace provisional a [LinkedIn](https://www.linkedin.com/in/blandskron/) (`verification_kind="linkedin"`).
- **Coursera (13 cursos):** vistas `.webp` asociadas, fechas de emisión y enlaces individuales `https://coursera.org/verify/...` extraídos de cada diploma (`verification_kind="certificate"`).
- **Platzi (6 rutas/cursos/acreditación):** vistas `.webp` asociadas, fechas de aprobación y enlace al perfil público [Platzi](https://platzi.com/p/Blandskron/) (`verification_kind="issuer_profile"`).

Los cinco registros anteriores de Platzi y Alura Latam se reemplazaron por este catálogo de 24 entradas, dejando una credencial destacada por plataforma en portada (`featured=True`) y filtros por plataforma (`CertiProf`, `Coursera`, `Platzi`), categoría, vigencia y búsqueda en `/credenciales/`.

## Ampliación del catálogo de credenciales

El 6 de diciembre de 2026 se incorporaron 27 certificados desde `blandskron/static/certificados/` sobre la base nativa configurada por `DJANGO_DB_PATH`. Antes se tomó un respaldo con `sqlite3.Connection.backup()` en `env/native/db_blandskron.backup-2026-12-06-pre-credenciales.sqlite3`, que pasó `integrity_check`.

- **CertiProf (4):** AgentOps (AOPC), AI Governance (AIGPC), AI Sales (AISPC) y Scrum Advanced (SAPC), con fechas de emisión y vencimiento tomadas de cada certificado y validación provisional por LinkedIn.
- **Platzi (23):** escuelas, rutas y programas con fecha de aprobación tomada de cada diploma y enlace al perfil público. Basic English A1, A2 y English for Specific Purposes se registraron como acreditación, igual que Advanced English C1. El archivo `plattzi-data-analyst.pdf` se renombró a `platzi-data-analyst` para que coincidiera con su vista.

Cada PDF se convirtió a WebP de 1150 px de ancho con calidad 85 (entre 29 y 55 KB). `python manage.py sync_credentials --attach-pdf`, sin `--replace`, informó 27 creadas, 24 actualizadas y 0 eliminadas. La comparación con la base previa confirmó que las 24 credenciales anteriores conservaron sus datos y respaldos, que los 27 respaldos nuevos son idénticos byte a byte a sus PDF y que `integrity_check` y `foreign_key_check` no reportaron errores. El catálogo quedó con 51 credenciales publicadas (9 CertiProf, 13 Coursera y 29 Platzi), una destacada por plataforma y siete páginas en `/credenciales/`.

`landing.test_credentials` calcula los totales a partir del catálogo y verifica que una sincronización sin `--replace` conserve el respaldo de un registro cuyo PDF ya no está en disco. Pasaron `python manage.py check` y las 114 pruebas.

## Lectura pública del blog

`blog.test_public_discovery` verifica el orden de recomendaciones, el umbral de tres artículos públicos, la exclusión de archivados y la paginación de páginas temáticas. `blog.test_public_seo` comprueba que artículos, JSON-LD, feeds y sitemap respeten la publicación voluntaria de perfiles. [Operación](RUNBOOK.md#lectura-pública-y-perfiles-de-autor)

Pasaron 111 pruebas en Docker. Chrome 158 comparó el blog y el artículo de referencia con los listados y enlaces nuevos, en claro y oscuro a 320 y 1440 px. Las 16 comprobaciones de navegación y tipografía se realizaron con artículos sintéticos.

## Roles editoriales en Django

`blog.test_editorial_workflow` comprueba el alcance del autor invitado, la edición y aprobación por el revisor, la publicación manual y programada por el publicador y la cancelación de trabajos cuando se revoca ese rol. Las pruebas de REST y MCP verifican los límites de la credencial del agente. Los flujos del superadministrador siguen en la misma suite. [Operación](RUNBOOK.md#roles-editoriales-en-django)

Chrome 158 comprobó en Docker los controles de autor invitado, revisor, publicador y superadministrador en claro y oscuro, a 390 y 1440 px. La referencia fue la imagen Docker anterior de la comparación de revisiones y los medios privados, con los mismos artículos sintéticos. Los estilos calculados de los botones coincidieron con la referencia.

## Accesibilidad y rendimiento del blog

Las regresiones de Django cubren el enlace de salto, los nombres accesibles de las tarjetas, el foco de los bloques desplazables, la carga diferida de imágenes y la consulta de extractos con el cuerpo completo diferido. La prueba de SEO cubre las URLs públicas y comprueba que las salidas estructuradas lean la proyección pública.

Para una comparación en navegador, usar la misma base sintética en ambas imágenes. Incluir un artículo con texto, código y tabla anchos, otro artículo con fórmula y un listado paginado. Con caché desactivada, comprobar el alcance y foco del enlace de salto, el índice de contenidos, el teclado en bloques desplazables y el ajuste a 320, 390, 768 y 1440 CSS px. Comparar posición y tamaño de encabezados y tarjetas antes y después a 1440 px. Revisar solicitudes de KaTeX en cada artículo y verificar que el contenido siga legible con JavaScript deshabilitado. [Criterio de reflow WCAG](https://www.w3.org/WAI/WCAG22/Understanding/reflow)

El 5 de diciembre de 2026 pasaron 88 pruebas en Docker, `manage.py check` y `collectstatic`. En Chrome 158, con el blog servido por dos contenedores, el listado y el detalle ajustaron a los cuatro anchos y los elementos comparados conservaron su geometría a 1440 px. Se verificaron el destino del enlace de salto, los nombres de enlaces en el árbol de accesibilidad, el salto al encabezado desde el índice y el desplazamiento del código con teclado. El listado quedó disponible con JavaScript deshabilitado. El artículo de texto y código generó cero solicitudes de KaTeX y el artículo con fórmula produjo MathML.

Quedan la revisión con lector de pantalla y Safari, la auditoría de contraste y textos alternativos sobre el corpus publicado y la medición de LCP, INP y CLS en el entorno de lanzamiento. Los conteos locales de solicitudes sirven para comparar la carga de recursos con el mismo documento.

## Accesibilidad responsive de la web pública

En Chrome sobre Docker se recorren portada, ficha de proyecto, blog, artículo, catálogo y privacidad en ambos temas a 320 px y al 200 % de zoom de página de Chrome. Se verifica la región principal, el salto al contenido, el orden de Tab, el menú con Escape, el foco del anclaje Formación, la ausencia de desborde y el acceso mediante puntero a los enlaces del pie y los controles de contacto junto a WhatsApp. La revisión de contraste cubre los pares de color afectados por el ciclo. [Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) · [Contraste mínimo](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)

El ciclo 6 completó 24 combinaciones de página, tema y tamaño. También verificó 78 posiciones de enlaces y controles, incluidos los dos temas a 1440 px con WhatsApp en el margen. El contraste mínimo observado fue 4,53:1 para el texto medido, 4,14:1 para el icono de WhatsApp y 6,42:1 para el anillo de foco sobre el fondo de página. Pasaron 99 pruebas de Django, `manage.py check` y `collectstatic`.

La revalidación del botón flotante de WhatsApp cubrió 90 posiciones de enlaces y controles en ambos temas a 320 px, con zoom de página al 200 % y a 1440 px. Se comprobó que el menú abierto conserva espacio para el botón y que el pulso se desactiva con movimiento reducido.

## Carrusel de métricas y latido de WhatsApp

Chrome 158 sobre Docker comprobó los cinco valores, la continuidad entre ciclos, la pausa con teclado y la repetición del latido. Se cubrieron ambos temas a 320, 390, 768, 1024 y 1440 px. La imagen Docker previa a la corrección sirvió de referencia para comparar tipografía, color y dimensiones del botón. El movimiento reducido conserva las métricas en cuadrícula y desactiva las dos animaciones. Pasaron 108 pruebas de Django, `manage.py check` y `collectstatic`.

## SEO, CSP y rendimiento de la web pública

En Docker se comprobaron las 21 URL únicas del sitemap contra la canónica de la página servida, un alias histórico, búsquedas con `noindex`, la pantalla sin conexión y las cabeceras CSP, `nosniff` y `DENY`. En Chrome, un ejemplo matemático de prueba cargó KaTeX 0.19.1 y sus fuentes sin infracciones CSP. También funcionó el botón de reintento de la pantalla sin conexión. Pasaron 100 pruebas de Django.

Chrome midió 20 cargas frías por versión, con caché desactivada y solicitudes de analítica bloqueadas. Los perfiles fueron 390 px en oscuro y 1440 px en claro. Las medianas de tres cargas por ruta principal fueron las siguientes.

| Página y ancho | LCP antes → después | Transferencia antes → después |
| --- | --- | --- |
| Portada, 390 px | 7,30 → 7,78 s | 986 → 967 KiB |
| Portada, 1440 px | 7,60 → 7,64 s | 2210 → 2104 KiB |
| Blog, 390 px | 0,46 → 0,40 s | 147 → 147 KiB |
| Blog, 1440 px | 0,46 → 0,42 s | 147 → 147 KiB |

La intro explica buena parte de la demora en portada. Las cifras son de laboratorio y varían entre corridas. El conjunto también incluyó una carga por perfil de artículo, ficha, catálogo y pantalla sin conexión. Chrome dejó de registrar las infracciones CSP de los atributos inline en las rutas medidas. Quedan las métricas de campo y la revisión del comportamiento de analítica en staging.

## Validación del candidato visual

El 6 de diciembre de 2026 se probó la imagen local `sha256:cacdd8da5d0ab2ee7ffdbea72890c8ff35e13673cf80c4d2e00b70a09639842d`, construida desde el árbol de trabajo sobre `ad75368`.

- Chrome verificó 110 combinaciones de ruta, ancho y tema. Se probaron 11 rutas a 320, 390, 768, 1024 y 1440 px, incluidas las cuatro páginas legales. En las combinaciones revisadas se comprobó un encabezado principal, ausencia de desborde y apertura de enlaces internos en la pestaña actual. Se observaron el ascenso de la ola y la salida de la entrada en ambos temas, y el logo estático con salida por Escape al reducir el movimiento.
- La prueba específica de WhatsApp pasó en 90 posiciones de enlaces y controles, incluidas las pruebas a 320 px y con zoom real de Chrome al 200 %. El botón mantuvo sus 48 px y el pulso se desactivó con movimiento reducido.
- Las 21 URLs del sitemap respondieron y declararon su canónica. Pasaron 100 pruebas de Django, `manage.py check`, la comprobación de migraciones pendientes y la de cambios de modelos sin migración.
- Se generaron dos clones SQLite desde un respaldo sintético. Pasaron `integrity_check` y `foreign_key_check`. La imagen anterior `blandskron-editorial-cycle10:local` sirvió la URL del artículo y conservó el contacto y la tabla de credenciales. En el segundo clon, revertir y reaplicar `landing.0002` preservó el blog y el contacto. La tabla de credenciales volvió vacía y el respaldo compatible conservó su registro original.

La aceptación visual del propietario, el ensayo con el runtime y el respaldo efectivos de staging y la aprobación de producción siguen abiertos. [Entrega del candidato](RUNBOOK.md#entrega-del-candidato-visual)

## Preparación de lanzamiento editorial

El escenario `python manage.py test blog.test_editorial_mcp` incluye el recorrido de una revisión desde el agente hasta su publicación por el ejecutor. Comprueba que la clave del agente tiene acceso al borrador, que el superadministrador aprueba y programa la revisión y que repetir el ejecutor deja una sola publicación y una sola decisión.

Para el ensayo operativo, el contenedor debe usar una base y una credencial sintéticas. Probar por HTTPS la emisión desde el panel, creación y edición por MCP, lectura por REST, privacidad de preview y de las salidas públicas, programación y revocación. Tomar una copia consistente con un borrador privado, una publicación y un trabajo futuro, introducir un cambio de control después de la copia y restaurar en otra base. Comparar IDs, revisiones, decisiones, revocaciones y estado de la cola. Verificar una versión anterior sobre el mismo esquema y ensayar la reversión de la migración en un clon separado. [Runbook de recuperación](RUNBOOK.md#restauración-y-reversión-editorial)

| Verificación del 5 de diciembre de 2026 | Resultado local |
| --- | --- |
| Flujo de extremo a extremo | 89 pruebas Django en Docker. Con Gunicorn y TLS local también se verificaron la emisión y revocación desde el panel, dos revisiones por MCP, la lectura de la misma revisión por REST y su publicación única tras aprobar y programar. Se adelantó el reloj del ejecutor en la prueba. Los borradores y el trabajo futuro permanecieron fuera del detalle público, la búsqueda, el sitemap y los feeds. |
| Restauración | Copia en línea de SQLite con Gunicorn activo. La copia pasó las comprobaciones de integridad y claves foráneas. La restauración sobre un archivo nuevo recuperó los IDs, cuatro revisiones, las decisiones, una clave revocada y dos trabajos. El registro de control escrito tras el respaldo quedó fuera de la copia. Tiempo hasta verificar HTTPS de alrededor de 4,4 s con datos sintéticos. |
| Rollback de aplicación | La imagen del ciclo 9 atendió HTTPS sobre el mismo archivo restaurado con esquema `0010`. Conservó las URLs y el estado de la cola. |
| Rollback de esquema | En un clon, la reversión `0010 → 0009` conservó las publicaciones y decisiones. La imagen del ciclo 7 atendió las mismas URLs de artículos y mantuvo privados los borradores. Reaplicar `0010` reconstruyó la tabla de agenda vacía. Volver a la copia compatible recuperó el trabajo completado y el pendiente. |

`check --deploy` pasó con la configuración sintética del contenedor. El tiempo medido abarca desde restaurar la copia local hasta comprobar HTTPS y el estado editorial en ese contenedor. Staging debe medir la recuperación con su mecanismo de almacenamiento y despliegue efectivos. [Roadmap](../ROADMAP.md)
