# Seguridad y permisos

## Manejo de datos y secretos

El contacto procesa nombre, correo y mensaje, los guarda en SQLite y usa SMTP para el acuse y la notificación interna. Durante pruebas y diagnósticos, usa datos sintéticos y correo simulado. Mantén bases, respaldos, credenciales y configuración local fuera de los artefactos públicos.

La imagen de Docker excluye archivos `.env` y bases SQLite de cualquier profundidad, `.git` y la carpeta local de certificados. Compose entrega la configuración en ejecución y monta la base persistente. [Exclusiones de la imagen](../../.dockerignore)

Los medios editoriales privados forman parte de la base y de sus respaldos. El catálogo y la entrega de imágenes exigen una sesión activa de superadministrador. Las vistas previas de texto comprueban el acceso editorial a cada revisión. El panel recodifica imágenes estáticas a WebP y descarta los metadatos del original. Django responde con `private, no-store` y limita el uso de las imágenes al mismo origen. [Operación de medios privados](RUNBOOK.md#comparación-de-revisiones-y-medios-privados)

Para staging o producción, valida el arranque y las cabeceras con la configuración prevista, con debug desactivado y el host y los secretos definidos para ese entorno. Django desactiva debug por defecto y exige una clave explícita al arrancar con debug desactivado. [Configuración efectiva](RUNBOOK.md#configuración-y-variables-de-entorno) · [Middleware CSP](../../blandskron/blandskron/security.py)

La CSP mantiene bloqueados los scripts y estilos inline. La cabecera exige actualizar solicitudes inseguras en HTTPS o en entornos que obligan a usar TLS. KaTeX se carga solo donde hay fórmulas y usa una ruta de CDN acotada y comprobación de integridad para los scripts y la hoja de estilos. [Guía de KaTeX](https://katex.org/docs/browser)

Antes del lanzamiento, verifica la política CSP efectiva y qué datos reciben las integraciones de analítica. Quedan por confirmar consentimiento y retención de analítica, retención y borrado de mensajes, controles del panel y política de copias.

## Permisos para agentes

### Permitido sin aprobación adicional

- Leer el código, templates, migraciones y documentación del repositorio.
- Modificar documentación y código dentro del alcance explícito de la tarea.
- Ejecutar validaciones locales no destructivas como `python manage.py check`.
- Crear archivos de trabajo ignorados, siempre que no contengan secretos.

### Protegido o sensible

- `.env`, bases SQLite de cualquier carpeta (`*.sqlite3`, `*.sqlite`, `*.db`, que Git ignora), logs y cualquier exportación de datos.
- `blandskron/*/migrations/`, `Dockerfile`, `docker-compose.yml`, `docker-entrypoint.sh` y configuración de despliegue cuando el cambio no sea parte de la tarea.
- Secretos SMTP, claves Django, credenciales de superusuario y datos enviados por usuarios.

### Requiere aprobación humana

Desplegar o intervenir staging, producción o cPanel (los opera el propietario de forma manual), publicar imágenes, cambiar infraestructura o volúmenes, eliminar migraciones o documentos históricos, modificar licencias, rotar secretos o ejecutar operaciones destructivas sobre datos.

### Prohibido

Cometer secretos, imprimir valores de `.env`, borrar pruebas para hacer pasar una validación o afirmar que un servicio externo fue probado sin evidencia.

Si falta contexto crítico, marca `> Pendiente de confirmar: ...` y pide ayuda antes de ampliar el alcance.
