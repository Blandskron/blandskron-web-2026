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
| Diseño, componentes o entrada | Comparación con el oscuro de referencia, prueba del separador original y matriz visual y funcional del [roadmap 2027](../BLANDSKRON-2027.md#puertas-comunes-y-definición-de-terminado). |
| Configuración de lanzamiento | `python manage.py check --deploy` con configuración representativa. Distinguir resultados locales de staging o producción. |

Registra el resultado o su bloqueo y conserva las pruebas existentes.

## Accesibilidad y rendimiento del blog

Las regresiones de Django cubren el enlace de salto, los nombres accesibles de las tarjetas, el foco de los bloques desplazables, la carga diferida de imágenes y la consulta de extractos con el cuerpo completo diferido. La prueba de SEO cubre las URLs públicas y comprueba que las salidas estructuradas lean la proyección pública.

Para una comparación en navegador, usar la misma base sintética en ambas imágenes. Incluir un artículo con texto, código y tabla anchos, otro artículo con fórmula y un listado paginado. Con caché desactivada, comprobar el alcance y foco del enlace de salto, el índice de contenidos, el teclado en bloques desplazables y el ajuste a 320, 390, 768 y 1440 CSS px. Comparar posición y tamaño de encabezados y tarjetas antes y después a 1440 px. Revisar solicitudes de KaTeX en cada artículo y verificar que el contenido siga legible con JavaScript deshabilitado. [Criterio de reflow WCAG](https://www.w3.org/WAI/WCAG22/Understanding/reflow)

El 5 de diciembre de 2026 pasaron 88 pruebas en Docker, `manage.py check` y `collectstatic`. En Chrome 158, con el blog servido por dos contenedores, el listado y el detalle ajustaron a los cuatro anchos y los elementos comparados conservaron su geometría a 1440 px. Se verificaron el destino del enlace de salto, los nombres de enlaces en el árbol de accesibilidad, el salto al encabezado desde el índice y el desplazamiento del código con teclado. El listado quedó disponible con JavaScript deshabilitado. El artículo de texto y código generó cero solicitudes de KaTeX y el artículo con fórmula produjo MathML.

Para cerrar el ciclo quedan la revisión con lector de pantalla, Safari y zoom real, la auditoría de contraste y textos alternativos sobre el corpus publicado y la medición de LCP, INP y CLS en el entorno de lanzamiento. Los conteos locales de solicitudes sirven para comparar la carga de recursos con el mismo documento.

## Preparación de lanzamiento editorial

El escenario `python manage.py test blog.test_editorial_mcp` incluye el recorrido de una revisión desde el agente hasta su publicación por el ejecutor. Comprueba que la clave del agente tiene acceso al borrador, que el superadministrador aprueba y programa la revisión y que repetir el ejecutor deja una sola publicación y una sola decisión.

Para el ensayo operativo, el contenedor debe usar una base y una credencial sintéticas. Probar por HTTPS la emisión desde el panel, creación y edición por MCP, lectura por REST, privacidad de preview y de las salidas públicas, programación y revocación. Tomar una copia consistente con un borrador privado, una publicación y un trabajo futuro, introducir un cambio de control después de la copia y restaurar en otra base. Comparar IDs, revisiones, decisiones, revocaciones y estado de la cola. Verificar una versión anterior sobre el mismo esquema y ensayar la reversión de la migración en un clon separado. [Runbook de recuperación](RUNBOOK.md#restauración-y-reversión-editorial)

| Verificación del 5 de diciembre de 2026 | Resultado local |
| --- | --- |
| Flujo de extremo a extremo | 89 pruebas Django en Docker. Con Gunicorn y TLS local también se verificaron la emisión y revocación desde el panel, dos revisiones por MCP, la lectura de la misma revisión por REST y su publicación única tras aprobar y programar. Se adelantó el reloj del ejecutor en la prueba. Los borradores y el trabajo futuro permanecieron fuera del detalle público, la búsqueda, el sitemap y los feeds. |
| Restauración | Copia en línea de SQLite con Gunicorn activo. La copia pasó las comprobaciones de integridad y claves foráneas. La restauración sobre un archivo nuevo recuperó los IDs, cuatro revisiones, las decisiones, una clave revocada y dos trabajos. El registro de control escrito tras el respaldo quedó fuera de la copia. Tiempo hasta verificar HTTPS de alrededor de 4,4 s con datos sintéticos. |
| Rollback de aplicación | La imagen del ciclo 9 atendió HTTPS sobre el mismo archivo restaurado con esquema `0010`. Conservó las URLs y el estado de la cola. |
| Rollback de esquema | En un clon, la reversión `0010 → 0009` conservó las publicaciones y decisiones. La imagen del ciclo 7 atendió las mismas URLs de artículos y mantuvo privados los borradores. Reaplicar `0010` reconstruyó la tabla de agenda vacía. Volver a la copia compatible recuperó el trabajo completado y el pendiente. |

`check --deploy` pasó con la configuración sintética del contenedor. El tiempo medido abarca desde restaurar la copia local hasta comprobar HTTPS y el estado editorial en ese contenedor. Staging debe medir la recuperación con su mecanismo de almacenamiento y despliegue efectivos. [Puerta de lanzamiento](../BLANDSKRON-2027-EDITORIAL.md#puerta-de-lanzamiento-en-staging)
