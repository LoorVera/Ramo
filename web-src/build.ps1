$ErrorActionPreference = 'Stop'

# 1. Generar el bundle de pygbag (main.py debe estar en esta carpeta).
pygbag --build .\main.py

# 2. Sincronizar a ../docs, parchear el HTML y regenerar el ZIP.
python .\prepare_web.py

Write-Host 'Listo. El sitio publicado está en ..\docs'
