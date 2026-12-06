---
name: blandskron-design-system
description: Conserva y verifica el sistema de diseño de Blandskron al editar o revisar CSS, plantillas Django y componentes visuales de portada, fichas, blog, formularios o páginas legales. Úsala para cambios de tokens, responsive, accesibilidad o tema.
---

# Sistema de diseño de Blandskron

Toma como referencia el tema oscuro aprobado. Lee [los contratos de componentes](../../../docs/ROADMAP.md#contratos-de-componentes-del-ciclo-1), inspecciona el componente y registra por separado la revisión de referencia y la candidata. `ad75368` es la referencia histórica del primer ciclo visual. Para cambios posteriores, usa la última revisión visual aceptada.

## Identificar y reutilizar

- Busca primitivas y tokens semánticos y de componente en [core.css](../../../blandskron/static/css/core.css) y sus aplicaciones en [site.css](../../../blandskron/static/css/site.css). Conserva Poppins, el ritmo de 0,25 rem, el negro `#0F0F0F`, los violetas de marca y los degradados en sus roles actuales.
- Recorre la plantilla y su herencia para ubicar variantes y reglas responsive. Reutiliza el [separador común](../../../blandskron/templates/landing/partials/_section-separator.html) donde se repita ese separador. Consulta [intro.css](../../../blandskron/static/css/intro.css) para la entrada y [blog-code.css](../../../blandskron/static/css/blog-code.css) para los bloques de código.
- Distingue las familias de tarjetas por superficie, borde, contraste, sombra, espaciado y hover. Comparte un token cuando coincidan su valor calculado y su función. En una migración de tokens, conserva el blanco al 8 % del hover de `.icon-btn` y el borde violeta claro al 65 % del foco de teclado de los enlaces legales del pie.
- Conserva las rutas, las anclas, los controles de teclado y el movimiento reducido. Los enlaces internos navegan en la misma pestaña y los externos abren otra. El tema claro es una tarea propia y reutiliza la geometría y los componentes actuales.

## Verificar en navegador

- Sirve la referencia y la candidata con los mismos datos, fuentes, tamaños y preferencias de movimiento. Compara en Chrome el componente afectado y los lugares que lo reutilizan. Para cambios globales, incluye portada, ficha, listado, artículo, formulario con error y páginas legales.
- Para cambios transversales, revisa 390, 768, 1024 y 1440 px. Comprueba ambos lados del breakpoint afectado y 320 px si cambia el reflow. Activa estado normal, hover, foco mediante Tab, activo, error y deshabilitado según corresponda.
- Compara capturas y valores calculados de texto, fondos, bordes, `outline`, sombras, dimensiones y separación. Comprueba que los bordes de las tarjetas sigan visibles y que el foco se distinga del hover. Documenta las diferencias de contraste o movimiento que exija la tarea.
- Registra revisión de referencia, rutas, tamaños, estados, diferencias y comprobaciones pendientes. Conserva el estado del roadmap cuando la evidencia cubra solo parte del criterio acordado. Si cambian estáticos, ejecuta `collectstatic` según el [runbook](../../../docs/agent/RUNBOOK.md#docker-compose) y excluye `staticfiles/` del diff.
