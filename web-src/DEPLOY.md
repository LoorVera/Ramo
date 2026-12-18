# Ramo de Lirios 3D — versión web

El sitio es 100 % estático y ya está preparado en `docs/` (raíz del sitio para GitHub Pages).

## Estructura

```text
docs/                 sitio publicado (abrir index.html desde un servidor)
  index.html          HTML generado por pygbag + controles web
  cdn/, vt/, lib/     runtime local (no depende de pygame-web.github.io)
  ramoliriosweb.tar.gz, ramoliriosweb.apk   archivos internos del bundle
  RamoLirios3D_Web.zip                      paquete descargable (≈ 9 MB)
web-src/
  main.py             juego adaptado a pygbag (async, sin NumPy)
  prepare_web.py      post-proceso del build
  web_vendor/         copia limpia de los recursos del runtime
  build.ps1           build reproducible en un comando
```

## Reconstruir

Desde `web-src/`:

```powershell
.\build.ps1
```

Equivale a:

```powershell
pygbag --build .\main.py
python .\prepare_web.py
```

`prepare_web.py`:

1. copia `web-src/build/web` a `docs/`;
2. copia `web_vendor/` a `docs/` (`cdn/`, `vt/`, `vtx.js`, `lib/`);
3. deja `docs/index.html` con rutas relativas, sin service worker remoto ni `browserfs`, y con **Descargar ZIP** y los botones táctiles **+ / −**;
4. regenera `docs/RamoLirios3D_Web.zip`.

Es idempotente: se puede ejecutar varias veces. Ejecútalo siempre después de `pygbag --build`, porque el build regenera `index.html`.

## Probar en local

```powershell
python -m http.server 8000 --directory docs
```

Abre `http://localhost:8000/`. Comprueba arrastre, botones `+`/`−`, `Espacio`, `M` y `R`.

## Publicar

- **GitHub Pages:** Settings → Pages → Build and deployment → Source: *Deploy from a branch* → Branch `main`, carpeta `/docs`.
- **Vercel:** Root Directory `docs`, Framework Preset `Other`, Build Command vacío.

## Notas

- No elimines `ramoliriosweb.tar.gz` ni `ramoliriosweb.apk` de `docs/`: son archivos internos del bundle de pygbag.
- `ramoliriosweb.apk` **no es un instalador nativo de Android**; el juego corre en el navegador. El botón de descarga apunta solo al ZIP.
- En móvil, `main.py` procesa 1 de cada 2 puntos (`STRIDE_MOVIL = 2`). En escritorio conserva la geometría completa.
- Los botones `+`/`−` envían `WheelEvent` al lienzo y activan el mismo manejador que la rueda del ratón.
