# -*- coding: utf-8 -*-
"""
Post-proceso para el build de pygbag de RamoLiriosWeb.

En este repo las fuentes viven en web-src/ y el sitio publicado en docs/.
Si existe web-src/build/web (salida de pygbag), se sincroniza a docs/;
si no existe, se trabaja directamente sobre docs/.

Qué hace:
  1. Copia los recursos del CDN a docs/cdn/ (y vt/, lib/) para que el
    juego funcione sin depender de pygame-web.github.io.
  2. Parchea docs/index.html: rutas relativas, sin service worker remoto,
    sin browserfs (404 en el CDN) y con controles web (descarga ZIP + zoom).
  3. Genera RamoLirios3D_Web.zip con el contenido de docs/ y lo copia
    dentro de docs/ para que el botón de descarga funcione.

No toca ramoliriosweb.tar.gz ni ramoliriosweb.apk.
El .apk es el archivo interno de pygbag, NO un instalador nativo de Android.
"""

from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parent
BUILD_WEB = ROOT / "build" / "web"   # salida de pygbag
WEB = ROOT.parent / "docs"           # sitio publicado (GitHub Pages /docs)
VENDOR = ROOT / "web_vendor"
# En este repo el ZIP se genera directamente dentro de docs/ (un sola copia).
ZIP_ROOT = WEB / "RamoLirios3D_Web.zip"
ZIP_WEB = ZIP_ROOT

BUNDLE_FILES = (
    "index.html",
    "favicon.png",
    "ramoliriosweb.tar.gz",
    "ramoliriosweb.apk",
)

VENDOR_FILES = (
    "cdn/pythons.js",
    "cdn/cpythonrc.py",
    "cdn/empty.html",
    "cdn/empty.ogg",
    "cdn/cpython312/main.js",
    "cdn/cpython312/main.data",
    "cdn/cpython312/main.wasm",
    "vtx.js",
    "vt.js",
    "vt/xterm.css",
    "vt/xterm.js",
    "vt/xterm-addon-image.js",
    "lib/index.html",
)

WEB_CONTROLS = """
    <style>
        #web-controls {
            position: fixed;
            top: 10px;
            right: 10px;
            z-index: 1000000;
            display: flex;
            flex-direction: column;
            align-items: flex-end;
            gap: 6px;
            pointer-events: none;
            font: 13px/1.2 system-ui, -apple-system, Segoe UI, sans-serif;
        }
        #web-controls a,
        #web-controls button {
            pointer-events: auto;
            -webkit-tap-highlight-color: transparent;
            touch-action: manipulation;
            user-select: none;
            border: 1px solid rgba(255, 255, 255, 0.25);
            border-radius: 8px;
            background: rgba(5, 5, 7, 0.72);
            color: #f2d7dc;
            text-decoration: none;
            min-width: 44px;
            min-height: 44px;
            padding: 0 10px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            backdrop-filter: blur(3px);
        }
        #web-controls a {
            font-size: 12px;
            white-space: nowrap;
        }
        #web-controls .zoom-row {
            display: flex;
            gap: 6px;
        }
        #web-controls button {
            font-size: 22px;
            font-weight: 700;
        }
        #web-controls a:hover,
        #web-controls button:hover {
            background: rgba(120, 12, 32, 0.85);
            color: #fff;
        }
        #web-controls a:active,
        #web-controls button:active {
            transform: translateY(1px);
        }
    </style>
    <div id="web-controls">
        <a href="./RamoLirios3D_Web.zip" download="RamoLirios3D_Web.zip"
           aria-label="Descargar paquete web ZIP">Descargar ZIP</a>
        <div class="zoom-row">
            <button id="zoom-out" type="button" aria-label="Alejar">-</button>
            <button id="zoom-in" type="button" aria-label="Acercar">+</button>
        </div>
    </div>
    <script>
    (function () {
        function enviarZoom(deltaY) {
            var canvas = document.getElementById('canvas') || document.body;
            var evt = new WheelEvent('wheel', {
                deltaY: deltaY,
                deltaMode: 0,
                bubbles: true,
                cancelable: true
            });
            canvas.dispatchEvent(evt);
            if (canvas.focus) {
                canvas.focus();
            }
        }
        document.getElementById('zoom-in').addEventListener('click', function () {
            enviarZoom(-120);
        });
        document.getElementById('zoom-out').addEventListener('click', function () {
            enviarZoom(120);
        });
    })();
    </script>
"""


def replace_once(text, old, new, label):
    """Reemplaza una vez; si el destino ya está aplicado, no hace nada."""
    encontrados = text.count(old)
    if encontrados == 1:
        return text.replace(old, new, 1)
    if encontrados == 0 and new in text:
        return text
    raise RuntimeError(
        f"No se pudo parchear {label}: se encontraron {encontrados} coincidencias"
    )


def main():
    # 0. Si hay una salida nueva de pygbag, sincronizarla al sitio publicado.
    if BUILD_WEB.is_dir() and WEB != BUILD_WEB:
        shutil.copytree(BUILD_WEB, WEB, dirs_exist_ok=True)

    for name in BUNDLE_FILES:
        if not (WEB / name).is_file():
            raise SystemExit(f"Falta el archivo del bundle: {WEB / name}")

    for rel in VENDOR_FILES:
        if not (VENDOR / rel).is_file():
            raise SystemExit(f"Falta el recurso localizado: {VENDOR / rel}")

    # 1. Copiar recursos al directorio publicado.
    shutil.copytree(VENDOR, WEB, dirs_exist_ok=True)

    # 2. Parchear el index.html generado por pygbag.
    index_path = WEB / "index.html"
    html = index_path.read_text(encoding="utf-8")

    html = replace_once(
        html,
        'src="https://pygame-web.github.io/cdn/0.9.3/pythons.js"',
        'src="./cdn/pythons.js"',
        "script pythons.js",
    )
    html = replace_once(
        html,
        "CDN URL : https://pygame-web.github.io/cdn/0.9.3/",
        "CDN URL : local ./cdn/",
        "texto CDN URL",
    )
    html = replace_once(
        html,
        'cdn : "https://pygame-web.github.io/cdn/0.9.3/",',
        'cdn : "./cdn/",',
        "config.cdn",
    )
    html = replace_once(
        html,
        'src="https://pygame-web.github.io/cdn/0.9.3/empty.html"',
        'src="./cdn/empty.html"',
        "iframe empty.html",
    )
    html = replace_once(
        html,
        "    <title>ramoliriosweb</title>",
        "    <title>Ramo de Lirios 3D - Web</title>",
        "title",
    )

    service_worker = """    <script>
/*
        if (navigator.serviceWorker)
            navigator.serviceWorker.register("https://pygame-web.github.io/cdn/0.9.3/pygbag0.9.3.js")
        else
            console.warn("Service workers not supported")
*/
    </script>

"""
    html = replace_once(html, service_worker, "", "service worker remoto")

    html = replace_once(
        html,
        '    <script src="https://pygame-web.github.io/cdn/0.9.3//browserfs.min.js"></script>\n',
        "    <!-- browserfs no es necesario en pygbag 0.9.3 (la URL del CDN daba 404) -->\n",
        "browserfs",
    )

    # Insertar los controles una sola vez. `</body>` sigue presente después de
    # insertarlos, así que quitar primero cualquier copia anterior evita
    # duplicados al reejecutar el script.
    bloque = WEB_CONTROLS.strip("\n")
    while bloque in html:
        html = html.replace(bloque, "", 1)
    html = html.replace("\n\n\n</body>", "\n</body>")
    html = replace_once(html, "</body>", WEB_CONTROLS + "\n</body>", "controles web")

    if "https://pygame-web.github.io" in html:
        raise RuntimeError("Quedó alguna referencia al CDN en index.html")

    if "C:\\" in html:
        raise RuntimeError("Quedó una ruta absoluta de Windows en index.html")

    index_path.write_text(html, encoding="utf-8")

    # 3. Parchear las copias locales de JS para que no salgan del sitio.
    pyjs = WEB / "cdn" / "pythons.js"
    js = pyjs.read_text(encoding="utf-8")
    js = replace_once(
        js,
        'dlhandler.src=config.cdn+"../../cdn/lib/index.html"',
        'dlhandler.src="./lib/index.html"',
        "dlhandler local",
    )
    addon_remote = """        [
            { url : (config.cdn || "./") + "xtermjsixel/xterm-addon-image-worker.js", sixelSupport:true}
        ]"""
    js = replace_once(js, addon_remote, "        []", "addon sixel remoto")
    pyjs.write_text(js, encoding="utf-8")

    vtx = WEB / "vtx.js"
    txt = vtx.read_text(encoding="utf-8")
    txt = replace_once(
        txt,
        'xterm_cdn = xterm_cdn || "https://pygame-web.github.io/cdn/vt/"',
        'xterm_cdn = xterm_cdn || "./vt/"',
        "fallback vtx",
    )
    txt = replace_once(
        txt,
        'console.log("Terminal+ImageAddon importing from CDN :", xterm_cdn)',
        'console.log("Terminal+ImageAddon importing locally :", xterm_cdn)',
        "log vtx",
    )
    vtx.write_text(txt, encoding="utf-8")

    # 4. Generar el ZIP descargable (excluyendo una copia anterior).
    with zipfile.ZipFile(ZIP_ROOT, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(WEB.rglob("*")):
            if not path.is_file():
                continue
            if path.name == "RamoLirios3D_Web.zip":
                continue
            if "__pycache__" in path.parts:
                continue
            zf.write(path, path.relative_to(WEB).as_posix())

    if ZIP_ROOT.resolve() != ZIP_WEB.resolve():
        shutil.copy2(ZIP_ROOT, ZIP_WEB)

    size_mb = ZIP_ROOT.stat().st_size / (1024 * 1024)
    print("Sitio preparado:", WEB)
    print("Recursos del CDN copiados:", len(VENDOR_FILES))
    print("ZIP:", ZIP_ROOT, f"({size_mb:.1f} MB)")
    print("ZIP publicado en:", ZIP_WEB)
    print("Bundle pygbag intacto: ramoliriosweb.tar.gz / ramoliriosweb.apk")


if __name__ == "__main__":
    main()
