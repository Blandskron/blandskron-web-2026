# Contrato editorial y MCP de staging

El agente del propietario puede consultar el contexto editorial y crear, leer y editar los borradores que él mismo cree en staging. La credencial concede exclusivamente permisos sobre borradores propios (`draft:read` y `draft:write`). Django comprueba el permiso y el borrador afectado en cada solicitud. El servicio deniega publicar, programar, enviar a revisión, aprobar, archivar, restaurar, borrar y administrar usuarios, taxonomía o archivos. El propietario conserva el control sobre el flujo humano de revisión y publicación. [Plan editorial completo](../BLANDSKRON-2027-EDITORIAL.md) · [Servicios](../../blandskron/blog/drafts.py) · [Operación](../agent/RUNBOOK.md#credencial-editorial-de-staging) · [Almacenamiento](../agent/DATA_SCHEMA.md#almacenamiento-editorial-privado)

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
| Consultar contexto editorial | Sí, con lectura o escritura de borradores (`get_editorial_context` / `GET /context`). | Sí, desde el panel. |
| Crear un borrador | Sí, con `draft:write`. Identidad y autor asignados por el servidor. | Sí, por el flujo humano. |
| Recuperar la revisión de trabajo por ID | Sí, con `draft:read` y si es propietario del borrador. | Sí, con acceso administrativo al recurso. |
| Editar un borrador | Sí, con `draft:write`, propiedad y revisión esperada. | Sí, según el estado editorial. |
| Consultar borradores ajenos o editar artículos publicados | Denegado. | La edición de un artículo publicado sigue el flujo humano de revisión. |
| Enviar, aprobar, programar, publicar, archivar, restaurar o borrar | Denegado. El piloto tampoco concede administración editorial, medios, contacto o acceso al panel. | Permitido según la acción y el flujo humano. |
| Conceder y revocar credenciales | Denegado. | Sí. |

El propietario concede un principal individual con scopes, autor humano vinculado, entorno, audiencia del recurso y expiración. La aplicación valida el permiso vigente en cada solicitud y la revocación surte efecto desde la siguiente autorización. La credencial viaja en `Authorization: Bearer …` por HTTPS y se entrega por el canal seguro que defina el propietario. Si el cliente MCP necesita OAuth, se conserva la misma política y se añade descubrimiento y autorización conforme al perfil del cliente. Si REST y MCP son dos recursos OAuth, cada uno tiene su propia audiencia. El adaptador jamás reenvía un token a un servicio para el que no fue emitido. [Autorización MCP](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)

Cada escritura, repetición y denegación registra el resultado, principal cuando se conozca, canal, operación, identificador de solicitud y revisión cuando corresponda. Los registros omiten el bearer y el cuerpo del borrador. Las respuestas privadas, incluidos errores, llevan `Cache-Control: private, no-store`.

## Contratos REST y MCP

La [especificación OpenAPI 3.1.2](drafts.v1.openapi.json) describe REST. El [JSON Schema 2020-12](../../blandskron/blog/schemas/drafts.v1.schema.json) define el contenido y las envolturas para ambos adaptadores. El ID del artículo permanece estable. Cada edición efectiva crea una revisión inmutable con identificador propio y un número ascendente por artículo. Los IDs son opacos para el cliente.

| Operación | REST bajo `/api/editorial/v1` | Herramienta MCP | Resultado |
| --- | --- | --- | --- |
| Contexto | `GET /context` | `get_editorial_context` con `{}` | Devuelve la guía editorial, plantilla Markdown y catálogo vigente de categorías y etiquetas (`editorialContext`). Consultarla antes de redactar. |
| Crear | `POST /articles`, cuerpo `createDraft`, cabecera `Idempotency-Key` | `create_draft` con `{draft, idempotencyKey}` | REST `201` con `Location` apuntando a `/api/editorial/v1/articles/{articleId}/draft`, ETag fuerte y `draftView`. MCP devuelve `draftView` en `structuredContent`. |
| Leer | `GET /articles/{articleId}/draft` | `get_draft` con `{articleId}` | REST `200`, ETag y `draftView`. MCP devuelve `draftView`. |
| Editar | `PATCH /articles/{articleId}/draft`, cuerpo `draftChanges`, cabeceras `If-Match` e `Idempotency-Key` | `update_draft` con `{articleId, expectedRevision, idempotencyKey, changes}` | REST `200`, ETag y `draftView`. MCP devuelve `draftView`. |

- En REST, `POST` y `PATCH` usan `application/json`. El ETag adopta la forma `"r-<revisionId>"`. La edición envía exactamente el ETag fuerte obtenido en la lectura o la última escritura. En MCP envía el `revisionId` de esa misma respuesta en `expectedRevision`. Se rechazan ETags débiles, comodines y listas. Una revisión obsoleta exige volver a leer y decidir cómo aplicar el cambio.
- En MCP, `mcpGetEditorialContext`, `mcpCreateDraft`, `mcpGetDraft` y `mcpUpdateDraft` son las entradas y `editorialContext` / `draftView` son las salidas exitosas en `structuredContent`, junto con una copia JSON en bloque de texto. El catálogo incorpora los `$defs` necesarios en `inputSchema` y `outputSchema` para resolverse localmente. `get_editorial_context` y `get_draft` van marcados como solo lectura. Una herramienta ausente devuelve error JSON-RPC `-32602`. Los errores de negocio de una herramienta registrada usan `isError: true` y transportan el problema como JSON en un bloque de texto. Una credencial inválida se rechaza en el transporte HTTP antes de despachar la herramienta. [Herramientas MCP](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) · [Precondiciones HTTP](https://www.rfc-editor.org/rfc/rfc9110#section-13)
- La plantilla devuelta por `get_editorial_context` y `GET /context` contiene un esquema de escritura que el agente sustituye por el contenido del artículo, eligiendo `categoryId` y `tagIds` vigentes del catálogo.
- El campo `draft` de `draftView` contiene la revisión de trabajo. El servidor devuelve `language`, `tagIds` y `references` con los valores por defecto `es-CL`, `[]` y `[]` cuando se omiten al crear. Las propiedades opcionales borradas se omiten en la respuesta. `authorId`, `articleId`, `revisionId`, `revisionNumber`, `state` y marcas de tiempo pertenecen a la respuesta.

### Campos y revisiones

La creación exige `schemaVersion: "1"`, título no vacío tras recorte y un objeto de contenido Markdown. Se admite contenido incompleto para trabajar en privado. El servicio acepta IDs de etiquetas y categorías existentes y comprueba la forma básica de las etiquetas de idioma, los IDs duplicados y los enlaces entre bloques y referencias. Imagen principal y bloques de imagen requieren el catálogo privado de medios y el servicio responde `422` cuando se proponen. La verificación editorial de fuentes y la aprobación de publicación pertenecen al flujo humano.

En edición, omitir un campo conserva su valor. `null` limpia `slug`, `summary`, `categoryId`, `hero`, `seo` y `aiAssistance`. `[]` limpia las listas. Cada campo presente reemplaza su valor completo, incluso `content` y `seo`. Los campos inesperados se rechazan con `422 invalid_draft`, incluidos `state`, `publishedAt`, `authorId`, `ownerPrincipalId`, `seo.noindex` y cualquier instrucción de publicar. Un cambio sin diferencias conserva la revisión. El slug propuesto permanece privado hasta que un humano publique y en ese momento se vuelve a comprobar su disponibilidad.

En cada escritura, la identidad, el entorno, los campos permitidos y la propiedad se comprueban antes de acceder al recurso o a un resultado guardado. El registro de idempotencia se identifica por entorno, principal, operación, recurso cuando exista y clave. La huella compara el JSON normalizado y, al editar, la revisión esperada. Dentro de la ventana de 24 horas propuesta para staging, repetir la misma clave y solicitud devuelve el resultado original si el permiso y el acceso al borrador siguen vigentes, incluso entre REST y MCP. Una clave con distinta carga o revisión devuelve `409 idempotency_conflict`. El servicio serializa las escrituras en concurrencia, guarda la revisión y el resultado de idempotencia en una transacción y emite un único efecto. Antes de aceptar otra edición comprueba la revisión esperada dentro de esa transacción. Una revocación o transferencia del borrador también impide recuperar el resultado por repetición. Pasada la ventana, el cliente debe reconciliar la escritura antes de reintentar.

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
2. Consulta `GET /context` para obtener la guía editorial, plantilla y taxonomía vigente.
3. Crea con `POST /articles` y `Idempotency-Key` y guarda `Location` y `ETag` de la respuesta.
4. Lee el borrador en `Location`. Para editar, envía `PATCH` a la misma URL con `If-Match` igual al ETag leído y una nueva `Idempotency-Key`. Si se pierde la respuesta, repite la solicitud exacta con la misma clave.
5. La cuota es de 60 solicitudes por minuto por agente y se comparte entre sus claves y los transportes REST y MCP. Los cuerpos JSON UTF-8 admiten hasta 2 500 000 bytes. Las rutas ajenas al contrato, incluida publicación, devuelven `404 route_not_found`.

### Conexión y transporte MCP en staging

El servidor MCP se sirve en `https://<host-de-staging>/mcp` por Streamable HTTP usando la misma autorización, audiencia (`EDITORIAL_AGENT_STAGING_ENABLED=true`) y almacenamiento que REST. El proxy debe conservar `Authorization`, el host y la indicación HTTPS desde el proxy de confianza; usar `/mcp` sin barra final y conservar las cabeceras MCP del cliente.

En Codex, configura el servidor privado con el nombre de una variable de entorno que contenga la clave: [Configuración de MCP en Codex](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

```toml
[mcp_servers.blandskron_staging]
url = "https://staging.example.com/mcp"
bearer_token_env_var = "BLANDSKRON_STAGING_EDITORIAL_KEY"
```

En otro cliente Streamable HTTP, indica la misma URL y configura el encabezado Bearer en su almacén de credenciales. Los clientes que exigen descubrimiento OAuth requieren una integración OAuth antes de conectar. [Guía editorial](../BLANDSKRON-2027-EDITORIAL.md#guía-editorial-v1-propuesta-para-adopción)

- **2026-07-28:** usa `server/discover`, `tools/list` y `tools/call`, con metadata por solicitud y cabeceras `MCP-Protocol-Version`, `Mcp-Method` y, en llamadas a herramientas, `Mcp-Name`. El servidor comprueba que las cabeceras coincidan con el cuerpo. [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- **2025-11-25:** abre con `initialize`, acepta `notifications/initialized` y usa `MCP-Protocol-Version` en solicitudes posteriores. Ambos perfiles devuelven respuestas JSON y funcionan sin sesiones MCP ni flujos SSE. Las solicitudes POST requieren HTTPS. Si se envía `Origin`, debe coincidir con el origen HTTPS del endpoint. [Transporte 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)

### Errores y recuperación

REST devuelve `application/problem+json` con `type`, `title`, `status`, `code` y `requestId`, más rutas JSON Pointer en `errors` cuando proceda. El campo `type` es una URI estable por código y no depende de la URL final del staging. [Problem Details](https://www.rfc-editor.org/rfc/rfc9457)

| HTTP | Código | Respuesta esperada del cliente |
| --- | --- | --- |
| 400 / 415 | `invalid_request` / `unsupported_media_type` | Corregir JSON, parámetros, cabeceras o tipo de contenido. |
| 401 / 403 | `invalid_token` / `forbidden` | Renovar la credencial o detener la operación denegada. |
| 404 | `draft_not_found` | Tratar un ID inexistente y uno ajeno de la misma forma. |
| 409 | `draft_not_editable` / `idempotency_conflict` | Detener si cambió la elegibilidad del borrador. Usar una clave nueva solo para una intención de escritura distinta. |
| 412 / 428 | `revision_conflict` / `precondition_required` | Leer la revisión vigente y decidir cómo aplicar el cambio. |
| 422 | `invalid_draft` | Corregir los campos indicados antes de otro intento. |
| 429 / 503 | `rate_limited` / `unavailable` | Esperar según `Retry-After` si se envía y reintentar la misma solicitud con su clave. |

## Pruebas de aceptación y certificación en staging

### Matriz de contrato (REST y MCP)

| Caso | Resultado verificable |
| --- | --- |
| REST y MCP con la credencial de staging | Consultar contexto, crear, leer y editar un borrador propio. Ambas interfaces reportan los mismos IDs y contenido y el agente solo descubre las herramientas habilitadas para su alcance. |
| Identidad y propiedad | Un segundo agente con los mismos scopes obtiene `404` para el ID ajeno. Un agente sin `draft:write` obtiene `403` al intentar crear. Revocar, expirar o usar una credencial de otro entorno o audiencia produce `401`. |
| Permisos de publicación | Un comando de publicación invocado con el principal del agente se deniega en el servicio. Un intento por MCP usa una herramienta ausente. Si la ruta REST de publicación existe, devuelve `403`. Si aún falta la ruta, el `404` confirma solo que esa superficie está ausente, y la prueba del servicio sigue siendo obligatoria al implementarla. |
| Campos protegidos | Intentar escribir `state`, `publishedAt`, `authorId`, `ownerPrincipalId` o `seo.noindex` por REST y MCP. La solicitud se rechaza y quedan intactos el estado y las revisiones. |
| Concurrencia e idempotencia | Dos ediciones distintas con una revisión esperada igual generan una edición exitosa y un conflicto. Repetir la solicitud exitosa por cualquiera de los dos transportes devuelve la misma revisión. Reusar clave con otra carga produce `409`. Probar también concurrencia con la misma clave y reintento tras revocación. |
| Privacidad y trazabilidad | El borrador queda ausente del detalle público, listados, búsqueda, feeds y sitemap. El propietario puede localizar los eventos de creación, edición y denegación sin que los registros contengan la credencial. |

### Certificación en staging

El adaptador del piloto pasa pruebas locales de transporte y permisos. Para certificar un entorno HTTPS de staging en cPanel/hosting compatible antes del uso con clientes reales, confirmar los siguientes puntos: [cPanel Application Manager](https://docs.cpanel.net/cpanel/software/application-manager/) · [Cron Jobs en cPanel](https://docs.cpanel.net/cpanel/advanced/cron-jobs/)

| Decisión o comprobación | Responsable | Evidencia mínima |
| --- | --- | --- |
| URL y aislamiento de staging | Propietario y operador del hosting | FQDN, DNS, certificado TLS válido, aplicación separada, datos de prueba y credenciales distintas de producción. Recursos públicos del piloto con `noindex` cuando corresponda. Backend, preview y medios privados con autenticación. |
| Runtime e ingress | Operador del hosting y desarrollo | Tipo de aplicación efectiva (WSGI/ASGI), versión de Python y confirmación de que los POST a `/mcp` llegan sin redirect, conservan `Authorization`, `Accept`, `Origin` y cabeceras MCP y evitan caché pública. Confirmar límites de tamaño y tiempo. [Python WSGI en cPanel](https://docs.cpanel.net/knowledge-base/web-services/how-to-install-a-python-wsgi-application/) |
| Cliente y mecanismo de acceso | Propietario y desarrollo | Nombre, superficie y versión del cliente del agente. Si admite bearer, usar credencial de staging limitada. Si exige OAuth, acordar emisor, recurso, registro y callback con PKCE. |
| Permisos y entrega de la credencial | Propietario y desarrollo | Un principal por agente, vigencia acotada, revocación comprobable y entrega por canal seguro. Si se delega despliegue en cPanel, usar cuenta separada limitada a staging. |
| Datos y operación posterior | Operador del hosting y desarrollo | Almacenamiento persistente de staging, copia y recuperación con datos sintéticos antes de probar persistencia. Cron, PostgreSQL concurrente y alertas como puertas de las etapas posteriores. |

**Recorrido de aceptación en staging:**

1. Comprobar TLS y conectividad desde el cliente real, listar herramientas con la versión de protocolo acordada y verificar respuesta JSON por POST.
2. El agente autorizado consulta `get_editorial_context`, crea un borrador sintético, recupera su estado y repite la creación con la misma clave verificando idempotencia y ausencia en el sitio público y sitemap.
3. Verificar `401` sin credencial, denegación de publicación, catálogo limitado a las cuatro herramientas habilitadas y pérdida inmediata de acceso tras revocar o expirar la credencial. Registrar actor, cliente, alcance, ID de prueba y resultados sin exponer el secreto.
4. Si se probará ejecución desatendida, repetir el flujo desde una tarea programada del cliente real manteniendo la escritura limitada a borradores.
