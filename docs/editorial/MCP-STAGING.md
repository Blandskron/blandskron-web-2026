# MCP editorial de staging

El servidor MCP se sirve en `https://<host-de-staging>/mcp` por Streamable HTTP. Usa la misma autorización y almacenamiento que la API REST. Se acepta la clave editorial de staging que emite el superadministrador desde Django admin. La clave identifica a un agente, se puede revocar desde el panel y autoriza operaciones únicamente sobre sus borradores. [Emisión y revocación de claves](../agent/RUNBOOK.md#credencial-editorial-de-staging)

## Conexión del agente

En staging, conservar `EDITORIAL_AGENT_STAGING_ENABLED=true` y la audiencia editorial que se usó al emitir la clave. REST y MCP son dos interfaces del mismo recurso editorial privado, con la misma audiencia configurada. Si ya tienes una clave vigente para REST en ese entorno, puedes reutilizarla para MCP. El proxy debe conservar `Authorization`, el host y la indicación HTTPS desde el proxy de confianza. Usa `/mcp` sin barra final y conserva las cabeceras MCP del cliente.

En Codex, configura el servidor privado con el nombre de una variable de entorno que contenga la clave. El cliente envía `Authorization: Bearer <clave>` en cada solicitud. [Configuración de MCP en Codex](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

```toml
[mcp_servers.blandskron_staging]
url = "https://staging.example.com/mcp"
bearer_token_env_var = "BLANDSKRON_STAGING_EDITORIAL_KEY"
```

En otro cliente Streamable HTTP, indica la misma URL y configura el encabezado Bearer en su almacén de credenciales. Este perfil requiere que el cliente pueda enviar una clave Bearer configurada. Los clientes que exigen descubrimiento OAuth requieren una integración OAuth antes de conectar. [Autorización para MCP sobre HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)

## Herramientas y comportamiento

| Herramienta | Argumentos | Resultado |
| --- | --- | --- |
| `get_editorial_context` | `{}` | Devuelve la guía, la plantilla Markdown y el catálogo vigente de categorías y etiquetas. Consultarla antes de redactar. |
| `create_draft` | `draft`, `idempotencyKey` | Crea un borrador privado con la autoría y propiedad asignadas por Django. |
| `get_draft` | `articleId` | Lee la revisión de trabajo de un borrador propio. |
| `update_draft` | `articleId`, `expectedRevision`, `idempotencyKey`, `changes` | Edita un borrador propio y devuelve su nueva revisión si el contenido cambió. |

La salida exitosa contiene `articleId`, `revisionId`, `revisionNumber` y `draft` en `structuredContent`, con una copia JSON como bloque de texto. Para editar, reutiliza el `articleId` y pasa el último `revisionId` como `expectedRevision`. Cada intención nueva de escritura lleva su propia clave de idempotencia. Si se pierde una respuesta, repetir los mismos argumentos y clave devuelve el resultado original durante la ventana de 24 horas, incluso si la primera llamada se hizo por REST.

La herramienta de contexto y `GET /api/editorial/v1/context` devuelven el mismo objeto. Elige una categoría pertinente y copia su `id` a `categoryId`. Copia los IDs de las etiquetas pertinentes a `tagIds`. La plantilla contiene un esquema de escritura que el agente debe sustituir por el contenido del artículo.

El catálogo refleja los permisos vigentes. Cada llamada vuelve a comprobar la identidad, el alcance y la propiedad. Las operaciones de publicación quedan en el flujo humano del panel. Un ID ajeno produce `draft_not_found`, igual que un ID inexistente. Los errores de dominio se devuelven como `isError: true` con un bloque de texto JSON. Una clave ausente, expirada o revocada produce HTTP `401`. REST y MCP comparten la cuota de 60 solicitudes por minuto del agente. [Contrato de borradores](CICLO-1-CONTRATO-BORRADORES.md) · [Guía editorial](../BLANDSKRON-2027-EDITORIAL.md#guía-editorial-v1-propuesta-para-adopción)

## Transporte probado

- **2026-07-28** usa `server/discover`, `tools/list` y `tools/call`, con metadata por solicitud y cabeceras `MCP-Protocol-Version`, `Mcp-Method` y, en llamadas a herramientas, `Mcp-Name`. El servidor comprueba que las cabeceras coincidan con el cuerpo. [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- **2025-11-25** abre con `initialize`, acepta `notifications/initialized` y usa `MCP-Protocol-Version` en solicitudes posteriores. Ambos perfiles devuelven respuestas JSON y funcionan sin sesiones MCP ni flujos SSE. Las solicitudes POST requieren HTTPS. Si se envía `Origin`, debe coincidir con el origen HTTPS del endpoint. [Transporte 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
