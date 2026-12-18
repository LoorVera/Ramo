# Ramo

Ramo de lirios 3D renderizado en ASCII/pixel art, con mariposa azul, rotación por arrastre, zoom y auto-rotación.

## Versión web

Demo (GitHub Pages): <https://loorvera.github.io/Ramo/>

El sitio estático está en [`docs/`](docs/) y el código fuente de esa versión en [`web-src/`](web-src/). Para reconstruirlo:

```powershell
cd web-src
.\build.ps1
```

Detalles de despliegue y controles: [`web-src/DEPLOY.md`](web-src/DEPLOY.md).

Paquete descargable: [`docs/RamoLirios3D_Web.zip`](docs/RamoLirios3D_Web.zip).

Para generar el APK con html2app: [`html2app/`](html2app/) contiene `RamoLirios3D_html2app.zip` listo para subir a <https://app.html2app.dev/>.

## Versión de escritorio

- `ramo_lirios_3d.py` — código original (PyGame).
- `dist/RamoLirios3D.exe` — ejecutable generado con PyInstaller.

### Controles

- Arrastrar: rotar
- Rueda del ratón (o botones `+`/`−` en la web): zoom
- `Espacio`: activar/desactivar auto-rotación
- `M`: cambiar modo de render
- `R`: reiniciar
