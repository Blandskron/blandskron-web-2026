# Ciclo 1 — Contrato de borradores y permisos de staging

El agente del propietario puede crear, leer y editar los borradores que él mismo cree en staging. La credencial concede exclusivamente `draft:read` y `draft:write`. Django comprobará el permiso y el borrador afectado en cada solicitud. El servicio denegará publicar, programar, enviar a revisión, aprobar, archivar, restaurar, borrar y administrar usuarios, taxonomía o archivos. El propietario conserva el control sobre el flujo humano de revisión y publicación.

Este contrato especifica el piloto para los ciclos de implementación. El dominio y el cliente MCP se confirmarán según el [ciclo 0](../BLANDSKRON-2027-CICLO-0.md). [Plan editorial completo](../BLANDSKRON-2027-EDITORIAL.md)

El ciclo 2 incorpora el guard de Django y el comando de emisión y revocación. El ciclo 3 conecta el guard a los servicios persistentes. El ciclo 4 añade REST y permite al superadministrador emitir y revocar claves en el panel. REST llama a `create_draft`, `get_draft` y `update_draft`, que comprueban identidad, propiedad y estado. Un reintento conserva el contenido y la fecha de la revisión original, incluso si existe una posterior. [Servicios](../../blandskron/blog/drafts.py) · [Operación](../agent/RUNBOOK.md#credencial-editorial-de-staging) · [Almacenamiento](../agent/DATA_SCHEMA.md#almacenamiento-editorial-privado)

## Decisiones del piloto

| Decisión | Regla |
| --- | --- |
| Autoría y propiedad son datos distintos | Al crear, el servicio asigna `ownerPrincipalId` a partir de la identidad autenticada. El autor humano responsable se obtiene de la vinculación aprobada al conceder el permiso. Si falta esa vinculación, se rechaza la creación con `403 forbidden`. Los campos de escritura quedan limitados a lo que el contrato permite proponer. |
| Solo borradores propios y privados | Lectura y escritura requieren que coincidan entorno y propietario. El artículo debe tener un borrador activo en estado `draft` y carecer de historial de publicación. La autorización se vuelve a comprobar al guardar. Al transferir el borrador al flujo humano, se retira al agente el acceso al recurso. Un borrador visible que se haya bloqueado devuelve `409 draft_not_editable`. |
| Publicar es una transición independiente | Crear o editar solo cambia el puntero de la revisión de trabajo. La publicación humana exige `publication:publish` y una revisión aprobada. Los permisos del agente permanecen insuficientes incluso si un adaptador expone por error una ruta de publicación. La proyección pública, sitemap, feeds y búsquedas públicas solo consumen revisiones publicadas. |
| REST y MCP comparten autorización y validación | Ambos adaptadores llaman a los mismos servicios con la identidad efectiva, la operación y el recurso. Las herramientas descubiertas se limitan al principal autenticado. La autorización se verifica también al invocar la herramienta. |

## Credencial y permisos

| Acción | Agente con credencial válida | Propietario por sesión administrativa |
| --- | --- | --- |
| Crear un borrador | Sí, con `draft:write`. Identidad y autor asignados por el servidor. | Sí, por el flujo humano. |
| Recuperar la revisión de trabajo por ID | Sí, con `draft:read` y si es propietario del borrador. | Sí, con acceso administrativo al recurso. |
| Editar un borrador | Sí, con `draft:write`, propiedad y revisión esperada. | Sí, según el estado editorial. |
| Consultar borradores ajenos o editar artículos publicados | Denegado. | La edición de un artículo publicado sigue el flujo humano de revisión. |
| Enviar, aprobar, programar, publicar, archivar, restaurar o borrar | Denegado. El piloto tampoco concede administración editorial, medios, contacto o acceso al panel. | Permitido según la acción y el flujo humano. |
| Conceder y revocar credenciales | Denegado. | Sí. |

El propietario concede un principal individual con scopes, autor humano vinculado, entorno, audiencia del recurso y expiración. La aplicación valida el permiso vigente en cada solicitud y la revocación surte efecto desde la siguiente autorización. La credencial viaja en `Authorization: Bearer …` por HTTPS y se entrega por el canal seguro que defina el propietario. Si el cliente MCP necesita OAuth, se conserva la misma política y se añade descubrimiento y autorización conforme al perfil del cliente. Si REST y MCP son dos recursos OAuth, cada uno tiene su propia audiencia. El adaptador jamás reenvía un token a un servicio para el que no fue emitido. [Autorización MCP](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)

Cada escritura, repetición y denegación registra el resultado, principal cuando se conozca, canal, operación, identificador de solicitud y revisión cuando corresponda. Los registros omiten el bearer y el cuerpo del borrador. Las respuestas privadas, incluidos errores, llevan `Cache-Control: private, no-store`.

## Contratos REST y MCP

La [especificación OpenAPI 3.1.2](drafts.v1.openapi.json) describe REST. El [JSON Schema 2020-12](../../blandskron/blog/schemas/drafts.v1.schema.json) define el contenido y las envolturas para ambos adaptadores. El ID del artículo permanece estable. Cada edición efectiva crea una revisión inmutable con identificador propio y un número ascendente por artículo. Los IDs son opacos para el cliente. [Conexión MCP de staging](MCP-STAGING.md)

| Operación | REST bajo `/api/editorial/v1` | Herramienta MCP | Resultado |
| --- | --- | --- | --- |
| Crear | `POST /articles`, cuerpo `createDraft`, cabecera `Idempotency-Key` | `create_draft` con `{draft, idempotencyKey}` | REST `201` con `Location` apuntando a `/api/editorial/v1/articles/{articleId}/draft`, ETag fuerte y `draftView`. MCP devuelve `draftView` en `structuredContent`. |
| Leer | `GET /articles/{articleId}/draft` | `get_draft` con `{articleId}` | REST `200`, ETag y `draftView`. MCP devuelve `draftView`. |
| Editar | `PATCH /articles/{articleId}/draft`, cuerpo `draftChanges`, cabeceras `If-Match` e `Idempotency-Key` | `update_draft` con `{articleId, expectedRevision, idempotencyKey, changes}` | REST `200`, ETag y `draftView`. MCP devuelve `draftView`. |

- En REST, `POST` y `PATCH` usan `application/json`. El ETag adopta la forma `"r-<revisionId>"`. La edición envía exactamente el ETag fuerte obtenido en la lectura o la última escritura. En MCP envía el `revisionId` de esa misma respuesta en `expectedRevision`. Se rechazan ETags débiles, comodines y listas. Una revisión obsoleta exige volver a leer y decidir cómo aplicar el cambio.
- En MCP, `mcpCreateDraft`, `mcpGetDraft` y `mcpUpdateDraft` son las entradas y `draftView` es la salida exitosa. Incorporar los `$defs` necesarios al publicar `inputSchema` y `outputSchema` para que se resuelvan localmente. Marcar `get_draft` como lectura y ofrecer un bloque de texto con la salida para clientes que consuman texto. Una herramienta ausente devuelve error JSON-RPC `-32602`. Los errores de negocio de una herramienta registrada usan `isError: true` y transportan el problema como JSON en un bloque de texto. Una credencial inválida se rechaza en el transporte HTTP antes de despachar la herramienta. [Herramientas MCP](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) · [Precondiciones HTTP](https://www.rfc-editor.org/rfc/rfc9110#section-13)
- El campo `draft` de la respuesta contiene la revisión de trabajo. El servidor devuelve `language`, `tagIds` y `references` con los valores por defecto `es-CL`, `[]` y `[]` cuando se omiten al crear. Las propiedades opcionales borradas se omiten en la respuesta. `authorId`, `articleId`, `revisionId`, `state` y marcas de tiempo pertenecen a la respuesta.

### Campos y revisiones

La creación exige `schemaVersion: "1"`, título no vacío tras recorte y un objeto de contenido Markdown. Se admite contenido incompleto para trabajar en privado. El servicio acepta IDs de etiquetas y categorías existentes y comprueba la forma básica de las etiquetas de idioma, los IDs duplicados y los enlaces entre bloques y referencias. Imagen principal y bloques de imagen requieren el catálogo privado de medios y el servicio responde `422` cuando se proponen. La verificación editorial de fuentes y la aprobación de publicación pertenecen al flujo humano.

En edición, omitir un campo conserva su valor. `null` limpia `slug`, `summary`, `categoryId`, `hero`, `seo` y `aiAssistance`. `[]` limpia las listas. Cada campo presente reemplaza su valor completo, incluso `content` y `seo`. Los campos inesperados se rechazan con `422 invalid_draft`, incluidos `state`, `publishedAt`, `authorId`, `ownerPrincipalId`, `seo.noindex` y cualquier instrucción de publicar. Un cambio sin diferencias conserva la revisión. El slug propuesto permanece privado hasta que un humano publique y en ese momento se vuelve a comprobar su disponibilidad.

En cada escritura, la identidad, el entorno, los campos permitidos y la propiedad se comprueban antes de acceder al recurso o a un resultado guardado. El registro de idempotencia se identifica por entorno, principal, operación, recurso cuando exista y clave. La huella compara el JSON normalizado y, al editar, la revisión esperada. Dentro de la ventana de 24 horas propuesta para staging, repetir la misma clave y solicitud devuelve el resultado original si el permiso y el acceso al borrador siguen vigentes. Una clave con distinta carga o revisión devuelve `409 idempotency_conflict`. El servicio debe serializar las escrituras en concurrencia, guardar la revisión y el resultado de idempotencia en una transacción y emitir un único efecto. Antes de aceptar otra edición debe comprobar la revisión esperada dentro de esa transacción. Una revocación o transferencia del borrador también impide recuperar el resultado por repetición. Pasada la ventana, el cliente debe reconciliar la escritura antes de reintentar.

### Ejemplo válido

```json
{
  "schemaVersion": "1",
  "title": "Borrador sintético sobre índices",
  "content": {
    "format": "markdown",
    "markdown": "## Introducción\n\nEjemplo de staging."
  }
}
```

Para editar el resumen, REST envía `{"summary":"Resumen de prueba"}` como cuerpo del PATCH con el ETag recibido y una nueva clave. MCP envía el mismo objeto en `changes`, junto con `articleId`, `expectedRevision` e `idempotencyKey`. Si dos ediciones distintas parten de la misma revisión, solo una puede avanzar. El otro cliente recibe `revision_conflict`.

### Uso de REST en staging

1. El agente se conecta por HTTPS a la base `/api/editorial/v1` y envía `Authorization: Bearer <clave>` en cada solicitud.
2. Crea con `POST /articles` y `Idempotency-Key` y guarda `Location` y `ETag` de la respuesta.
3. Lee el borrador en `Location`. Para editar, envía `PATCH` a la misma URL con `If-Match` igual al ETag leído y una nueva `Idempotency-Key`. Si se pierde la respuesta, repite la solicitud exacta con la misma clave.
4. La cuota es de 60 solicitudes por minuto por agente y se comparte entre sus claves. Los cuerpos JSON UTF-8 admiten hasta 2 500 000 bytes. Las rutas ajenas al contrato, incluida publicación, devuelven `404 route_not_found`.

### Errores y recuperación

REST devuelve `application/problem+json` con `type`, `title`, `status`, `code` y `requestId`, más rutas JSON Pointer en `errors` cuando proceda. El campo `type` será una URI estable por código y no depende de la URL final del staging. [Problem Details](https://www.rfc-editor.org/rfc/rfc9457)

| HTTP | Código | Respuesta esperada del cliente |
| --- | --- | --- |
| 400 / 415 | `invalid_request` / `unsupported_media_type` | Corregir JSON, parámetros, cabeceras o tipo de contenido. |
| 401 / 403 | `invalid_token` / `forbidden` | Renovar la credencial o detener la operación denegada. |
| 404 | `draft_not_found` | Tratar un ID inexistente y uno ajeno de la misma forma. |
| 409 | `draft_not_editable` / `idempotency_conflict` | Detener si cambió la elegibilidad del borrador. Usar una clave nueva solo para una intención de escritura distinta. |
| 412 / 428 | `revision_conflict` / `precondition_required` | Leer la revisión vigente y decidir cómo aplicar el cambio. |
| 422 | `invalid_draft` | Corregir los campos indicados antes de otro intento. |
| 429 / 503 | `rate_limited` / `unavailable` | Esperar según `Retry-After` si se envía y reintentar la misma solicitud con su clave. |

## Pruebas de aceptación al implementar

| Caso | Resultado verificable |
| --- | --- |
| REST y MCP con la credencial de staging | Crear, leer y editar un borrador propio. Ambas interfaces reportan los mismos IDs y contenido y el agente solo descubre sus tres herramientas. |
| Identidad y propiedad | Un segundo agente con los mismos scopes obtiene `404` para el ID ajeno. Un agente sin `draft:write` obtiene `403` al intentar crear. Revocar, expirar o usar una credencial de otro entorno o audiencia produce `401`. |
| Permisos de publicación | Un comando de publicación invocado con el principal del agente se deniega en el servicio. Un intento por MCP usa una herramienta ausente. Si la ruta REST de publicación existe, devuelve `403`. Si aún falta la ruta, el `404` confirma solo que esa superficie está ausente, y la prueba del servicio sigue siendo obligatoria al implementarla. |
| Campos protegidos | Intentar escribir `state`, `publishedAt`, `authorId`, `ownerPrincipalId` o `seo.noindex` por REST y MCP. La solicitud se rechaza y quedan intactos el estado y las revisiones. |
| Concurrencia e idempotencia | Dos ediciones distintas con una revisión esperada igual generan una edición exitosa y un conflicto. Repetir la solicitud exitosa por cualquiera de los dos transportes devuelve la misma revisión. Reusar clave con otra carga produce `409`. Probar también concurrencia con la misma clave y reintento tras revocación. |
| Privacidad y trazabilidad | El borrador queda ausente del detalle público, listados, búsqueda, feeds y sitemap. El propietario puede localizar los eventos de creación, edición y denegación sin que los registros contengan la credencial. |

Antes de desplegar el piloto, acordar el FQDN, el cliente de destino, la audiencia, la duración de la credencial y el autor humano de los borradores. La implementación deberá pasar estas pruebas con datos sintéticos y una credencial emitida solo para staging.
