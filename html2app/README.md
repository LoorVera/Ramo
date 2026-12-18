# Paquete para html2app (APK)

Contenido listo para convertir el juego en una app Android con <https://app.html2app.dev/>.

## Qué subir

Sube **`RamoLirios3D_html2app.zip`** (9.416.144 bytes ≈ 9,42 MB; entra en el límite de 10 MB del plan gratuito). Dentro del ZIP, `index.html` está en la raíz y todas las rutas son relativas, que es lo que espera html2app.

La carpeta `www/` es el mismo contenido sin comprimir, por si prefieres comprimirla tú. Se regenera con:

```powershell
cd web-src
python .\prepare_html2app.py
```

## Configuración sugerida en el dashboard

| Campo | Valor |
| --- | --- |
| App name | `Ramo de Lirios 3D` |
| Package ID | `com.loorvera.ramolirios3d` |
| Orientación | Horizontal / Landscape |
| Icono | PNG cuadrado 512×512 |
| Plugins | Ninguno |

La app funciona sin conexión: el runtime de pygbag (`cdn/`, `vt/`, `lib/`) va incluido. html2app lo sirve desde un servidor HTTP local dentro del APK, así que los módulos ES y la carga del WASM funcionan igual que en el navegador.

## Controles en la app

- Arrastrar sobre la imagen: rotar.
- Botones `+` y `−` (esquina superior derecha): zoom.
- `Espacio`, `M` y `R` siguen siendo atajos de teclado; en un móvil sin teclado no están disponibles.

## Notas

- El download ZIP de la versión web se quitó de esta variante para reducir el tamaño del upload.
- Se conservan `ramoliriosweb.tar.gz` y `ramoliriosweb.apk`: son archivos internos del bundle de pygbag. El `.apk` **no es** el instalador de la app; el instalador es el que genera html2app.
- Esta es la estructura que html2app empaqueta en un WebView; no es un proyecto nativo de Android Studio.
