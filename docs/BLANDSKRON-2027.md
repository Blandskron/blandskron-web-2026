# Blandskron 2027

## Definición de la versión final

Blandskron 2027 amplía el sitio actual como portafolio de Bastián Landskron. La portada oscura existente es la referencia visual. El trabajo de Design System consiste en documentar lo que ya existe, convertir valores repetidos en tokens y reutilizar componentes de Django. Las nuevas secciones deben verse como parte del mismo sitio.

Los criterios que prevalecen en todos los ciclos son:

1. **Conservar la identidad.** Fondo oscuro, Poppins, violetas de marca, cabecera flotante, composición del hero con sus tres retratos, tarjetas, botones, pies e iconografía mantienen su apariencia, escala y proporciones. Las correcciones de accesibilidad documentan el componente afectado y el motivo del ajuste.
2. **Reutilizar el separador original.** Toda sección nueva que necesite una división visual usa el parcial existente, con su isotipo, líneas, color y espaciado. Los separadores actuales conservan su posición. [Separador del sitio](../blandskron/templates/landing/partials/_section-separator.html)
3. **Mostrar primero el logo animado.** En una entrada directa a la portada o una recarga completa, una pantalla opaca muestra únicamente el logo centrado y un efecto de mar dentro de él. La landing empieza a revelarse después de siete segundos. El contrato y sus excepciones están en [Entrada a la landing](#entrada-a-la-landing).
4. **Extender por composición.** Proyectos, formación, comunidad y credenciales usan la jerarquía y los componentes existentes. El tema claro, previsto para la versión final, usa los mismos componentes y geometría, con valores propios para color, superficie y contraste.
5. **Mantener los contratos.** Las rutas, anclas históricas, contenido editorial, formulario y canales existentes se prueban en cada ciclo que los afecte. La implementación sigue en el monolito Django. [Arquitectura editorial](BLANDSKRON-2027-EDITORIAL.md#2-alternativas-y-decisiones-arquitectónicas) · [Datos y rutas](agent/DATA_SCHEMA.md)

### Estado de partida

La auditoría inicial inspeccionó el sitio público el 3 de diciembre de 2026 y el checkout base `40e27b6`. Esa revisión es evidencia histórica. El árbol de trabajo posterior incorpora el perfil personal, formación, ponencia, siete fichas de proyectos, datos estructurados y un preloader provisional. La portada de producción y el candidato de trabajo se capturan por separado, con fecha y revisión identificadas, antes de emitir conclusiones sobre regresiones. [Portada de trabajo](../blandskron/templates/landing/index.html) · [Datos de proyectos](../blandskron/landing/portfolio.py)

## Estandarización del Design System

### Tokens derivados del sitio actual

El inventario parte de `core.css`, `site.css`, los parciales activos y sus estilos calculados. Para cada token registrar nombre, valor actual en oscuro, componente o estado que lo usa, origen y equivalente en claro cuando esté aprobado. Los valores de abajo son ejemplos del inventario. Cada uso se contrasta con su contexto real antes de migrarlo. [Primitivas y utilidades](../blandskron/static/css/core.css) · [Estilos del sitio](../blandskron/static/css/site.css)

| Nivel | Qué se registra | Ejemplo en Blandskron |
| --- | --- | --- |
| Primitivas | Valores de marca y escalas ya usadas | `#0F0F0F`, `#8B5CF6`, `#A78BFA`, `#4A148C`, Poppins, base de espacio de `0.25rem`, radios, sombras y duraciones existentes. Registrar también excepciones reales. |
| Semánticos | Intención visual independiente del componente | `--surface-page`, `--text-primary`, `--text-muted`, `--border-subtle`, `--focus-ring`, `--action-primary-bg` y `--action-primary-text`. En oscuro arrancan con los valores efectivos ya usados por cada rol. |
| De componente | Variantes o estados que necesitan un valor propio | `--header-overlay`, `--separator-accent`, `--intro-wave-highlight`. Usarlos cuando el componente tenga una necesidad que no cubre un token semántico. |

**Método de migración.** Inventariar y capturar primero. Sustituir literales por tokens por familia de componentes. Conservar inicialmente el valor, la precedencia, los estados, los offsets y los breakpoints que ve el usuario. Comparar capturas y estilos calculados con el mismo contenido, navegador, tamaño y estado de animación. Retirar reglas duplicadas sólo después de comprobar todos sus consumidores. Registrar cualquier ajuste visible de contraste, foco o reflow por separado, con evidencia y criterio de aceptación.

La variante clara reasigna tokens semánticos y de estado. Hereda tipografía, espaciados, grillas, interacciones y parciales del tema oscuro. La marca debe tener contraste en ambas superficies y la preferencia elegida conserva su valor entre páginas y recargas. Oscuro sigue como tema inicial. La versión clara requiere una revisión visual propia, centrada en contraste, legibilidad del logo, fondos, sombras y estados interactivos.

### Atomic Design aplicado al monolito

La clasificación describe piezas que Django puede componer y probar con lo que ya tiene. Se extraen parciales cuando hay repetición real o resulta útil aislar un contrato. Un catálogo de ejemplos puede vivir en la documentación y servirse para pruebas locales. No precisa una biblioteca de frontend ni una ruta pública nueva. [Metodología de Atomic Design](https://atomicdesign.bradfrost.com/chapter-2/)

| Nivel | Piezas existentes o extensión directa | Contrato que se documenta |
| --- | --- | --- |
| Átomos | Enlace, botón, icono, etiqueta, campo, chip y marca | Variante, tamaño, foco, texto/nombre accesible y estados interactivos. |
| Moléculas | Campo con etiqueta y error, tarjeta, enlace con icono y separador de marca | Datos de entrada y estados, límites de contenido, CSS aplicable y cómo se prueba. El separador tiene un único parcial canónico. |
| Organismos | Cabecera, hero con tres imágenes, secciones de especialidades, rejilla de proyectos, formación, formulario y pie | Dependencias de composición, orden de lectura, anclas, variantes responsive y puntos de integración. |
| Plantillas | Base compartida, landing, ficha de proyecto, contenido editorial y legales | Bloques, parciales, regiones semánticas y contenido esperado. |
| Páginas | Portada real, ficha con y sin demo, blog, artículo, credenciales, contacto y errores | Casos reales de verificación, incluidos títulos largos, contenido vacío, errores y ambos temas cuando existan. |

Primera familia para estandarizar: separador, botones y tarjetas. Son patrones visibles en portada, fichas y blog, y permiten comprobar reutilización sin cambiar el layout. Después abordar campos, mensajes, navegación y regiones compartidas. [Tarjeta de proyecto](../blandskron/templates/landing/partials/_project_card.html) · [Base compartida](../blandskron/templates/base.html)

## Entrada a la landing

### Contrato de la experiencia

| Etapa | Lo que debe verse | Criterio medible |
| --- | --- | --- |
| Primera pintura visible | Fondo oscuro opaco del sitio en toda la ventana y logo oficial centrado horizontal y verticalmente, conservando su proporción. | El primer fotograma con contenido de una entrada normal contiene únicamente el logo y el fondo. El hero, la cabecera, WhatsApp, el pie y el resto del sitio quedan cubiertos. El logo comparte su activo local con el sitio. |
| De 0 a aproximadamente 7,0 s | El color se desplaza dentro de las letras y el isotipo como el mar. Un frente ondulado asciende y ondula en el interior del logo, con transición entre los violetas existentes y su realce claro. | El reloj se mide desde el primer fotograma visible del logo. El fondo permanece completamente opaco durante la espera. El cambio de color se aprecia en varios fotogramas y respeta contorno, huecos y transparencia. La composición contiene sólo la marca. |
| Desde aproximadamente 7,0 s | Una salida corta revela la landing completa con su diseño original. | Objetivo de 7,0 s de espera opaca y salida de hasta 250 ms. En una carga fría normal el total desde la marca visible no supera 7,3 s. Registrar el tiempo de primera pintura y el momento en que el sitio queda visible e interactivo. |

La transición de salida comienza al terminar la espera. Si el usuario navega directamente a `/` desde fuera del sitio o recarga `/` sin fragmento, aplica la secuencia. La navegación interna, las anclas, el regreso desde contacto, el historial restaurado y las páginas interiores van directamente a su destino.

La landing se prepara detrás de la pantalla, con HTML renderizado en el servidor. La entrada depende únicamente del logo y los recursos mínimos del efecto, con límite de tiempo independiente de fuentes, analítica, imágenes del hero y peticiones de terceros. Durante la espera, los controles cubiertos quedan fuera de la interacción por teclado y ratón. Al salir se restablece la interacción sin saltos de layout. `Escape` permite salir deliberadamente. Con movimiento reducido, usar el logo estático durante la misma espera si está disponible, con salida inmediata al terminar. Si falla el recurso, CSS, JavaScript o la capacidad de animación necesaria, la landing queda disponible de inmediato. Estas excepciones se prueban por separado de la navegación normal.

### Implementación y evidencia

Reutilizar el [logo oficial del repositorio](../blandskron/static/img/logo.png). Se verificó que su canal alfa de 2531 × 524 px coincide con el PNG aportado. Una máscara con ese alfa y una onda independiente trasladada mediante `transform` reproducen el efecto conservando la silueta. Mantener la animación aislada de los estilos del hero, el layout y el tema. La referencia navegada inspiró la idea de revelar el logotipo. El ritmo, el color y la composición de la entrada final pertenecen a Blandskron. [Referencia visual](https://vinacyt.com/)

La entrada usa 7,0 s de espera opaca desde el logo visible y un revelado de 200 ms. Dos capas onduladas con curvas continuas, amplitud y velocidad distintas se desplazan dentro del logo. La modalidad de movimiento reducido conserva el logo estático durante la espera. En Chromium se observó el fondo opaco con el hero oculto a los 6,71 s del muestreo y el hero visible a los 7,37 s. [CSS de la entrada](../blandskron/static/css/intro.css) · [Control de entrada](../blandskron/static/js/intro.js)

**Prueba de aceptación.** Capturar video o secuencia de fotogramas con red rápida y lenta, caché fría y caliente, y escritorio y móvil. La evidencia debe mostrar cuatro estados del mismo ensayo: logo centrado al entrar, onda visible a mitad de la espera, landing todavía cubierta inmediatamente antes de la salida y landing operable al terminar. Ejecutar con Chromium, Firefox y Safari, y probar por separado recarga, enlaces con ancla, navegación interna, movimiento reducido, teclado y fallo del logo. Medir LCP y CLS de laboratorio, y registrar el tiempo hasta que la landing se ve y se puede usar aunque haya sido renderizada antes.

**Laboratorio local del 3 de diciembre de 2026.** Chrome 158, activos propios y 12 cargas a 390 y 1440 px. El perfil lento simuló 150 ms de latencia y 1,6 Mbps de bajada. El LCP observado fue de 7,12 a 7,84 s y el CLS fue 0 en las 12 cargas. Desde que se activó el logo hasta que quedó operable la landing transcurrieron entre 7,23 y 7,31 s. Las cuatro recargas con caché caliente reutilizaron el logo sin transferirlo. Se capturaron los cuatro estados en ocho escenarios. El LCP corresponde a la aparición tardía de contenido tras la intro y requiere una decisión de lanzamiento frente al objetivo de campo de 2,5 s. Esta medición no incluye terceros ni representa tráfico real.

En WebKit de Playwright sobre Windows, la intro se comprobó por HTTPS local a 390 y 1440 px, junto con la salida por Escape, el logo estático con movimiento reducido y la recuperación ante el fallo de imagen. Queda pendiente comprobar Safari en un dispositivo Apple y repetir la medición con la configuración de staging.

## Contenido y datos de lanzamiento

| Área | Entrega esperada |
| --- | --- |
| Portada y experiencia | H1 personal, perfil en primera persona, trayectoria, especialidades, proyectos, formación, comunidad y contacto. Mantener composición, tipografías y anclas. Conservar las URLs de capacidades. |
| Proyectos | Fichas públicas para Agnara y los seis Kron, con propósito, tecnologías, estado, repositorio y documentación. Distinguir demostración grabada, sitio de presentación, piloto, desarrollo y versión publicada. Los datos se actualizan en un registro común con slug estable. |
| Formación y comunidad | Licenciatura en Física y Máster en Inteligencia Artificial en curso según el CV 2026. Mantener la referencia a la ponencia del 14 de noviembre de 2026 y verificar cualquier material adicional antes de enlazarlo. [Programa oficial](https://pycon.cl/index.html) |
| Credenciales | Catálogo paginado y administrable con evidencia autorizada, emisión, vigencia, emisor, URLs verificadas y estado editorial. La acreditación SENCE/REUF queda pendiente de respaldo de vigencia. Mantener el CV y los respaldos fuera de directorios públicos. [Contratos de datos](agent/DATA_SCHEMA.md) |
| Contacto y blog | Preservar envío, consentimiento, persistencia y canales de contacto, con pruebas SMTP simuladas. Mantener slugs, búsqueda, etiquetas y estilos editoriales del blog. |

### Evidencia editorial inicial

| Proyecto | Estado de referencia de la auditoría |
| --- | --- |
| Agnara | Framework independiente. PyPI registraba 1.0.4. Vincular la descripción a la versión publicada de cada paquete. [Código fuente](https://github.com/Blandskron/agnara) · [PyPI](https://pypi.org/project/agnara/1.0.4/) |
| KronDocs | Entrega documentada de inteligencia documental y demo grabada. [Verificación](https://github.com/Blandskron/KronDocs/blob/main/docs/release/README.md) · [Demo](https://blandskron.github.io/KronDocs/#video-demo) |
| KronFlow | Candidato Community de CRM y automatización. Distinguir la presentación pública de una instancia operativa. [Preparación de entrega](https://github.com/Blandskron/KronFlow/blob/main/RELEASE_READINESS.md) |
| KronShield | Piloto defensivo offline para autorización, alcance y evidencias. [Preparación de entrega](https://github.com/Blandskron/KronShield/blob/main/docs/audit/RELEASE_READINESS.md) |
| KronLearn | Plataforma de aprendizaje en desarrollo. Describir los resultados sólo cuando se disponga de un recorrido verificado. [Repositorio](https://github.com/Blandskron/KronLearn) |
| KronPlan | Historial de mantenimiento 1.0.1 y cambios posteriores en desarrollo. [Historial](https://github.com/Blandskron/KronPlan/blob/main/CHANGELOG.md) · [Presentación](https://blandskron.github.io/KronPlan/) |
| KronForge | Catálogo documental 3.5.0 en la revisión inicial. Separar el catálogo actual de las funciones en vista previa. [Repositorio](https://github.com/Blandskron/KronForge) · [Catálogo](https://github.com/Blandskron/KronForge/blob/main/library/README.md) |

### Recursos visuales de la portada

El hero conserva las tres posiciones y perspectivas de los retratos. Después de la entrada, cada imagen pasa a la posición siguiente cada tres segundos. También se puede avanzar al pulsar sobre los retratos o activar el control con el teclado. La rotación automática se pausa cuando la pestaña está oculta o el control tiene foco de teclado. Con movimiento reducido se usa solo el cambio manual inmediato. El pie completo y el compacto comparten el parcial de navegación. Los GIF transparentes muestran un ciclo breve al entrar en pantalla y usan una imagen fija cuando se prefiere movimiento reducido. En móvil, WhatsApp se desplaza hacia arriba mientras la navegación del pie está visible para dejar accesibles sus tres enlaces. [Navegación del pie](../blandskron/templates/landing/partials/_footer_navigation.html)

Las tarjetas usan imágenes locales adaptadas a WebP. El diagrama de Agnara se elaboró a partir de su arquitectura pública. KronLearn usa la ilustración del proyecto, identificada como tal. [Agnara](https://github.com/Blandskron/agnara/blob/main/ARCHITECTURE.md) · [KronLearn](https://github.com/Blandskron/KronLearn/blob/main/frontend/kronlearn-app/public/assets/illustrations/hero-adaptive-learning.svg)

Las capturas de las otras tarjetas proceden de los repositorios del autor. [KronDocs](https://github.com/Blandskron/KronDocs/blob/main/docs/assets/screenshots/document-chat.webp) · [KronFlow](https://github.com/Blandskron/KronFlow/blob/main/docs/screenshots/06-crm-pipeline.png) · [KronShield](https://github.com/Blandskron/KronShield/blob/main/docs/screenshots/02-dashboard-overview.png) · [KronPlan](https://github.com/Blandskron/KronPlan/blob/main/docs/screenshots/views/room-voting-desktop-dark.png) · [KronForge](https://github.com/Blandskron/KronForge/blob/main/assets/img/guia-biblioteca.png)

El logo de TECH Universidad Tecnológica se obtuvo de la copia atribuida a la universidad en Wikimedia Commons. Se redimensionó y convirtió a WebP bajo la licencia del archivo. El logo de la comunidad Python Chile proviene de su sitio. [Origen del logo TECH](https://commons.wikimedia.org/wiki/File:Tech_logo.png) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) · [Logo de Python Chile](https://github.com/python-chile/pythonchile.cl/blob/main/pycltheme/static/images/pythonchile_logo.png)

## Roadmap de modernización

| Ciclo | Alcance | Cierre verificable |
| --- | --- | --- |
| **0 · Referencia y contratos** | Congelar capturas del oscuro actual, inventariar valores y registrar anclas, rutas y flujos. Identificar por separado versión pública y candidata. | Capturas de portada, proyectos, blog, legales y formulario con tamaños, estado y revisión. Una referencia aprobada para comparar el resto de ciclos. |
| **1 · Tokens y componentes** | Migrar familias pequeñas desde los estilos calculados actuales. Documentar Atomic Design y los contratos de componentes. | Mismos valores y geometría en oscuro para el mismo caso. Separador idéntico y reutilizado. Estados normal, foco, hover, activo, error y deshabilitado documentados donde correspondan. |
| **2 · Entrada y tema claro** | Cerrar primero el efecto de mar de la entrada. Después aplicar el tema claro como un conjunto de valores sobre los mismos parciales. | Filmstrip con la espera y salida del contrato. Sin flash inicial. Verificar preferencia, accesibilidad y logo en ambos temas. Las pruebas de la entrada y del tema se registran por separado. |
| **3 · Perfil personal** | Revisar la portada, las capacidades y el contacto actuales para completar la voz personal dentro de sus componentes. | Afirmaciones respaldadas, mismos puntos de entrada y enlaces reales para todos los destinos y anclas. Contacto continúa guardando antes de intentar SMTP. |
| **4 · Agnara y Kron** | Validar las fichas ya incorporadas, fuentes, slugs, navegación, estados y reutilización de tarjetas. | Ficha por proyecto, SEO por URL, enlaces comprobados, 404 para slugs desconocidos y alta de una ficha desde los datos sin duplicar HTML. |
| **5 · Formación, comunidad y credenciales** | Completar las secciones existentes y construir el catálogo Django. Definir visibilidad y validación editorial. | Paginación, filtro y estados probados. Acreditaciones con respaldo de vigencia. Casos de datos sintéticos con controles de acceso a documentos de respaldo. |
| **6 · Accesibilidad y responsive** | Corregir contraste, orden de foco, menú, anclas, superposición de WhatsApp y reflow con intervenciones localizadas. | Pruebas con teclado y lector de pantalla, zoom al 200 %, ancho útil de 320 CSS px y estados clave. Cada modificación visible tiene comparación y justificación. [WCAG 2.2](https://www.w3.org/TR/WCAG22/) |
| **7 · SEO, seguridad y rendimiento** | Verificar canonical y redirecciones, Open Graph, sitemap, datos estructurados, CSP, analítica, flujos de correo y rendimiento. | Comprobar rutas y archivos públicos en staging, comparar Lighthouse y Core Web Vitals cuando haya muestra, probar SMTP de forma aislada y revisar los datos enviados por integraciones. |
| **8 · Candidato final** | Revisar las evidencias, el inventario de componentes, la guía de edición y la reversión. | Aceptación visual de la identidad, la entrada y los dos temas. Pruebas y migraciones en ambiente aislado. Aprobación explícita para el paso a producción. |

### Puertas comunes y definición de terminado

- **Fidelidad visual.** Comparar los mismos escenarios a 390, 768, 1024 y 1440 px, y justo antes y después de los límites afectados. Repetir en oscuro y en claro una vez aprobado. Revisar colores calculados, separación, tipografía, escala, posición y estados. El separador se comprueba en portada y en cada extensión que lo utilice.
- **Comportamiento y accesibilidad.** Confirmar rutas y anclas, jerarquía de encabezados, reflow, navegación por teclado y foco, errores de formulario, historial y movimiento reducido. Para la entrada, aplicar su matriz específica de fotogramas y fallos.
- **Medición reproducible.** La auditoría histórica registró 2,44 MB móvil y 3,67 MB escritorio, con puntuaciones parciales Lighthouse de 93 en accesibilidad, 73 en prácticas y 100 en SEO en ambos perfiles. `NO_NAVSTART` impidió registrar LCP y CLS. Repetir sobre una referencia identificada, con varias cargas frías y sus reportes. Usar como objetivos de campo p75 LCP ≤ 2,5 s, INP ≤ 200 ms y CLS ≤ 0,1 donde exista muestra. Reportar el tiempo hasta que la portada se ve aparte de esas métricas. [Core Web Vitals](https://web.dev/articles/defining-core-web-vitals-thresholds)
- **Validación y operación.** Ejecutar las comprobaciones de Django, estáticos o migraciones según el cambio, verificar enlaces y registrar diff, capturas y pendientes. El candidato final se acepta cuando las excepciones tienen decisión y evidencia, y la configuración de staging y la reversión están verificadas. [Pruebas del repositorio](agent/TESTS.md) · [Runbook](agent/RUNBOOK.md)

## Pendientes de aprobación

El roadmap editorial tiene su propio estado de implementación. En el roadmap general permanecen abiertos el tema claro y sus pruebas, el catálogo de credenciales, la revisión de accesibilidad y rendimiento y la aceptación del candidato final. El trabajo local de SEO del blog aporta evidencia al ciclo 7 general. [Estado editorial](BLANDSKRON-2027-EDITORIAL.md#estado-de-implementación-y-pendientes)

- Referencia visual final del oscuro y contraste de la marca en claro.
- Matriz de entrada en Safari y staging, decisión sobre el LCP observado y métricas de campo cuando haya muestra.
- Vigencia de acreditación, derechos sobre nuevos medios, revisión de metadatos y contenidos, retención de datos y analítica, y autoridad operativa para publicar.
