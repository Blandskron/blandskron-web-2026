# Roadmap — Blandskron

Mejoras para la versión publicada el 6 de diciembre de 2026. Cada tarea se verificó contra el código y contra https://www.blandskron.com antes de incluirla. Solo incluye trabajo que se resuelve dentro del repositorio; cPanel, DNS y servicios externos los gestiona el propietario de forma manual. Las tareas marcadas con **Decisión del propietario** necesitan su texto o sus datos antes de empezar.

## Pendiente

### Prioridad alta

- [ ] **1. Imágenes del hero con carga prioritaria.** En [_hero.html](../blandskron/templates/landing/partials/_hero.html), `img1`, `img2` e `img3` usan `loading="lazy"` aunque están en la primera pantalla. Miden 1406 × 1875 px y pesan entre 568 y 712 KB, y se muestran a 300–400 px. Al cargar se ven las tarjetas vacías. Quitar `lazy`, añadir `fetchpriority="high"` a la principal y generar versiones de unos 900 px con `srcset` y `sizes`. Revisar también `img1` en [_about.html](../blandskron/templates/landing/partials/_about.html). **Terminado cuando** la primera pantalla no muestra tarjetas vacías y las tres imágenes suman menos de 400 KB en móvil.
- [ ] **2. Analítica solo con consentimiento.** [analytics.js](../blandskron/static/js/analytics.js) carga GA4 y Microsoft Clarity siempre: al entrar se crean `_ga`, `_ga_XS616SHMD7`, `_ga_0HTRJHD9N0`, `_clck` y `_clsk` sin aviso. Añadir un aviso ligero, sin scripts ni estilos inline por la CSP, que cargue la analítica solo tras aceptar, recuerde la elección y permita cambiarla desde el pie. **Decisión del propietario:** confirmar si las dos propiedades de GA4 siguen siendo necesarias. **Terminado cuando** una visita nueva no crea cookies de analítica hasta aceptar.
- [ ] **3. Redirección de `blandskron.com` a `www`.** `https://blandskron.com/` responde 200 con el mismo contenido que `https://www.blandskron.com/`, aunque la canónica, el sitemap y `og:url` apuntan a `www`. Añadir en Django una redirección permanente para el host sin `www` que conserve la ruta y la consulta (301 para GET y HEAD, 308 para el resto), con pruebas. No depende de cPanel. **Terminado cuando** cualquier URL sin `www` redirige a su equivalente con `www`.

### Prioridad media

- [ ] **4. Animaciones de aparición sin pantallas vacías.** [site.js](../blandskron/static/js/site.js) revela las secciones con `IntersectionObserver` y `rootMargin: "0px 0px -36px 0px"`; al desplazarse rápido o al capturar la página quedan bloques en negro. Activar la aparición antes con un margen positivo, acortar la transición y garantizar que el contenido quede visible si el observador no se dispara. **Terminado cuando** un desplazamiento rápido y una captura de página completa no muestran secciones vacías.
- [ ] **5. Pie de página unificado.** [_footerMini.html](../blandskron/templates/landing/partials/_footerMini.html), usado en fichas, capacidades, credenciales, blog y páginas legales, conserva el texto comercial anterior («transformación digital de empresas… microservicios, Docker, CI/CD»). Alinearlo con la identidad de la portada y compartir el texto entre ambos pies. **Decisión del propietario:** texto de presentación.
- [ ] **6. Cabecera `Permissions-Policy`.** El sitio envía HSTS, CSP, `X-Frame-Options`, `nosniff` y `Referrer-Policy`, pero no `Permissions-Policy`. Añadirla en [security.py](../blandskron/blandskron/security.py) desactivando cámara, micrófono, geolocalización y demás APIs que el sitio no usa, con prueba.
- [ ] **7. Vista previa al compartir.** [_head.html](../blandskron/templates/partials/_head.html) declara `twitter:card` como `summary` y usa un retrato WebP como `og:image` por defecto. Crear una imagen JPG de 1200 × 630, usarla por defecto y cambiar a `summary_large_image`. **Terminado cuando** LinkedIn y WhatsApp muestran la tarjeta grande.
- [ ] **8. Encabezados y textos de la portada.** En [_certifications.html](../blandskron/templates/landing/partials/_certifications.html) el H3 dice solo «Formación basada en». En [_about.html](../blandskron/templates/landing/partials/_about.html) el H2 repite «Bastián Landskron», que ya es el H1. El título de la página mezcla idiomas («Software Engineering, IA y Open Source»). Completar el H3, cambiar el H2 por «Sobre mí» y unificar el idioma de títulos y etiquetas.
- [ ] **9. Datos estructurados de persona y empresa.** [views.py](../blandskron/landing/views.py) declara `jobTitle: "Software Engineer"` y no relaciona la persona con Blandskron SpA. Enlazar `Person`, `Organization` y `WebSite` con `@id`, añadir el cargo y `sameAs` hacia GitHub, LinkedIn y PyPI, y relacionar los proyectos (`SoftwareSourceCode`) con su autor. **Decisión del propietario:** cargo y perfiles oficiales.
- [ ] **10. Estados de proyecto comprensibles.** En [portfolio.py](../blandskron/landing/portfolio.py), «Candidato Community» (KronFlow) y «Piloto local» (KronShield) no se entienden fuera del proyecto. Usar etiquetas como «Beta pública», «En piloto» o «En desarrollo», manteniendo el detalle en la ficha.

### Contenido

- [ ] **11. Portada más corta y proyectos antes.** La portada mide 11 259 px a 1024 px de ancho y los proyectos son la séptima sección, después del hero, «Sobre mí», servicios, formación, «Cómo trabajo» y «Dónde me interesa colaborar». Fusionar «Cómo trabajo» y «Dónde me interesa colaborar» en un bloque breve y subir los proyectos tras la presentación. **Decisión del propietario:** qué se conserva.
- [ ] **12. Llamado a la acción alineado con el contacto.** El botón principal dice «Solicitar Asesoría», pero el formulario ofrece colaboraciones open source, oportunidades profesionales, conferencias e investigación. Elegir un mensaje coherente o separar contacto comercial de colaboraciones. **Decisión del propietario.**
- [ ] **13. Métricas verificables.** El carrusel muestra «6 proyectos», «1 framework Python», «2 programas académicos en curso», «2026 ponencia en PyCon Chile» y «Chile». Reemplazarlas por cifras con fuente, como versiones publicadas, descargas o personas formadas. El carrusel ya se puede pausar con el puntero o con foco y Espacio. **Decisión del propietario:** datos.
- [ ] **14. Fichas de proyecto más completas.** Añadir a cada ficha de [portfolio.py](../blandskron/landing/portfolio.py), cuando exista, la licencia, la fecha de la última versión, una instalación rápida y el enlace al paquete (PyPI o npm), sin duplicar la documentación del repositorio.
- [ ] **15. Política de cookies y privacidad al día.** La [política de cookies](../blandskron/templates/landing/legal/cookies.html) es genérica y no nombra GA4, Clarity ni sus cookies; las páginas legales indican «marzo de 2026». Listar las cookies reales con su finalidad y duración, describir el consentimiento de la tarea 2 y actualizar la fecha. **Decisión del propietario:** revisión del texto legal.

## En curso

_Sin tareas en curso._

## Terminado

_Sin tareas terminadas._
