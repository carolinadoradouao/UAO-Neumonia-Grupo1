# Bibliotecas de terceros (vendorizadas)

Estos archivos se sirven localmente para mantener el CSP estricto
(`script-src 'self'`, `style-src 'self'`) y permitir el uso sin conexión.
No se cargan desde CDN y no se deben editar a mano: se reemplazan al actualizar
la versión.

| Archivo | Proyecto | Versión | Licencia |
|---------|----------|---------|----------|
| `bootstrap.min.css` | [Bootstrap](https://getbootstrap.com/) | 5.3.3 | MIT |
| `bootstrap.bundle.min.js` | [Bootstrap](https://getbootstrap.com/) | 5.3.3 | MIT |
| `chart.umd.min.js` | [Chart.js](https://www.chartjs.org/) | 4.4.4 | MIT |

Al actualizar una versión:

1. Descarga el archivo oficial y sustituye el existente.
2. Actualiza esta tabla.
3. Ejecuta `uv run pytest` y revisa `/dashboard`, `/historial` y `/reportes`
   en el navegador (modales, tooltips y gráficas).
