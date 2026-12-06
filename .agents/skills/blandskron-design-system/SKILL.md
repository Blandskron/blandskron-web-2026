---
name: blandskron-design-system
description: Conserva y verifica el sistema de diseño de Blandskron al editar o revisar CSS, plantillas Django y componentes visuales de portada, fichas, blog, formularios o páginas legales. Úsala para cambios de tokens, responsive, accesibilidad o tema.
---

# Sistema de diseño de Blandskron

El sitio ofrece tema oscuro, tema claro y preferencia del sistema. Usa como referencia la última revisión visual aceptada y registra por separado la revisión de referencia y la candidata. `ad75368` es la referencia histórica del primer ciclo de tokens.

## Identificar y reutilizar

- Busca primitivas y tokens semánticos y de componente en [core.css](../../../blandskron/static/css/core.css), sus aplicaciones en [site.css](../../../blandskron/static/css/site.css) y la paleta clara en [theme.css](../../../blandskron/static/css/theme.css). El [selector de tema](../../../blandskron/static/js/theme.js) aplica la preferencia antes de la primera pintura. Conserva Poppins, el ritmo de 0,25 rem, el negro `#0F0F0F`, los violetas de marca y los degradados en sus roles actuales.
- Recorre la plantilla y su herencia para ubicar variantes y reglas responsive. Reutiliza el [separador común](../../../blandskron/templates/landing/partials/_section-separator.html) donde se repita ese separador. Consulta [intro.css](../../../blandskron/static/css/intro.css) para la entrada y [blog-code.css](../../../blandskron/static/css/blog-code.css) para los bloques de código.
- Distingue las familias de tarjetas por superficie, borde, contraste, sombra, espaciado y hover. Comparte un token cuando coincidan su valor calculado y su función.
- Conserva las rutas, las anclas, los controles de teclado y el movimiento reducido. Los enlaces internos navegan en la misma pestaña y los externos abren otra.

## Contratos de componentes

| Nivel | Componente | Contrato y estados |
| --- | --- | --- |
| Átomos | Botones, enlaces y campos | Mantener color, borde, tipografía y dimensiones de cada variante. El botón con icono conserva fondo blanco al 8 % en hover. El enlace legal del pie conserva el borde violeta claro al 65 % en foco de teclado. La navegación activa conserva su variante y los campos sus estilos de foco. |
| Moléculas | Tarjetas y separador | Las tarjetas conservan jerarquía de fondo, borde, radio, espaciado y hover según la familia. Portada, fichas y blog reutilizan el separador canónico con el mismo SVG y espaciado. |
| Organismos | Hero, formulario y cabecera | El marco del retrato conserva su geometría con el control deshabilitado. El formulario conserva el aviso de validación y la cabecera distingue el enlace activo y ofrece los controles Sistema, Claro y Oscuro. |
| Comportamiento | Entrada, métricas y WhatsApp | La entrada aparece una vez por sesión del navegador, solo al llegar a la portada desde fuera del sitio o al recargarla, y no aparece si la URL trae ancla. La ola sube en 7 s (`holdMs` en [intro.js](../../../blandskron/static/js/intro.js)), una duración aprobada por el propietario para que la animación se vea completa y con calma, y le sigue una salida breve. Con movimiento reducido muestra el logo estático y Escape la omite. El carrusel de métricas se pausa con puntero o foco y Espacio, y pasa a cuadrícula con movimiento reducido. El botón de WhatsApp mide 48 px y desactiva su pulso con movimiento reducido. El menú móvil cierra con Escape y respeta el foco. |

## Verificar en navegador

- Sirve la referencia y la candidata con los mismos datos, fuentes, tamaños y preferencias de movimiento. Compara el componente afectado y los lugares que lo reutilizan. Para cambios globales, incluye portada, ficha, listado, artículo, catálogo de credenciales, formulario con error y páginas legales, en ambos temas.
- Para cambios transversales, revisa 390, 768, 1024 y 1440 px. Comprueba ambos lados del breakpoint afectado y 320 px o zoom al 200 % si cambia el reflow. Activa estado normal, hover, foco mediante Tab, activo, error y deshabilitado según corresponda.
- Compara capturas y valores calculados de texto, fondos, bordes, `outline`, sombras, dimensiones y separación. Comprueba que los bordes de las tarjetas sigan visibles y que el foco se distinga del hover.
- Registra revisión de referencia, rutas, tamaños, estados y diferencias. Si cambian estáticos, ejecuta `collectstatic` según el [runbook](../../../docs/agent/RUNBOOK.md#docker-compose) y excluye `staticfiles/` del diff.
