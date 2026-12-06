# Roadmap — Blandskron

Revisado el 6 de diciembre de 2026 contra el código y la base local: pasaron `manage.py check` y las 114 pruebas de Django. Solo incluye trabajo que se resuelve dentro del repositorio. Staging, cPanel, producción, auditorías con dispositivos externos y aprobaciones del propietario quedan fuera de este tablero y las gestiona el propietario de forma manual.

## Pendiente

- [ ] **Credenciales sin verificación individual.** Las 9 credenciales de CertiProf del [catálogo](../blandskron/landing/credentials_catalog.py) usan LinkedIn como verificación provisional (`verification_kind="linkedin"`). La acreditación SENCE/REUF y el programa Oracle Next Education no están en el catálogo. Para avanzar se necesitan, de parte del propietario, las URLs de verificación de CertiProf y el respaldo de SENCE/REUF y Oracle Next Education. Con esa evidencia, actualizar el catálogo y ejecutar `sync_credentials --attach-pdf` según el [runbook](agent/RUNBOOK.md#catálogo-de-credenciales-profesionales).
