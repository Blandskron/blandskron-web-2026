# Roadmap — Blandskron

Mejoras para la versión publicada el 6 de diciembre de 2026. El objetivo es un sitio rápido, accesible y fácil de descubrir y usar por personas y por agentes de IA. Cada tarea se verificó el 6 de diciembre de 2026 contra el código de `main` y contra https://www.blandskron.com.

## Cómo usar este roadmap

Este documento está escrito para que una persona o un agente pueda tomar una tarea y saber qué cambiar, dónde y cómo comprobarlo sin más contexto.

1. **Elige** la primera tarea de **Pendiente** que no tenga **Decisión del propietario** sin resolver. Las decisiones las da el propietario en el chat o en la propia tarea.
2. **Muévela** a **En curso** en el mismo cambio en que empiezas a trabajar.
3. **Lee** las secciones **Dónde** y **Cómo**. Las rutas son relativas a la raíz del repositorio y los números de línea son orientativos: búscalos por el texto citado.
4. **Implementa** sin salir del alcance de la tarea. Respeta [AGENTS.md](../AGENTS.md), la [seguridad](agent/SECURITY.md) (CSP sin scripts ni estilos inline, sin secretos ni datos de `.env`) y la [skill del sistema de diseño](../.agents/skills/blandskron-design-system/SKILL.md) para cambios visuales.
5. **Valida** desde `blandskron/` con `python manage.py test`, `python manage.py check` y, si tocaste estáticos, `python manage.py collectstatic --noinput`. Detalle en [TESTS.md](agent/TESTS.md).
6. **Actualiza** la documentación afectada ([DATA_SCHEMA.md](agent/DATA_SCHEMA.md), [RUNBOOK.md](agent/RUNBOOK.md), [TESTS.md](agent/TESTS.md)).
7. **Mueve** la tarea a **Terminado** con la fecha y una línea de resultado, y deja la casilla marcada.

Fuera de alcance para los agentes: cPanel, DNS, Google Search Console, cuentas de analítica y cualquier servicio externo. El propietario despliega a mano siguiendo el [runbook](agent/RUNBOOK.md#actualización-en-cpanel).

Cada tarea sigue el formato **Problema** · **Dónde** · **Cómo** · **Pruebas** · **Terminado cuando**.

## Línea base

Lighthouse sobre https://www.blandskron.com/, medido por el propietario el 6 de diciembre de 2026:

| Categoría | Resultado | Qué lo explica, verificado en el sitio | Tareas |
| --- | --- | --- | --- |
| Performance | 97 | Imágenes del hero de 1406 × 1875 px cargadas en diferido; logo PNG de 2531 × 524 px mostrado a 155 × 32 px; Google Fonts externo. | 2, 14 |
| Accessibility | 93 | Los enlaces de GitHub y LinkedIn del pie solo contienen un SVG y no tienen nombre accesible. | 1 |
| Best Practices | 77 | GA4 y Clarity crean cookies de terceros sin consentimiento; `apple-touch-icon` es un `.ico`. | 3, 14 |
| SEO | 100 | Sin acciones; mantener. | — |
| Agentic Browsing | 2/3 | Cuentan tres auditorías: árbol de accesibilidad, estabilidad visual (CLS) y `llms.txt`. La que falla es casi seguro el árbol de accesibilidad, por los mismos enlaces sin nombre. Las auditorías WebMCP no cuentan mientras el sitio no declare herramientas. | 1, 5–8 |

> Pendiente de confirmar: el informe de Lighthouse no se ejecutó desde el repositorio. Tras cerrar la tarea 1, el propietario vuelve a medir y anota aquí la nueva línea base.

## Lo que ya existe para agentes

No dupliques estas piezas: amplíalas.

| Recurso | Ruta | Fuente |
| --- | --- | --- |
| Índice para modelos | `/llms.txt` y `/llm.txt` (mismo contenido) | [views.py](../blandskron/landing/views.py), función `llm_txt` |
| Manifiesto editorial | `/.well-known/blandskron-editorial.json`, enlazado con `<link rel="service-desc">` | [urls.py](../blandskron/blandskron/urls.py) |
| API REST y MCP del agente editorial | `/api/editorial/v1/`, `/mcp` (con clave bearer) | [editorial_api.py](../blandskron/blog/editorial_api.py) |
| Esquema del borrador | `/editorial/draft.schema.json` | [drafts.v1.schema.json](../blandskron/blog/schemas/drafts.v1.schema.json) |
| Descubrimiento clásico | `/sitemap.xml`, `/robots.txt`, `/blog/rss.xml`, `/blog/atom.xml`, JSON-LD por página | [views.py](../blandskron/landing/views.py), [_head.html](../blandskron/templates/partials/_head.html) |

## Pendiente

### Prioridad alta

- [ ] **1. Nombre accesible en los iconos sociales del pie.**
  - **Problema:** en el pie de la portada, los enlaces a GitHub y LinkedIn solo contienen un `<svg>`. Lectores de pantalla y agentes los ven como «enlace» sin nombre. Es la causa más probable del 93 en accesibilidad y del 2/3 en Agentic Browsing.
  - **Dónde:** [_footer.html](../blandskron/templates/landing/partials/_footer.html), los dos `<a>` con clase `w-10 h-10` (líneas ~155 y ~188). Los botones equivalentes de [_about.html](../blandskron/templates/landing/partials/_about.html) (línea ~68) ya lo hacen bien con `aria-label` y `rel="me noopener noreferrer"`.
  - **Cómo:** añade `aria-label="GitHub"` y `aria-label="LinkedIn"`, marca el `<svg>` con `aria-hidden="true" focusable="false"` y usa `rel="me noopener noreferrer"` como en `_about.html`. Revisa con el navegador que ningún otro `a`, `button` o campo visible quede sin nombre (por ejemplo con `document.querySelectorAll('a,button')` filtrando los que no tienen texto ni `aria-label`).
  - **Pruebas:** en [landing/tests.py](../blandskron/landing/tests.py), comprueba que la portada no contiene enlaces externos de iconos sin `aria-label`.
  - **Terminado cuando** ningún control interactivo de la portada carece de nombre accesible y Lighthouse marca la auditoría de nombres de enlace en verde.

- [ ] **2. Imágenes del hero con carga prioritaria.**
  - **Problema:** `img1`, `img2` e `img3` están en la primera pantalla pero usan `loading="lazy"`. Miden 1406 × 1875 px, pesan entre 568 y 712 KB y se muestran a 170–450 px de ancho, así que al cargar se ven tarjetas vacías.
  - **Dónde:** [_hero.html](../blandskron/templates/landing/partials/_hero.html) líneas ~106–112. [_about.html](../blandskron/templates/landing/partials/_about.html) línea ~13 usa `img1` más abajo y puede seguir en diferido. Originales en `blandskron/static/img/`.
  - **Cómo:** genera con Pillow (ya está en `requirements.txt`) versiones WebP de 480 y 900 px de ancho (`img1-480.webp`, `img1-900.webp`, etc.) y súbelas al repositorio. En el hero, quita `loading="lazy"`, añade `fetchpriority="high"` solo a la imagen principal (`img2`), y usa `srcset` con ambos tamaños y `sizes` acordes al diseño. Corrige `width` y `height` a la proporción real 3:4 para evitar saltos de diseño. Ejecuta `collectstatic`.
  - **Pruebas:** comprueba en la plantilla renderizada que las imágenes del hero no llevan `loading="lazy"` y declaran `srcset`.
  - **Terminado cuando** la primera pantalla no muestra tarjetas vacías y las tres imágenes del hero suman menos de 400 KB en un ancho de 375 px.

- [ ] **3. Analítica solo con consentimiento.**
  - **Problema:** [analytics.js](../blandskron/static/js/analytics.js) carga GA4 (`G-XS616SHMD7` y `G-0HTRJHD9N0`) y Microsoft Clarity (`u59txxo2oo`) al entrar. Se crean `_ga`, `_ga_XS616SHMD7`, `_ga_0HTRJHD9N0`, `_clck` y `_clsk` sin aviso. Lighthouse lo penaliza en Best Practices por cookies de terceros.
  - **Dónde:** [analytics.js](../blandskron/static/js/analytics.js); se incluye en [_scripts.html](../blandskron/templates/partials/_scripts.html) línea 3. El aviso va como parcial nuevo en `blandskron/templates/partials/` incluido desde [base.html](../blandskron/templates/base.html). El enlace para cambiar la elección va en [_footer.html](../blandskron/templates/landing/partials/_footer.html) y [_footerMini.html](../blandskron/templates/landing/partials/_footerMini.html).
  - **Cómo:** envuelve el código actual en una función `loadAnalytics()` que solo se ejecuta si `localStorage["blandskron-consent"] === "granted"`. Añade un aviso en HTML con botones «Aceptar» y «Rechazar» y estilos en `static/css/site.css`, sin atributos `style` ni `onclick`, porque la CSP los bloquea. Los listeners van en `analytics.js`. Al rechazar no se carga nada. Un botón «Preferencias de cookies» en el pie vuelve a mostrar el aviso. Con el aviso abierto el foco debe quedar accesible por teclado y no debe cubrir el contenido principal en móvil.
  - **Decisión del propietario:** confirmar si las dos propiedades de GA4 siguen siendo necesarias; si no, elimina una del script y de la CSP en [security.py](../blandskron/blandskron/security.py) si cambia algún dominio.
  - **Pruebas:** que la portada incluya el aviso y que `analytics.js` siga sirviéndose. Comprobación manual en el navegador: una sesión nueva no tiene cookies `_ga` ni `_cl*` hasta aceptar.
  - **Terminado cuando** una visita nueva no crea cookies de analítica hasta aceptar y la elección se puede cambiar desde el pie. Actualiza la tarea 21 con el texto legal.

- [ ] **4. Redirección de `blandskron.com` a `www`.**
  - **Problema:** `https://blandskron.com/` responde 200 con el mismo contenido que `https://www.blandskron.com/`, aunque la canónica, el sitemap y `og:url` usan `www`. Además la API editorial devuelve 403 en el host sin `www`, lo que confunde a los agentes.
  - **Dónde:** middleware nuevo en [security.py](../blandskron/blandskron/security.py) (o un módulo `blandskron/blandskron/middleware.py`) registrado en `MIDDLEWARE` de [settings.py](../blandskron/blandskron/settings.py) justo después de `SecurityMiddleware`. El host canónico ya está en `SITE_URL` de [seo.py](../blandskron/blandskron/seo.py).
  - **Cómo:** si `request.get_host()` es exactamente `blandskron.com`, redirige a `https://www.blandskron.com` + `request.get_full_path()`. Usa 301 para GET y HEAD y 308 para el resto, para conservar el método. No toques `localhost`, `127.0.0.1` ni `testserver`. Deja la regla configurable a partir de `SITE_URL` para no duplicar el dominio.
  - **Pruebas:** en [landing/tests.py](../blandskron/landing/tests.py), con `override_settings(ALLOWED_HOSTS=[...])`: GET con ruta y consulta → 301 con la misma ruta; POST → 308; host `www` → 200; `localhost` → sin redirección.
  - **Terminado cuando** cualquier URL sin `www` redirige a su equivalente con `www`. Documenta en [RUNBOOK.md](agent/RUNBOOK.md) que los clientes de la API deben usar `www`, porque muchos clientes descartan `Authorization` al seguir una redirección.

### Agentes de IA

Objetivo: que un agente entienda en una sola lectura quién es Blandskron, qué proyectos publica, cómo leer el contenido y cómo interactuar, sin raspar HTML.

- [ ] **5. `llms.txt` completo y generado desde los datos.**
  - **Problema:** [views.py](../blandskron/landing/views.py) (`llm_txt`, línea ~356) escribe el texto a mano. Solo enlaza el proyecto Agnara, aunque el registro tiene siete. No enlaza capacidades, credenciales, artículos, feeds ni sitemap. La URL de contacto y el dominio están repetidos como literales.
  - **Dónde:** `llm_txt` en [views.py](../blandskron/landing/views.py); proyectos en `PROJECTS` de [portfolio.py](../blandskron/landing/portfolio.py); capacidades y artículos en sus vistas; `SITE_URL` en [seo.py](../blandskron/blandskron/seo.py).
  - **Cómo:** convierte la respuesta en una plantilla `templates/llms.txt` que respete el formato de [llmstxt.org](https://llmstxt.org/): H1, cita de resumen, secciones H2 con listas `- [Título](URL): descripción`. Incluye estas secciones:
    - Proyectos (todos los de `PROJECTS`, con estado y resumen).
    - Capacidades.
    - Últimos artículos publicados (hasta 20, desde `Post` público).
    - Credenciales (`/credenciales/`).
    - Para agentes (manifiesto editorial, MCP, esquema, sitemap, RSS y Atom).
    - Contacto y legales.
    - Una sección `## Optional` con lo secundario.
    Usa URLs absolutas con `SITE_URL`. Mantén `/llm.txt` como alias.
  - **Pruebas:** amplía `test_robots_and_llm_files_are_public_text` en [landing/tests.py](../blandskron/landing/tests.py) para comprobar el H1, que aparecen todos los slugs de `PROJECTS` y que no aparecen artículos archivados ni borradores.
  - **Terminado cuando** `/llms.txt` lista todo el contenido público relevante y se actualiza solo al publicar un artículo o añadir un proyecto.

- [ ] **6. Contenido en Markdown para agentes.**
  - **Problema:** los artículos ya se guardan en Markdown (`Post`), pero un agente solo puede leer el HTML completo, con menú, pie y scripts.
  - **Dónde:** [blog/urls.py](../blandskron/blog/urls.py), [blog/views.py](../blandskron/blog/views.py) y [landing/urls.py](../blandskron/landing/urls.py).
  - **Cómo:**
    - Añade `/blog/<slug>.md`, que devuelve `text/markdown; charset=utf-8` con un encabezado de metadatos (título, autor, fecha, URL canónica) y el Markdown público. Aplica las mismas reglas de visibilidad que `post_detail`: nada de borradores, archivados ni medios privados.
    - Declara la ruta antes de `<slug:slug>/`.
    - En el HTML del artículo añade `<link rel="alternate" type="text/markdown" href="...">`.
    - Añade `/llms-full.txt` con el resumen de cada proyecto y el texto de los artículos públicos, con un tope razonable (por ejemplo, los 20 más recientes) y enlázalo desde `llms.txt`.
  - **Pruebas:** en [blog/test_public_seo.py](../blandskron/blog/test_public_seo.py): un artículo público responde en `.md`, uno archivado o un borrador da 404, y el `<link rel="alternate">` aparece en el detalle.
  - **Terminado cuando** un agente puede obtener cualquier artículo público en Markdown limpio con una sola petición.

- [ ] **7. Formularios descritos para agentes (WebMCP declarativo).**
  - **Problema:** el sitio tiene dos formularios: contacto en [_contact.html](../blandskron/templates/landing/partials/_contact.html) (línea ~153) y búsqueda del blog en [list.html](../blandskron/templates/blog/list.html) (línea ~26). Un agente en el navegador tiene que adivinar qué hacen. WebMCP permite describirlos como herramientas, y Lighthouse las audita (`webmcp-form-coverage`, `webmcp-schema-validity`).
  - **Dónde:** esas dos plantillas y los widgets del formulario en [landing/forms.py](../blandskron/landing/forms.py).
  - **Cómo:** WebMCP es experimental; antes de implementar, confirma los nombres de atributo vigentes en la [especificación de WebMCP](https://github.com/webmachinelearning/webmcp). A diciembre de 2026 son:
    - `toolname` y `tooldescription` en el `<form>`.
    - `toolparamdescription` en cada campo con `name`.
    Para la búsqueda: `toolname="search_blog"`. Para el contacto: `toolname="send_contact_message"` y una descripción que explique que una persona responde por correo.
    - No uses envío automático en el contacto: la persona debe pulsar el botón.
    - Excluye del esquema los campos ocultos `csrfmiddlewaretoken` y `website` (trampa antispam).
    - No añadas JavaScript: son atributos HTML y la CSP no cambia.
  - **Pruebas:** que las plantillas renderizadas contienen `toolname` únicos y que cada campo visible tiene `name` y descripción.
  - **Terminado cuando** los dos formularios declaran herramienta, descripción y parámetros, y la auditoría de esquema WebMCP de Lighthouse pasa en un Chrome con WebMCP activo.

- [ ] **8. Catálogo de recursos para agentes.**
  - **Problema:** un agente que llega a la portada no tiene un único documento que le diga qué ofrece el sitio. Existe `service-desc` hacia el manifiesto editorial, pero solo cubre la escritura de artículos. Lighthouse 13.5 audita `/.well-known/ai-catalog.json` si existe.
  - **Dónde:** rutas nuevas en [urls.py](../blandskron/blandskron/urls.py), vista junto a `editorial_manifest`, enlace en [_head.html](../blandskron/templates/partials/_head.html).
  - **Cómo:** primero verifica la especificación vigente de ARD (Agent Resource Discovery). La versión que leía Lighthouse en 2026 usa `/.well-known/ai-catalog.json` con `rel="ai-catalog"`, y la especificación más reciente usa `/.well-known/ard.json` con `rel="ard"`. Si sigue así:
    - Sirve el mismo JSON en ambas rutas.
    - Añade una sola etiqueta `<link rel="ard ai-catalog" type="application/json" href="/.well-known/ard.json">`.
    - Lista `llms.txt`, `llms-full.txt`, el sitemap, los feeds, el manifiesto editorial y el endpoint MCP (indicando que requiere clave).
    - Genera las URLs desde `SITE_URL` y las rutas con `reverse()`.
    - No añadas directivas desconocidas a `robots.txt`: la auditoría SEO de Lighthouse las marca como error.
  - **Pruebas:** que ambas rutas devuelven JSON válido con las mismas URLs y que las URLs listadas responden 200 en el cliente de pruebas, salvo `/mcp`, que responde 401 sin clave.
  - **Terminado cuando** el catálogo valida contra la especificación y Lighthouse no marca errores en la auditoría del catálogo.

- [ ] **9. Política explícita para rastreadores de IA.**
  - **Problema:** `robots.txt` permite todo (`User-agent: *`, `Allow: /`) y no expresa ninguna preferencia sobre entrenamiento o respuesta con IA.
  - **Dónde:** la vista de `robots.txt` en [views.py](../blandskron/landing/views.py) (línea ~345) y su prueba en [landing/tests.py](../blandskron/landing/tests.py).
  - **Cómo:** según la decisión, añade bloques `User-agent` para los rastreadores elegidos (por ejemplo `GPTBot`, `ClaudeBot`, `PerplexityBot`, `Google-Extended`) con `Allow` o `Disallow`. Mantén `Disallow: /blandskron-panel/` y la línea `Sitemap`. Usa solo directivas estándar para no romper el 100 en SEO.
  - **Decisión del propietario:** permitir búsqueda y respuesta con IA (recomendado para la visibilidad del sitio) y decidir si se permite el entrenamiento.
  - **Terminado cuando** `robots.txt` refleja la decisión y Lighthouse sigue dando 100 en SEO.

- [ ] **10. Datos estructurados de persona y empresa.**
  - **Problema:** [views.py](../blandskron/landing/views.py) (línea ~32) declara `Person` con `jobTitle: "Software Engineer"` en inglés y `sameAs` hacia GitHub y LinkedIn. No hay `@id` estables, no hay `Organization` para Blandskron SpA ni `WebSite`, y los `SoftwareSourceCode` (línea ~184) no apuntan a su autor. Los agentes y buscadores no pueden unir persona, empresa y proyectos.
  - **Dónde:** el diccionario de JSON-LD en [views.py](../blandskron/landing/views.py); los artículos en [blog/views.py](../blandskron/blog/views.py).
  - **Cómo:**
    - Define `@id` fijos (`{SITE_URL}/#person`, `{SITE_URL}/#organization`, `{SITE_URL}/#website`).
    - Une los nodos con `worksFor` y `founder` según corresponda, `publisher` en `WebSite`, y `author: {"@id": ".../#person"}` en proyectos y artículos.
    - Añade el cargo en español y los perfiles oficiales en `sameAs`. Corrige `https://github.com/Blandskron` a la URL canónica en minúsculas que usan las plantillas.
  - **Decisión del propietario:** cargo, relación con Blandskron SpA y perfiles oficiales (por ejemplo PyPI).
  - **Pruebas:** en [blog/test_public_seo.py](../blandskron/blog/test_public_seo.py) y [landing/tests.py](../blandskron/landing/tests.py), que el JSON-LD parsea y que los `@id` referenciados existen.
  - **Terminado cuando** el JSON-LD de la portada, las fichas y los artículos forma un solo grafo enlazado y la prueba de resultados enriquecidos no muestra errores.

### Prioridad media

- [ ] **11. Animaciones de aparición sin pantallas vacías.**
  - **Problema:** [site.js](../blandskron/static/js/site.js) (línea ~130) revela secciones con `IntersectionObserver` y `rootMargin: "0px 0px -36px 0px"`. Con desplazamiento rápido o en una captura de página completa quedan bloques en negro.
  - **Dónde:** [site.js](../blandskron/static/js/site.js) y la clase de estado en `static/css/site.css`.
  - **Cómo:**
    - Cambia el margen a uno positivo (por ejemplo `"0px 0px 200px 0px"`) para revelar antes de entrar en pantalla.
    - Acorta la transición.
    - Añade una salvaguarda: al recibir `load`, o pasado un tiempo, marca visibles todos los bloques pendientes.
    - Respeta `prefers-reduced-motion`, que ya está contemplado.
  - **Terminado cuando** un desplazamiento rápido y una captura de página completa no muestran secciones vacías.

- [ ] **12. Pie de página unificado.**
  - **Problema:** [_footerMini.html](../blandskron/templates/landing/partials/_footerMini.html) (línea ~9), usado en fichas, capacidades, credenciales, blog y páginas legales, conserva el texto comercial antiguo («transformación digital de empresas… microservicios, Docker, CI/CD»).
  - **Cómo:** mueve el texto de presentación a un único parcial o variable compartida y úsalo en [_footer.html](../blandskron/templates/landing/partials/_footer.html) y en `_footerMini.html`.
  - **Decisión del propietario:** el texto de presentación.
  - **Terminado cuando** ambos pies muestran el mismo texto desde una sola fuente.

- [ ] **13. Cabecera `Permissions-Policy`.**
  - **Problema:** el sitio envía HSTS, CSP, `X-Frame-Options`, `nosniff` y `Referrer-Policy`, pero no `Permissions-Policy`.
  - **Dónde:** `SecurityHeadersMiddleware` en [security.py](../blandskron/blandskron/security.py); prueba junto a las de cabeceras en [landing/test_integration.py](../blandskron/landing/test_integration.py).
  - **Cómo:** añade `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()` y cualquier otra API que el sitio no use. No bloquees APIs que use una tarea de este roadmap.
  - **Terminado cuando** la cabecera aparece en todas las respuestas HTML y la prueba la verifica.

- [ ] **14. Iconos, logo y fuentes ligeros.**
  - **Problema:**
    - `apple-touch-icon` apunta a un `.ico` en [_head.html](../blandskron/templates/partials/_head.html) (línea ~47); iOS espera un PNG de 180 × 180.
    - El logo `logo.png` mide 2531 × 524 px y se muestra a 155–193 px de ancho.
    - Poppins se carga desde Google Fonts, lo que añade dos orígenes de terceros y envía la IP de cada visita a Google.
  - **Dónde:** `blandskron/static/img/`, [_head.html](../blandskron/templates/partials/_head.html) líneas ~47–50 y la CSP en [security.py](../blandskron/blandskron/security.py).
  - **Cómo:**
    - Genera con Pillow `apple-touch-icon.png` (180 × 180) y `logo-400.png` (o un SVG si existe el original vectorial), y usa `srcset` en el logo.
    - Sirve Poppins WOFF2 desde `static/fonts/` (licencia OFL) con `@font-face` y `font-display: swap`, solo con los pesos usados.
    - Retira `fonts.googleapis.com` y `fonts.gstatic.com` del `<head>` y de la CSP.
  - **Terminado cuando** no hay peticiones a Google Fonts, el logo pesa menos de 10 KB en pantalla y el icono táctil es PNG.

- [ ] **15. Encabezados y textos de la portada.**
  - **Problema:**
    - En [_certifications.html](../blandskron/templates/landing/partials/_certifications.html) (línea ~109) el H3 dice solo «Formación basada en».
    - En [_about.html](../blandskron/templates/landing/partials/_about.html) (línea ~27) el H2 repite «Bastián Landskron», que ya es el H1.
    - El título de la página mezcla idiomas («Software Engineering, IA y Open Source»).
  - **Cómo:** completa el H3 (por ejemplo «Formación basada en estándares internacionales» o el texto que apruebe el propietario), cambia el H2 por «Sobre mí» y unifica el idioma del título en `landing/views.py` y de las etiquetas visibles.
  - **Terminado cuando** la jerarquía de encabezados es única y descriptiva en toda la portada.

- [ ] **16. Estados de proyecto comprensibles.**
  - **Problema:** en [portfolio.py](../blandskron/landing/portfolio.py), «Candidato Community» (KronFlow, línea ~62) y «Piloto local» (KronShield, línea ~77) no se entienden fuera del proyecto.
  - **Cómo:** usa un conjunto cerrado de etiquetas («Publicado», «Beta pública», «En piloto», «En desarrollo») y deja el detalle en la ficha. Si se añade un campo de detalle al `Project`, actualiza [DATA_SCHEMA.md](agent/DATA_SCHEMA.md).
  - **Terminado cuando** todos los proyectos usan una etiqueta del conjunto y las fichas conservan el detalle.

### Contenido

Estas tareas necesitan textos, datos o criterio del propietario antes de empezar.

- [ ] **17. Portada más corta y proyectos antes.** La portada mide 11 259 px a 1024 px de ancho y los proyectos son la séptima sección. Van después del hero, «Sobre mí», servicios, formación, «Cómo trabajo» ([_why.html](../blandskron/templates/landing/partials/_why.html)) y «Dónde me interesa colaborar» ([_partners.html](../blandskron/templates/landing/partials/_partners.html)). Fusiona esas dos en un bloque breve y sube [_projects.html](../blandskron/templates/landing/partials/_projects.html) tras la presentación; el orden está en `templates/landing/index.html`. **Decisión del propietario:** qué se conserva.
- [ ] **18. Llamado a la acción alineado con el contacto.** El botón principal de [_header.html](../blandskron/templates/landing/partials/_header.html) dice «Solicitar Asesoría», pero los temas de [_contact.html](../blandskron/templates/landing/partials/_contact.html) ofrecen colaboraciones open source, oportunidades profesionales, conferencias e investigación. Elige un mensaje coherente o separa contacto comercial de colaboraciones. **Decisión del propietario.**
- [ ] **19. Métricas verificables.** El carrusel del hero muestra «6 proyectos», «1 framework Python», «2 programas académicos en curso», «2026 ponencia en PyCon Chile» y «Chile». Reemplázalas por cifras con fuente, como versiones publicadas, descargas o personas formadas. El carrusel ya se puede pausar con el puntero o con foco y Espacio. **Decisión del propietario:** datos.
- [ ] **20. Fichas de proyecto más completas.** Añade a cada `Project` de [portfolio.py](../blandskron/landing/portfolio.py), cuando exista, la licencia, la fecha de la última versión, una instalación rápida y el enlace al paquete (PyPI o npm), sin duplicar la documentación del repositorio. Estos datos alimentan también el JSON-LD (tarea 10) y `llms.txt` (tarea 5). **Decisión del propietario:** datos de cada proyecto.
- [ ] **21. Política de cookies y privacidad al día.** La [política de cookies](../blandskron/templates/landing/legal/cookies.html) es genérica y no nombra GA4, Clarity ni sus cookies. Las cuatro páginas de `templates/landing/legal/` indican «marzo de 2026». Lista las cookies reales con finalidad y duración, describe el consentimiento de la tarea 3 y actualiza la fecha. **Decisión del propietario:** revisión del texto legal.

## En curso

_Sin tareas en curso._

## Terminado

_Sin tareas terminadas._
