# Roadmap — Blandskron

Tablero de la modernización visual 2027 y de la plataforma editorial Agents-First. La numeración de cada plan es independiente. Revisión del 5 de diciembre de 2026 contra el código, el plan anterior registrado en `ad75368` y las pruebas de Docker. Pasaron 95 pruebas de `blog` y `landing` y `manage.py check`.

## Trazabilidad editorial

| Ciclos | Alcance comprobado y evidencia | Pendiente |
| --- | --- | --- |
| 0–1 · Viabilidad y contratos | cPanel confirmado por el propietario. El piloto quedó definido con un principal por agente, credencial revocable, contexto editorial y borradores propios. [Operación](agent/RUNBOOK.md) · [OpenAPI](editorial/drafts.v1.openapi.json) | Certificar el entorno de staging y acordar la política operativa con el propietario. |
| 2–4 · Identidad, persistencia y REST | Credenciales revocables, permisos por recurso, borradores y revisiones privadas, proyección pública con URLs conservadas y API REST v1. [Acceso](../blandskron/blog/test_agent_access.py) · [Borradores](../blandskron/blog/test_drafts.py) · [REST](../blandskron/blog/test_editorial_api.py) | Evaluar roles y mecanismos adicionales cuando se definan los clientes del piloto. |
| 5–6 · Panel y MCP | El superadmin emite claves, edita, previsualiza, consulta historial, aprueba y publica desde el panel. MCP en `/mcp` comparte los permisos editoriales de REST. [Flujo editorial](../blandskron/blog/test_editorial_workflow.py) · [MCP](../blandskron/blog/test_editorial_mcp.py) | Probar el cliente real por HTTPS y verificar la retirada editorial a través del proxy de staging. |
| 7–8 · Blog público y agenda | Búsqueda, categoría, etiqueta, paginación, índice y enlaces internos en la misma pestaña. Agenda en hora de Santiago y reintentos sin duplicar publicaciones. [Blog público](../blandskron/blog/test_public_discovery.py) · [Agenda](agent/RUNBOOK.md#publicaciones-programadas) | Validar el cron de staging y su monitoreo. |
| 9–10 · Calidad y preparación | SEO técnico, mejoras de accesibilidad y carga del blog. Ensayo local documentado de MCP → publicación, restauración de SQLite y rollback. [Pruebas](agent/TESTS.md) | Repetir accesibilidad y rendimiento manuales, recuperación y rollback en staging antes de decidir el despliegue. |

## Pendiente

### Portafolio y contenido público
- [ ] **Credenciales pendientes de verificación individual.** La acreditación SENCE/REUF requiere respaldo de vigencia. Quedan pendientes CertiProf y la credencial individual del programa Oracle Next Education.

El perfil público de Platzi mostraba 456 cursos aprobados, 106 rutas completadas e inglés avanzado verificado al consultar el 6 de diciembre de 2026. Se abrieron las tres fichas de certificado enlazadas en la vista inicial. El perfil de Alura mostraba 138 cursos finalizados, 29 formaciones y una entrada del programa Oracle Next Education. Las muestras de curso y formación de Alura mostraron el titular. La página individual del programa queda por confirmar. Los conteos de cada plataforma describen su perfil y no sustituyen el cotejo individual para publicar en el catálogo. CertiProf queda para otra revisión. [Platzi](https://platzi.com/p/Blandskron/) · [Alura](https://app.aluracursos.com/user/bastianlandskronfreelancer)

### Motor y panel editorial
- [ ] **Ampliaciones del piloto sujetas a necesidad:** evaluar OAuth 2.1 con IdP si el cliente lo exige, Resources y Prompts si el cliente los necesita, y generación semanal o webhooks cuando exista un consumidor definido.

### Accesibilidad, QA y operación en staging / producción
- [ ] **Auditoría de accesibilidad y navegador real:** ejecutar recorrido manual con lector de pantalla, probar la entrada y los temas en Safari sobre un dispositivo Apple, revisar contraste y textos alternativos de artículos históricos y decidir el lanzamiento ante el LCP tardío asociado a la espera de 7 s de [intro.js](../blandskron/static/js/intro.js).
- [ ] **Certificación de staging y lanzamiento (cPanel):** confirmar el subdominio HTTPS aislado, el runtime efectivo, la persistencia, las copias y el paso de `Authorization`, `Accept`, `Origin` y las cabeceras MCP por el proxy. Con el cliente real, comprobar descubrimiento, escritura de borrador, idempotencia, revocación y privacidad. Activar `publish_due_articles` por minuto y verificar alertas, reintentos y efectos en caché, búsqueda, sitemap y feeds. Repetir la restauración y el rollback con respaldo representativo, medir RPO y RTO, verificar el archivo de publicaciones y registrar la aprobación del propietario. Confirmar canonical, redirecciones, Search Console, retención, analítica y CSP. Evaluar PostgreSQL si aumenta la concurrencia de escritura.

## En curso

- [ ] **Modernización visual · Ciclo 8 · Candidato final.** Validación local completada en Docker el 6 de diciembre de 2026. Pasaron las pruebas de ambos temas, entrada, rutas y reversión con datos sintéticos. Quedan la aceptación visual del propietario, la certificación en staging y la autorización explícita de producción. Se mantienen abiertas las tareas de accesibilidad, rendimiento de la entrada y acreditaciones que requieren evidencia adicional. [Evidencia del candidato](agent/TESTS.md#validación-del-candidato-visual) · [Entrega y reversión](agent/RUNBOOK.md#entrega-del-candidato-visual)

## Terminado

- [x] **Ampliación del catálogo de credenciales a 51 registros.** Veintisiete certificados nuevos (4 de CertiProf y 23 de Platzi) incorporados el 6 de diciembre de 2026 con vista previa WebP y respaldo PDF en la base mediante `sync_credentials --attach-pdf`, sin reemplazar los registros anteriores. [Evidencia y validación](agent/TESTS.md#ampliación-del-catálogo-de-credenciales)

- [x] **Carga verificada de CertiProf, Coursera y Platzi.** Veinticuatro credenciales incorporadas al catálogo de Django en la base SQLite nativa mediante `sync_credentials --replace`, con vista previa WebP y enlace de verificación por emisor o LinkedIn. [Evidencia y validación](agent/TESTS.md#carga-de-credenciales-de-certiprof-coursera-y-platzi)

- [x] **Lectura pública del blog.** Hasta tres artículos relacionados por etiquetas compartidas y categoría. Las páginas temáticas se habilitan desde tres artículos públicos, tienen paginación y entran al sitemap. Los perfiles de autor son voluntarios. Artículos, feeds y datos estructurados muestran la firma autorizada o Blandskron. Se conservan las URLs y los filtros existentes. [Operación](agent/RUNBOOK.md#lectura-pública-y-perfiles-de-autor) · [Validación](agent/TESTS.md#lectura-pública-del-blog)

- [x] **Roles humanos delegados en Django.** Autor invitado para borradores propios de origen humano, revisor para edición y aprobación, y publicador para publicación y agenda de revisiones aprobadas. El superadministrador conserva el control editorial y el agente mantiene su alcance por REST y MCP. Los trabajos programados se cancelan si quien los programó pierde el permiso de publicar. [Asignación y alcance](agent/RUNBOOK.md#roles-editoriales-en-django) · [Validación](agent/TESTS.md#roles-editoriales-en-django)

- [x] **Comparación de revisiones y medios privados.** El superadministrador compara Markdown y metadatos en el historial. El catálogo valida y normaliza imágenes y permite usarlas como portada o bloque en la vista previa privada. Adjuntar un medio transfiere la edición al panel. Los medios privados se retiran de la revisión de trabajo antes de aprobar la publicación y siguen disponibles en el historial. [Operación](agent/RUNBOOK.md#comparación-de-revisiones-y-medios-privados) · [Pruebas](agent/TESTS.md#comparación-de-revisiones-y-medios-privados)

- [x] **Archivo y restauración de artículos.** El superadministrador puede retirar la publicación y cancelar la programación pendiente en una sola operación. Puede recuperar la última versión publicada como un borrador privado y volver a publicar en la misma URL tras aprobarla. Queda validar el proxy y las cachés en staging. [Operación](agent/RUNBOOK.md#archivo-y-restauración-editorial) · [Pruebas](agent/TESTS.md#archivo-y-restauración-editorial)

- [x] **Modernización visual · Ciclo 1 · Tokens y componentes.** Primitivas, tokens semánticos y tokens de componente en [core.css](../blandskron/static/css/core.css). Las familias revisadas conservan los valores y la geometría del tema oscuro de referencia. La aceptación visual del candidato completo sigue pendiente.
- [x] **Modernización visual · Ciclo 2 · Entrada y tema claro en Docker.** La entrada conserva la ola, los 7 s de espera y la salida breve. Con movimiento reducido muestra el logo estático. La cabecera ofrece Sistema, Claro y Oscuro. [El selector](../blandskron/static/js/theme.js) aplica la preferencia antes de la primera pintura de contenido y la guarda entre páginas y recargas. [La paleta clara](../blandskron/static/css/theme.css) reutiliza superficies, bordes, sombras, foco y componentes del sitio.

Chrome 158 cubrió 90 combinaciones de tema, ruta y ancho entre 320 y 1440 px en portada, ficha, listado, artículo y privacidad. En oscuro se compararon estilos calculados de los componentes existentes con la hoja nueva desactivada. Se verificaron el foco con Tab, la persistencia, el cambio de preferencia del sistema, el error de formulario y la entrada en ambos temas. La referencia inicial fue el contenedor local anterior al ciclo. La auditoría con Safari en un dispositivo Apple y la medición de rendimiento en staging siguen pendientes.

- [x] **Modernización visual · Ciclo 3 · Perfil, capacidades y contacto en Docker.** El perfil enlaza a Agnara y a la sección de formación. Las seis fichas existentes son accesibles desde la portada y describen el enfoque de trabajo en primera persona. La prueba de contacto comprueba que el mensaje ya está guardado cuando empieza el envío con SMTP simulado. [Agnara](https://github.com/Blandskron/agnara) · [Programa de PyCon Chile 2026](https://pycon.cl/index.html)

Chrome 158 comparó 56 combinaciones de pantalla, tema y ancho entre 390 y 1440 px con la imagen Docker del ciclo 2. Se verificaron ocho anclajes, las seis URL canónicas de capacidades, la navegación móvil y el regreso a contacto. Los estilos calculados de los componentes comparados conservaron sus valores y los iconos del perfil y las capacidades ganaron contraste en claro. Pasaron 96 pruebas de Django en Docker.

- [x] **Modernización visual · Ciclo 4 · Agnara, Kron y control de tema en Docker.** Las siete fichas conservan los slugs y los componentes compartidos. Cada una declara su URL canónica, portada para compartir y datos estructurados. El botón de sol o luna alterna el tema y el botón de monitor restablece la preferencia del sistema. Ambos usan los estilos de botones con icono de Blandskron.

| Ficha | Estado contrastado y fuente principal |
| --- | --- |
| Agnara | Paquete 1.0.4 publicado. [PyPI](https://pypi.org/project/agnara/1.0.4/) |
| KronDocs | Demo grabada y entrega verificada con datos de prueba. [Evidencia](https://github.com/Blandskron/KronDocs/blob/main/docs/release/README.md) · [Demo](https://blandskron.github.io/KronDocs/#video-demo) |
| KronFlow | Candidato Community 1.0 con comprobaciones externas pendientes. [Preparación de la versión](https://github.com/Blandskron/KronFlow/blob/main/RELEASE_READINESS.md) |
| KronShield | Piloto local, con pruebas offline y aprobaciones pendientes. [Acta de preparación](https://github.com/Blandskron/KronShield/blob/main/docs/audit/RELEASE_READINESS.md) |
| KronLearn | Repositorio con aplicación y servicios en desarrollo. [Código y documentación](https://github.com/Blandskron/KronLearn) |
| KronPlan | 1.0.1 documentada en el changelog. El enlace a la publicación por etiqueta devuelve `404`. [Historial](https://github.com/Blandskron/KronPlan/blob/main/CHANGELOG.md) · [Demo](https://blandskron.github.io/KronPlan/#video) |
| KronForge | Catálogo 3.5.0 y gestión de paquetes en vista previa. [Documentación](https://github.com/Blandskron/KronForge) |

Los 20 enlaces externos presentes en las fichas respondieron `200` y se verificaron los dos fragmentos de video. Chrome comparó 112 combinaciones de página, tema y ancho entre 320 y 1440 px con la imagen del ciclo 3. También verificó la cabecera con Poppins cargada, el foco y la activación por teclado, la persistencia al recargar y el regreso al tema del sistema. Pasaron 96 pruebas de Django, incluidas las comprobaciones del sitemap, los metadatos de cada ficha y el `404` de slugs desconocidos.

- [x] **Modernización visual · Ciclo 5 · Formación, comunidad y credenciales en Docker.** La portada conserva sus anclas y enlaza al catálogo. La ponencia de PyCon Chile mantiene su referencia oficial. El catálogo admite búsqueda, filtros de categoría y vigencia, paginación y selección destacada desde el panel. La migración `landing.0002` agrega la tabla de credenciales. Los identificadores y PDF son privados. [Operación del catálogo](agent/RUNBOOK.md#catálogo-de-credenciales-profesionales) · [Programa de PyCon Chile](https://pycon.cl/index.html)

Chrome comparó formación y comunidad y probó el catálogo en ambos temas a 320, 390, 768, 1024 y 1440 px. Los filtros, la página siguiente y el estado sin resultados se comprobaron con datos sintéticos en un contenedor descartable. La migración se aplicó también al servicio local, cuyo catálogo quedó vacío. Pasaron 99 pruebas de Django, incluidas las de publicación desde el panel y permisos de descarga del PDF.

- [x] **Modernización visual · Ciclo 6 · Accesibilidad y responsive en Docker.** El salto enfoca el contenido principal y el menú móvil incluye Formación, respeta el foco y cierra con Escape. Los anclajes conservan sus destinos debajo de la cabecera. Las métricas se leen en una cuadrícula adaptable. WhatsApp flota cerca del borde inferior con un botón de 48 px que ajusta su posición ante enlaces y reproduce dos pulsos si se permite movimiento. Se ajustaron el contraste de los botones principales, el salto, el texto de ejemplo del formulario y el icono de WhatsApp. [Validación](agent/TESTS.md#accesibilidad-responsive-de-la-web-pública)

La corrección posterior restituyó el carrusel continuo de métricas y el latido recurrente de WhatsApp. El carrusel se pausa al situar el puntero encima o al enfocar la pista y pulsar Espacio. Con movimiento reducido conserva la cuadrícula. [Validación de ambas correcciones](agent/TESTS.md#carrusel-de-métricas-y-latido-de-whatsapp)

- [x] **Modernización visual · Ciclo 7 · SEO, CSP y rendimiento en Docker.** Canónicas, sitemap, política CSP y carga fría medidos en local. Los retratos usan WebP sin pérdida. En la versión pública, el blog aún apunta su canónica a la portada y el dominio raíz HTTPS aún sirve la página sin redirigir a `www`. Queda verificar esas rutas y las métricas de campo al actualizar staging o producción. [Validación](agent/TESTS.md#seo-csp-y-rendimiento-de-la-web-pública)

### Contratos de componentes del ciclo 1

Para implementar o revisar cambios visuales, usa la [skill del sistema de diseño de Blandskron](../.agents/skills/blandskron-design-system/SKILL.md).

| Nivel | Componente | Contrato y estados |
| --- | --- | --- |
| Átomos | Botones, enlaces y campos | Mantener color, borde, tipografía y dimensiones de cada variante. El botón con icono conserva fondo blanco al 8 % en hover. El enlace legal del pie conserva el borde violeta claro al 65 % en foco de teclado. La navegación activa conserva su variante y los campos conservan sus estilos de foco. |
| Moléculas | Tarjetas y separador | Las tarjetas conservan su jerarquía de fondo, borde, radio, espaciado y hover según la familia. Portada, fichas y blog reutilizan el [separador canónico](../blandskron/templates/landing/partials/_section-separator.html) con el mismo SVG y espaciado. |
| Organismos | Hero, formulario y cabecera | El marco del retrato conserva su geometría con el control deshabilitado. El formulario conserva el aviso de validación y la cabecera distingue el enlace activo. |

En Chrome 158 se completaron **70 comparaciones sin diferencias** en los estilos y dimensiones medidos, a 390 y 1440 px, en portada, ficha de proyecto, listado, artículo y formulario con error. Se usó `ad75368` como referencia, con los mismos datos y movimiento reducido. La verificación incluyó estados normal, hover, foco, activo, error y deshabilitado donde aplicaban. También pasaron 18 pruebas de integración, `manage.py check` y `collectstatic` en un directorio temporal.

Antes de cerrar la modernización visual, completar la revisión de las demás páginas legales y registrar la aceptación de la referencia y del candidato. Queda confirmar la vigencia y los derechos de los recursos nuevos antes del lanzamiento.
