# -*- coding: utf-8 -*-
"""
Genera la carpeta y el ZIP para subir a https://app.html2app.dev/.

Toma el sitio ya preparado en docs/ y crea:

    html2app/www/                       contenido del APK (index.html en la raíz)
    html2app/RamoLirios3D_html2app.zip  ZIP para subir tal cual

Diferencias respecto a docs/:
  - Se quita RamoLirios3D_Web.zip (9 MB) y el botón "Descargar ZIP": dentro
    de la app no tiene sentido y además reduce el tamaño del upload.
  - Se conservan los botones táctiles + / - y todos los archivos del runtime.

html2app sirve los archivos desde un servidor HTTP local dentro de la app,
así que los módulos ES y el fetch del WASM de pygbag funcionan sin cambios.
"""

from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs"
OUT = ROOT / "html2app"
WWW = OUT / "www"
ZIP = OUT / "RamoLirios3D_html2app.zip"

EXCLUIR = {"RamoLirios3D_Web.zip", ".nojekyll"}

BOTON_DESCARGA = """        <a href="./RamoLirios3D_Web.zip" download="RamoLirios3D_Web.zip"
           aria-label="Descargar paquete web ZIP">Descargar ZIP</a>
"""


def main():
    index = SRC / "index.html"
    if not index.is_file():
        raise SystemExit(f"Falta {index}; ejecuta antes prepare_web.py")

    if WWW.exists():
        shutil.rmtree(WWW)
    WWW.mkdir(parents=True)

    for path in sorted(SRC.rglob("*")):
        if not path.is_file():
            continue
        if path.name in EXCLUIR or "__pycache__" in path.parts:
            continue
        destino = WWW / path.relative_to(SRC)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destino)

    html_path = WWW / "index.html"
    html = html_path.read_text(encoding="utf-8")

    if BOTON_DESCARGA not in html:
        raise SystemExit("No se encontró el botón de descarga en index.html")
    html = html.replace(BOTON_DESCARGA, "", 1)

    html = html.replace(
        "    <title>Ramo de Lirios 3D - Web</title>",
        "    <title>Ramo de Lirios 3D</title>",
        1,
    )

    if "RamoLirios3D_Web.zip" in html or "Descargar ZIP" in html:
        raise RuntimeError("Quedó una referencia al ZIP en el index.html del APK")
    if "https://pygame-web.github.io" in html:
        raise RuntimeError("Quedó una referencia al CDN en el index.html del APK")

    html_path.write_text(html, encoding="utf-8")

    if ZIP.exists():
        ZIP.unlink()
    # Nivel 9: el plan gratuito de html2app limita el ZIP a 10 MB.
    with zipfile.ZipFile(
        ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as zf:
        for path in sorted(WWW.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(WWW).as_posix())

    mb = ZIP.stat().st_size / (1024 * 1024)
    print("Carpeta lista:", WWW)
    print("ZIP para html2app:", ZIP, f"({mb:.1f} MB)")
    print("index.html en la raíz del ZIP:", "index.html" in zipfile.ZipFile(ZIP).namelist())


if __name__ == "__main__":
    main()
