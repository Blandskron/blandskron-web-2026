# Pruebas y validación

Desde `blandskron/`, ejecuta `python manage.py check`. Para cualquier entrega, verifica los enlaces Markdown y revisa el diff. Si el cambio afecta código, corre la suite con el runner Django.

```powershell
python manage.py test
```

También se puede ejecutar desde la raíz con `docker compose run --rm --no-deps --entrypoint python web manage.py test`. Las pruebas de `landing` y `blog` cubren modelos, vistas, enlaces y flujos HTTP con SQLite temporal y SMTP simulado.

| Tipo de cambio | Validación adicional |
| --- | --- |
| Modelos o migraciones | `python manage.py makemigrations --check --dry-run` y `python manage.py migrate --check` según el estado esperado. Aplicar migraciones en una base de prueba y ensayar reversión cuando proceda. |
| CSS, JS o recursos | `python manage.py collectstatic --noinput` y comprobación visual con el servidor local. |
| Diseño, componentes o entrada | Comparación con el oscuro de referencia, prueba del separador original y matriz visual y funcional del [roadmap 2027](../BLANDSKRON-2027.md#puertas-comunes-y-definición-de-terminado). |
| Configuración de lanzamiento | `python manage.py check --deploy` con configuración representativa. Distinguir resultados locales de staging o producción. |

Registra el resultado o su bloqueo y conserva las pruebas existentes.
