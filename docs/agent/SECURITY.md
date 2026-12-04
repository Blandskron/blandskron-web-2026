# Seguridad

El contacto procesa nombre, correo y mensaje, los guarda en SQLite y usa SMTP para el acuse y la notificación interna. Durante pruebas y diagnósticos, usa datos sintéticos y correo simulado. Mantén bases, respaldos, credenciales y configuración local fuera de los artefactos públicos.

Para staging o producción, valida el arranque y las cabeceras con la configuración prevista, con debug desactivado y el host y los secretos definidos para ese entorno. Django desactiva debug por defecto y exige una clave explícita al arrancar con debug desactivado. [Configuración efectiva](CONFIG.md) · [Middleware CSP](../../blandskron/blandskron/security.py)

Antes del lanzamiento, verifica la política CSP efectiva y qué datos reciben las integraciones de analítica. Quedan por confirmar consentimiento y retención de analítica, retención y borrado de mensajes, controles del panel y política de copias. Para límites de intervención y publicación, consulta [Permisos](PERMISSIONS.md).
