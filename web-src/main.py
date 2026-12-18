# -*- coding: utf-8 -*-
r"""
Ramo de Lirios 3D en ASCII / Arte Generativo (pygame + asyncio / pygbag).

Versión adaptada para compilar a la web con pygbag:
  - Sin numpy: geometría, rotación, proyección, iluminación y Z-buffer usan
    listas/tuplas y math estándar.
  - main() es asíncrona y cede al event loop en cada fotograma.
  - Misma estética: ASCII/pixel art rojo/negro, mariposa azul, estrellas,
    pétalos cayendo, arrastre, zoom, auto-rotación, cambio de modo y reinicio.

Controles:
  - Arrastrar (botón izquierdo): girar el ramo manualmente en 3D.
  - Rueda del mouse: hacer zoom.
  - Espacio: activar / pausar la auto-rotación suave.
  - M: alternar entre modo ASCII/Código y modo bloques pixel art.
  - R: reiniciar la transición de la mariposa y los pétalos.

Compilación web:
  pygbag --build .\main.py
"""

import asyncio
import math
import random
import sys

import pygame

# ---------------------------------------------------------------------------
# Configuración de ventana, grilla ASCII y cámara 3D
# ---------------------------------------------------------------------------
WIDTH = 980
HEIGHT = 820
FPS = 30

CELL_W = 8
CELL_H = 11
GRID_COLS = WIDTH // CELL_W
GRID_ROWS = HEIGHT // CELL_H

COLOR_FONDO = (5, 5, 7)
COLOR_HUD = (158, 162, 170)
COLOR_HUD_DIM = (96, 100, 108)

FOV = 2.62
CAM_DIST_INICIAL = 4.65
CAM_DIST_MIN = 2.65
CAM_DIST_MAX = 8.40

AUTO_ROT_VEL_Y = 0.28
SENSIBILIDAD_MOUSE = 0.0085
PITCH_MIN = -1.20
PITCH_MAX = 1.20

DURACION_REVELADO = 8.6
DURACION_DESVANECIMIENTO = 2.2

SEMILLA_RAMO = 2026
SEMILLA_ESTRELLAS = 123

# En navegador/móvil se procesa 1 de cada 2 puntos (mitad de carga por frame).
# En escritorio se conserva la geometría completa.
MOVIL = False
try:
    if sys.platform == "emscripten":
        import platform
        MOVIL = bool(platform.window.mobile())
except Exception:
    MOVIL = False
STRIDE_MOVIL = 2

ASCII_RAMP = r" .:-=+*/\|rcvjzntuoaexO0Q%&$B8#@"
N_ASCII = len(ASCII_RAMP)
IDX_ESTELA_FINA = ASCII_RAMP.index(".")
IDX_ESTELA_VIVA = ASCII_RAMP.index("*")
IDX_BF_ALA = ASCII_RAMP.index("B")
IDX_BF_BORDE = ASCII_RAMP.index("$")
IDX_BF_CUERPO = ASCII_RAMP.index("#")

NIVELES_LUM = 12

# ---------------------------------------------------------------------------
# Materiales e identificadores
# ---------------------------------------------------------------------------
MAT_WRAP = 0
MAT_STEM = 1
MAT_RIBBON = 2
MAT_LEAF = 3
MAT_PETAL = 4
MAT_PETAL_EDGE = 5
MAT_GOLD = 6
MAT_BF = 7

PALETAS_MATERIAL = {
    MAT_WRAP:       ((34, 34, 38),   (126, 130, 138), (226, 232, 238)),
    MAT_STEM:       ((48, 8, 16),    (138, 22, 40),   (222, 54, 76)),
    MAT_RIBBON:     ((76, 10, 22),   (194, 24, 52),   (255, 88, 114)),
    MAT_LEAF:       ((42, 46, 52),   (132, 140, 146), (228, 236, 240)),
    MAT_PETAL:      ((58, 6, 16),    (186, 20, 44),   (255, 74, 96)),
    MAT_PETAL_EDGE: ((92, 14, 28),   (226, 46, 74),   (255, 162, 174)),
    MAT_GOLD:       ((126, 72, 14),  (242, 182, 48),  (255, 244, 158)),
    MAT_BF:         ((28, 102, 178), (98, 208, 255),  (228, 250, 255)),
}


def normalizar(v):
    """Normaliza un vector 3D dado como tupla/lista."""
    x, y, z = v
    d = math.sqrt(x * x + y * y + z * z)
    if d < 1e-12:
        return (0.0, 0.0, 1.0)
    return (x / d, y / d, z / d)


LUZ_PRINCIPAL = normalizar((-0.38, 0.64, 0.67))
LUZ_BORDE = normalizar((0.62, 0.30, -0.72))
VISTA_DIR = (0.0, 0.0, 1.0)
LUZ_SPEC = (LUZ_PRINCIPAL[0], LUZ_PRINCIPAL[1], LUZ_PRINCIPAL[2] + 1.0)
ESCALA_PROY = FOV * GRID_ROWS * 0.44
CENTRO_COL = GRID_COLS * 0.5
CENTRO_ROW = GRID_ROWS * 0.49
ASPECTO_CELDA = CELL_W / CELL_H


def punto3(a, b, c):
    return (float(a), float(b), float(c))


def sumar3(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def dot3(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross3(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def linspace(a, b, n, endpoint=True):
    """Equivalente ligero a numpy.linspace para listas de floats."""
    if n <= 0:
        return []
    if n == 1:
        return [float(a)]
    denom = (n - 1) if endpoint else n
    paso = (float(b) - float(a)) / denom
    return [float(a) + i * paso for i in range(n)]


def mezclar_3(c0, c1, c2, t):
    t = max(0.0, min(1.0, float(t)))
    if t < 0.5:
        u = t * 2.0
        return (
            int(c0[0] + (c1[0] - c0[0]) * u),
            int(c0[1] + (c1[1] - c0[1]) * u),
            int(c0[2] + (c1[2] - c0[2]) * u),
        )
    u = (t - 0.5) * 2.0
    return (
        int(c1[0] + (c2[0] - c1[0]) * u),
        int(c1[1] + (c2[1] - c1[1]) * u),
        int(c1[2] + (c2[2] - c1[2]) * u),
    )


def mezclar_2(c0, c1, t):
    t = max(0.0, min(1.0, float(t)))
    return (
        int(c0[0] + (c1[0] - c0[0]) * t),
        int(c0[1] + (c1[1] - c0[1]) * t),
        int(c0[2] + (c1[2] - c0[2]) * t),
    )


def crear_base_ortonormal(direccion):
    """Construye una base ortonormal (u, v, n) alineada con 'direccion'."""
    n = normalizar(direccion)
    ref = (0.0, 1.0, 0.0)
    if abs(n[1]) > 0.92:
        ref = (0.0, 0.0, 1.0)
    u = normalizar(cross3(ref, n))
    v = normalizar(cross3(n, u))
    return u, v, n


def bezier_cuadratica(p0, p1, p2, t):
    """Evalúa una curva Bézier cuadrática 3D en un parámetro t."""
    omt = 1.0 - t
    a = omt * omt
    b = 2.0 * omt * t
    c = t * t
    return (
        a * p0[0] + b * p1[0] + c * p2[0],
        a * p0[1] + b * p1[1] + c * p2[1],
        a * p0[2] + b * p1[2] + c * p2[2],
    )


def generar_ramo_3d(semilla=SEMILLA_RAMO):
    """Geometría 3D densa del ramo con normales, materiales y fase de revelado."""
    rng = random.Random(semilla)

    posiciones = []
    normales = []
    mats = []
    revs = []
    jits = []

    def agregar(pts, nors, mat, rev):
        m = len(pts)
        if m == 0:
            return
        if isinstance(rev, (list, tuple)):
            rv = rev
        else:
            rv = [rev] * m
        for i in range(m):
            posiciones.append(pts[i])
            normales.append(normalizar(nors[i]))
            mats.append(mat)
            revs.append(max(0.0, min(1.0, float(rv[i]))))
            jits.append(rng.randint(-2, 2))

    # 1. Envoltorio / collar plisado y falda inferior
    nv_wrap, nt_wrap = 28, 82
    vs = linspace(0.0, 1.0, nv_wrap)
    ts = linspace(0.0, 2.0 * math.pi, nt_wrap, endpoint=False)

    pts_w = []
    nors_w = []
    rev_w = []
    for v in vs:
        for t in ts:
            pliegues = 1.0 + v * (0.10 * math.cos(6.0 * t + 0.3) + 0.045 * math.sin(11.0 * t))
            altura_borde = 0.24 - 0.14 * math.cos(t) + 0.10 * math.sin(3.0 * t + 0.5)
            y_wrap = -0.68 + v * (altura_borde + 0.68)
            r_wrap = (0.20 + (v ** 0.92) * 0.78) * pliegues
            pts_w.append((r_wrap * math.cos(t), y_wrap, r_wrap * math.sin(t)))
            nx_w = math.cos(t) - 0.16 * math.sin(6.0 * t + 0.3) * math.sin(t)
            nz_w = math.sin(t) + 0.16 * math.sin(6.0 * t + 0.3) * math.cos(t)
            nors_w.append((nx_w, -0.35, nz_w))
            rev_w.append(0.04 + v * 0.26 + (t / (2.0 * math.pi)) * 0.04)
    agregar(pts_w, nors_w, MAT_WRAP, rev_w)

    nv_sk, nt_sk = 18, 46
    vsk = linspace(0.0, 1.0, nv_sk)
    tsk = linspace(0.0, 2.0 * math.pi, nt_sk, endpoint=False)
    pts_sk_wrap, nors_sk_wrap, rev_sk_wrap = [], [], []
    pts_sk_stem, nors_sk_stem, rev_sk_stem = [], [], []
    for v in vsk:
        for t in tsk:
            r_sk = (0.21 + v * 0.22) * (1.0 + 0.08 * math.cos(5.0 * t))
            y_sk = -0.68 - v * 0.74
            p = (r_sk * math.cos(t), y_sk, r_sk * math.sin(t))
            n = (math.cos(t), 0.12, math.sin(t))
            rv = 0.01 + (1.0 - v) * 0.16
            if math.cos(2.0 * t + 0.2) > 0.35:
                pts_sk_stem.append(p)
                nors_sk_stem.append(n)
                rev_sk_stem.append(rv)
            else:
                pts_sk_wrap.append(p)
                nors_sk_wrap.append(n)
                rev_sk_wrap.append(rv)
    agregar(pts_sk_wrap, nors_sk_wrap, MAT_WRAP, rev_sk_wrap)
    agregar(pts_sk_stem, nors_sk_stem, MAT_STEM, rev_sk_stem)

    # Cinta y lazo ceñidos en la cintura
    tc = linspace(0.0, 2.0 * math.pi, 72, endpoint=False)
    for dy in (-0.045, -0.015, 0.015, 0.045):
        rc = 0.235
        pts_r = [(rc * math.cos(t), -0.68 + dy, rc * math.sin(t)) for t in tc]
        nors_r = [(math.cos(t), dy * 4.0, math.sin(t)) for t in tc]
        agregar(pts_r, nors_r, MAT_RIBBON, 0.20 + abs(dy))

    tl = linspace(0.0, 2.0 * math.pi, 36, endpoint=False)
    for signo in (-1.0, 1.0):
        for dr in (-0.025, 0.0, 0.025):
            pts_l = []
            nors_l = []
            for t in tl:
                lx = signo * (0.19 + (0.16 + dr) * math.cos(t))
                ly = -0.66 + (0.10 + dr * 0.6) * math.sin(t)
                lz = 0.25 + 0.06 * math.sin(t) * signo
                pts_l.append((lx, ly, lz))
                nors_l.append((math.cos(t) * 0.3 * signo, math.sin(t) * 0.4, 1.0))
            agregar(pts_l, nors_l, MAT_RIBBON, 0.25)

        t_tira = linspace(0.0, 1.0, 30)
        for ancho in (-0.025, 0.0, 0.025):
            pts_t = []
            nors_t = []
            rev_t = []
            for t in t_tira:
                tx = signo * (0.07 + 0.21 * t + 0.04 * math.sin(t * 4.5)) + ancho
                ty = -0.71 - 0.64 * t
                tz = 0.26 + 0.07 * math.sin(t * math.pi)
                pts_t.append((tx, ty, tz))
                nors_t.append((0.2 * signo, 0.0, 1.0))
                rev_t.append(0.24 + 0.06 * t)
            agregar(pts_t, nors_t, MAT_RIBBON, rev_t)

    # 2. Cúpula densa de 12 lirios
    lirios_spec = [
        ((0.00, 1.06, 0.14), (0.00, 0.92, 0.38), 0.56, 0.10),
    ]
    for i in range(5):
        ang = i * (2.0 * math.pi / 5.0) + 0.25
        rad_anillo = 0.56
        centro = (
            rad_anillo * math.cos(ang),
            0.78 + 0.08 * math.sin(ang * 2.0),
            rad_anillo * math.sin(ang),
        )
        dir_vec = (0.68 * math.cos(ang), 0.72, 0.68 * math.sin(ang))
        lirios_spec.append((centro, dir_vec, 0.49, ang * 0.7))
    for i in range(6):
        ang = i * (2.0 * math.pi / 6.0) + 0.52
        rad_anillo = 0.90
        centro = (
            rad_anillo * math.cos(ang),
            0.40 + 0.09 * math.cos(ang * 2.0),
            rad_anillo * math.sin(ang),
        )
        dir_vec = (0.88 * math.cos(ang), 0.44, 0.88 * math.sin(ang))
        lirios_spec.append((centro, dir_vec, 0.47, ang * 0.5 + 0.4))

    # 3. Tallos 3D
    for i, (destino, _, _, _) in enumerate(lirios_spec):
        ang = i * (2.0 * math.pi / len(lirios_spec))
        inicio = (
            0.16 * math.cos(ang) - destino[0] * 0.08,
            -1.46 + rng.uniform(-0.07, 0.07),
            0.16 * math.sin(ang) - destino[2] * 0.08,
        )
        control = (0.05 * math.cos(ang), -0.66, 0.05 * math.sin(ang))
        ts_stem = linspace(0.0, 1.0, 32)
        eje = [bezier_cuadratica(inicio, control, destino, t) for t in ts_stem]
        for phi in (0.0, 2.1, 4.2):
            off = (0.03 * math.cos(phi), 0.0, 0.03 * math.sin(phi))
            pts_stem = [(p[0] + off[0], p[1] + off[1], p[2] + off[2]) for p in eje]
            n_s = (math.cos(phi), 0.1, math.sin(phi))
            nors_stem = [n_s] * len(ts_stem)
            rev_stem = [0.06 + 0.28 * t for t in ts_stem]
            agregar(pts_stem, nors_stem, MAT_STEM, rev_stem)

    # 4. Hojas y sépalos en plata/gris claro
    n_hojas = 16
    for hi in range(n_hojas):
        ang = hi * (2.0 * math.pi / n_hojas) + rng.uniform(-0.10, 0.10)
        base = (
            0.22 * math.cos(ang),
            -0.18 + rng.uniform(-0.08, 0.08),
            0.22 * math.sin(ang),
        )
        largo = rng.uniform(1.06, 1.38)
        elev = rng.uniform(0.28, 0.72)
        punta = (largo * math.cos(ang), base[1] + elev, largo * math.sin(ang))
        ctrl = (0.55 * largo * math.cos(ang), base[1] + elev + 0.34, 0.55 * largo * math.sin(ang))
        lateral = (-math.sin(ang), 0.0, math.cos(ang))

        pts_h, nors_h, rev_h = [], [], []
        for u in linspace(0.06, 1.0, 14):
            c = bezier_cuadratica(base, ctrl, punta, u)
            ancho = 0.15 * math.sin(math.pi * (u ** 0.76))
            for v in linspace(-1.0, 1.0, 5):
                p = (
                    c[0] + lateral[0] * (v * ancho),
                    c[1] + lateral[1] * (v * ancho) - 0.03 * (v * v),
                    c[2] + lateral[2] * (v * ancho),
                )
                pts_h.append(p)
                nors_h.append((
                    0.4 * math.cos(ang) + lateral[0] * (v * 0.25),
                    0.85 + lateral[1] * (v * 0.25),
                    0.4 * math.sin(ang) + lateral[2] * (v * 0.25),
                ))
                rev_h.append(0.34 + 0.20 * u + (hi / n_hojas) * 0.025)
        agregar(pts_h, nors_h, MAT_LEAF, rev_h)

    # 5. Los 12 lirios 3D (pétalos, garganta y estambres dorados)
    flores_meta = []
    total_lirios = len(lirios_spec)
    for fi, (centro, direccion, radio, fase_rot) in enumerate(lirios_spec):
        u_ax, v_ax, n_ax = crear_base_ortonormal(direccion)
        rev_inicio = 0.55 + (fi / total_lirios) * 0.34
        flores_meta.append((centro, rev_inicio))

        # Garganta cálida dorada en el interior
        g_pts, g_nors = [], []
        for _ in range(28):
            gx = rng.gauss(0.0, 0.055)
            gy = rng.gauss(0.0, 0.055)
            gz = rng.gauss(0.0, 0.055)
            g_pts.append((
                centro[0] + gx * u_ax[0] + gy * v_ax[0] + abs(gz) * n_ax[0],
                centro[1] + gx * u_ax[1] + gy * v_ax[1] + abs(gz) * n_ax[1],
                centro[2] + gx * u_ax[2] + gy * v_ax[2] + abs(gz) * n_ax[2],
            ))
            g_nors.append(n_ax)
        agregar(g_pts, g_nors, MAT_GOLD, rev_inicio + 0.06)

        # 6 pétalos en dos verticilos con normales analíticas
        for verticulo in (0, 1):
            for k in range(3):
                ang = fase_rot + k * (2.0 * math.pi / 3.0) + (math.pi / 3.0 if verticulo == 1 else 0.0)
                dir_rad = (
                    math.cos(ang) * u_ax[0] + math.sin(ang) * v_ax[0],
                    math.cos(ang) * u_ax[1] + math.sin(ang) * v_ax[1],
                    math.cos(ang) * u_ax[2] + math.sin(ang) * v_ax[2],
                )
                dir_lat = (
                    -math.sin(ang) * u_ax[0] + math.cos(ang) * v_ax[0],
                    -math.sin(ang) * u_ax[1] + math.cos(ang) * v_ax[1],
                    -math.sin(ang) * u_ax[2] + math.cos(ang) * v_ax[2],
                )
                plen = radio * (1.06 if verticulo == 0 else 0.94)
                pwid = radio * (0.31 if verticulo == 0 else 0.35)

                pts_in, nors_in, rev_in = [], [], []
                pts_ed, nors_ed, rev_ed = [], [], []
                for u in linspace(0.06, 1.0, 12):
                    avance = plen * (0.14 * u + 0.86 * (u ** 1.08))
                    elev = plen * (0.48 * math.sin(u * 2.15) - 0.14 * (u ** 3))
                    if verticulo == 1:
                        elev += 0.03 * u

                    d_av = plen * (0.14 + 0.86 * 1.08 * (max(u, 1e-3) ** 0.08))
                    d_el = plen * (0.48 * 2.15 * math.cos(u * 2.15) - 0.42 * (u ** 2))
                    tang_u = (
                        dir_rad[0] * d_av + n_ax[0] * d_el,
                        dir_rad[1] * d_av + n_ax[1] * d_el,
                        dir_rad[2] * d_av + n_ax[2] * d_el,
                    )

                    ancho = pwid * math.sin(math.pi * (u ** 0.72)) * (1.0 - 0.10 * (u ** 3))
                    n_lat = 7 if ancho > 0.08 else 5
                    for v in linspace(-1.0, 1.0, n_lat):
                        curva = 0.045 * (1.0 - v * v) * math.sin(math.pi * u)
                        pos = (
                            centro[0] + dir_rad[0] * avance + dir_lat[0] * (v * ancho) + n_ax[0] * (elev + curva),
                            centro[1] + dir_rad[1] * avance + dir_lat[1] * (v * ancho) + n_ax[1] * (elev + curva),
                            centro[2] + dir_rad[2] * avance + dir_lat[2] * (v * ancho) + n_ax[2] * (elev + curva),
                        )
                        deriv_v = 0.09 * v * math.sin(math.pi * u)
                        tang_v = (
                            dir_lat[0] * ancho - n_ax[0] * deriv_v,
                            dir_lat[1] * ancho - n_ax[1] * deriv_v,
                            dir_lat[2] * ancho - n_ax[2] * deriv_v,
                        )
                        nor = cross3(tang_u, tang_v)
                        if dot3(nor, n_ax) < 0.0:
                            nor = (-nor[0], -nor[1], -nor[2])

                        rev_p = rev_inicio + 0.09 * u
                        if abs(v) > 0.88 or u > 0.94:
                            pts_ed.append(pos)
                            nors_ed.append(nor)
                            rev_ed.append(rev_p)
                        else:
                            pts_in.append(pos)
                            nors_in.append(nor)
                            rev_in.append(rev_p)

                agregar(pts_in, nors_in, MAT_PETAL, rev_in)
                agregar(pts_ed, nors_ed, MAT_PETAL_EDGE, rev_ed)

        # 6 estambres largos dorados + anteras brillantes
        for s_idx in range(6):
            ang = fase_rot + 0.25 + s_idx * (2.0 * math.pi / 6.0)
            dir_rad = (
                math.cos(ang) * u_ax[0] + math.sin(ang) * v_ax[0],
                math.cos(ang) * u_ax[1] + math.sin(ang) * v_ax[1],
                math.cos(ang) * u_ax[2] + math.sin(ang) * v_ax[2],
            )
            p0 = (
                centro[0] + n_ax[0] * 0.02,
                centro[1] + n_ax[1] * 0.02,
                centro[2] + n_ax[2] * 0.02,
            )
            p1 = (
                centro[0] + dir_rad[0] * (radio * 0.18) + n_ax[0] * (radio * 0.34),
                centro[1] + dir_rad[1] * (radio * 0.18) + n_ax[1] * (radio * 0.34),
                centro[2] + dir_rad[2] * (radio * 0.18) + n_ax[2] * (radio * 0.34),
            )
            p2 = (
                centro[0] + dir_rad[0] * (radio * 0.36) + n_ax[0] * (radio * 0.45),
                centro[1] + dir_rad[1] * (radio * 0.36) + n_ax[1] * (radio * 0.45),
                centro[2] + dir_rad[2] * (radio * 0.36) + n_ax[2] * (radio * 0.45),
            )

            ts_st = linspace(0.16, 0.95, 6)
            pts_st = [bezier_cuadratica(p0, p1, p2, t) for t in ts_st]
            nors_st = [n_ax] * len(pts_st)
            rev_st = [rev_inicio + 0.08 + 0.02 * t for t in ts_st]
            agregar(pts_st, nors_st, MAT_GOLD, rev_st)

            dir_an = (
                -math.sin(ang) * u_ax[0] + math.cos(ang) * v_ax[0],
                -math.sin(ang) * u_ax[1] + math.cos(ang) * v_ax[1],
                -math.sin(ang) * u_ax[2] + math.cos(ang) * v_ax[2],
            )
            pts_an = [
                (
                    p2[0] - dir_an[0] * 0.028,
                    p2[1] - dir_an[1] * 0.028,
                    p2[2] - dir_an[2] * 0.028,
                ),
                p2,
                (
                    p2[0] + dir_an[0] * 0.028,
                    p2[1] + dir_an[1] * 0.028,
                    p2[2] + dir_an[2] * 0.028,
                ),
            ]
            n_an = (n_ax[0] + dir_rad[0] * 0.3, n_ax[1] + dir_rad[1] * 0.3, n_ax[2] + dir_rad[2] * 0.3)
            agregar(pts_an, [n_an] * 3, MAT_GOLD, rev_inicio + 0.10)

    # 3 capullos cerrados en la corona superior
    capullos = [
        ((-0.42, 1.18, -0.34), (-0.36, 0.90, -0.26), 0.38),
        ((0.44, 1.15, 0.34), (0.38, 0.88, 0.28), 0.36),
        ((0.08, 1.16, -0.58), (0.06, 0.88, -0.46), 0.34),
    ]
    for ci, (centro, direccion, largo) in enumerate(capullos):
        u_ax, v_ax, n_ax = crear_base_ortonormal(direccion)
        pts_b, nors_b = [], []
        for u in linspace(0.0, 1.0, 10):
            r = largo * 0.28 * math.sin(math.pi * (u ** 0.72))
            n_th = 8 if r > 0.04 else 3
            for th0 in linspace(0.0, 2.0 * math.pi, n_th, endpoint=False):
                th = th0 + u * 0.7
                rad = (
                    math.cos(th) * u_ax[0] + math.sin(th) * v_ax[0],
                    math.cos(th) * u_ax[1] + math.sin(th) * v_ax[1],
                    math.cos(th) * u_ax[2] + math.sin(th) * v_ax[2],
                )
                pts_b.append((
                    centro[0] + n_ax[0] * (u * largo) + rad[0] * r,
                    centro[1] + n_ax[1] * (u * largo) + rad[1] * r,
                    centro[2] + n_ax[2] * (u * largo) + rad[2] * r,
                ))
                nors_b.append((rad[0] + n_ax[0] * 0.35, rad[1] + n_ax[1] * 0.35, rad[2] + n_ax[2] * 0.35))
        agregar(pts_b, nors_b, MAT_PETAL_EDGE, 0.70 + 0.06 * ci)

    return {
        "pos": posiciones,
        "nor": normales,
        "mat": mats,
        "rev": revs,
        "jit": jits,
        "flores": flores_meta,
    }


def construir_mariposa_3d():
    """Geometría local de la mariposa luminosa 3D."""
    ala_der, es_borde = [], []

    for r in linspace(0.18, 1.0, 9):
        for ang in linspace(-0.22, 1.38, 13):
            forma = 0.28 * (0.65 + 0.35 * math.sin(ang * 1.4))
            x = r * forma * math.cos(ang * 0.65)
            z = r * forma * 0.88 * math.sin(ang) + 0.04 * r
            y = 0.014 * math.sin(r * math.pi)
            ala_der.append((x, y, z))
            es_borde.append(r > 0.86 or ang > 1.24 or ang < -0.14)

    for r in linspace(0.16, 1.0, 6):
        for ang in linspace(-1.25, -0.16, 9):
            forma = 0.20 * (0.75 + 0.25 * math.cos(ang * 1.5))
            x = r * forma * math.cos(ang * 0.60)
            z = r * forma * math.sin(ang)
            y = -0.008 * r
            ala_der.append((x, y, z))
            es_borde.append(r > 0.85 or ang < -1.12)

    ala_izq = [(-x, y, z) for x, y, z in ala_der]
    wing_pts = ala_der + ala_izq
    wing_sides = [1.0] * len(ala_der) + [-1.0] * len(ala_izq)
    wing_edge = es_borde + es_borde

    body_z = linspace(-0.15, 0.17, 12)
    cuerpo = [(0.0, 0.0, z) for z in body_z]
    ant_t = linspace(0.1, 1.0, 4)
    ant_r = [(0.06 * t, 0.05 * t, 0.17 + 0.09 * t) for t in ant_t]
    ant_l = [(-x, y, z) for x, y, z in ant_r]
    body_pts = cuerpo + ant_r + ant_l

    return wing_pts, wing_sides, wing_edge, body_pts


def orbita_mariposa(t_norm, t_seg):
    """Posición 3D y dirección tangente de la mariposa en órbita."""
    def pos(tn, ts):
        ang = ts * 1.95
        if tn <= 1.0:
            y = -1.32 + tn * 2.75 + 0.12 * math.sin(ts * 3.0)
            r = 1.48 - 0.18 * math.sin(tn * math.pi)
        else:
            extra = tn - 1.0
            y = 1.43 + extra * 3.2
            r = 1.48 + extra * 2.6
        return (r * math.cos(ang), y, r * math.sin(ang))

    p0 = pos(t_norm, t_seg)
    p1 = pos(t_norm + 0.004, t_seg + 0.03)
    d = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    n = math.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2])
    if n > 1e-6:
        return p0, (d[0] / n, d[1] / n, d[2] / n)
    return p0, (0.0, 0.0, 1.0)


def crear_estrellas(semilla=SEMILLA_ESTRELLAS):
    """Estrellas sutiles y destellos en cruz sobre la grilla ASCII."""
    rng = random.Random(semilla)
    estrellas = []

    for _ in range(145):
        col = rng.randrange(1, GRID_COLS - 1)
        row = rng.randrange(1, GRID_ROWS - 4)
        estrellas.append({
            "col": col,
            "row": row,
            "fase": rng.uniform(0.0, math.tau),
            "vel": rng.uniform(0.8, 2.2),
            "tipo": "estrella",
            "char": rng.choice([".", ".", "+", "*"]),
        })

    for _ in range(14):
        col = rng.randrange(6, GRID_COLS - 6)
        row = rng.randrange(4, GRID_ROWS - 8)
        if 34 < col < GRID_COLS - 34 and 16 < row < GRID_ROWS - 18:
            continue
        estrellas.append({
            "col": col,
            "row": row,
            "fase": rng.uniform(0.0, math.tau),
            "vel": rng.uniform(0.9, 1.6),
            "tipo": "cruz",
            "largo": rng.randint(2, 3),
        })

    estrellas.append({
        "col": GRID_COLS // 2,
        "row": 3,
        "fase": 0.4,
        "vel": 1.1,
        "tipo": "cruz",
        "largo": 4,
    })
    return estrellas


def crear_halo_mariposa(radio=42):
    """Pre-renderiza un halo celeste aditivo sin tapar los lirios rojos."""
    tam = radio * 2
    surf = pygame.Surface((tam, tam))
    surf.fill((0, 0, 0))
    for r in range(radio, 0, -2):
        t = 1.0 - (r / radio)
        intens = t ** 2.2
        color = (int(20 * intens), int(58 * intens), int(92 * intens))
        pygame.draw.circle(surf, color, (radio, radio), r)
    return surf


class CacheGlifos:
    """Caché de glifos ASCII pre-renderizados por (carácter, material, nivel_lum)."""

    def __init__(self):
        nombres = ["Consolas", "DejaVu Sans Mono", "Courier New", "Menlo", "Monospace"]
        try:
            self.fuente = pygame.font.SysFont(nombres, CELL_H + 1, bold=True)
        except Exception:
            self.fuente = pygame.font.Font(None, CELL_H + 2)

        self.cache = {}
        self.rampas = {}
        for mat, (c0, c1, c2) in PALETAS_MATERIAL.items():
            self.rampas[mat] = [
                mezclar_3(c0, c1, c2, i / (NIVELES_LUM - 1))
                for i in range(NIVELES_LUM)
            ]
        self.cache_estrella = {}

    def obtener(self, char_idx, mat, lum_idx):
        clave = (char_idx, mat, lum_idx)
        surf = self.cache.get(clave)
        if surf is None:
            ch = ASCII_RAMP[char_idx]
            color = self.rampas[mat][lum_idx]
            surf = self.fuente.render(ch, True, color)
            self.cache[clave] = surf
        return surf

    def obtener_estrella(self, ch, nivel):
        clave = (ch, nivel)
        surf = self.cache_estrella.get(clave)
        if surf is None:
            c = mezclar_2(COLOR_FONDO, (220, 228, 240), nivel / 7.0)
            surf = self.fuente.render(ch, True, c)
            self.cache_estrella[clave] = surf
        return surf

    def color(self, mat, lum_idx):
        return self.rampas[mat][lum_idx]


async def main():
    pygame.init()
    pantalla = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Ramo de Lirios 3D - Arte Generativo ASCII")
    reloj = pygame.time.Clock()

    try:
        fuente_hud = pygame.font.SysFont(
            ["Consolas", "DejaVu Sans Mono", "Courier New"], 13
        )
    except Exception:
        fuente_hud = pygame.font.Font(None, 15)

    ramo = generar_ramo_3d()
    pos_base = ramo["pos"]
    nor_base = ramo["nor"]
    mat_base = ramo["mat"]
    rev_base = ramo["rev"]
    jit_base = ramo["jit"]
    flores_meta = ramo["flores"]

    if MOVIL and STRIDE_MOVIL > 1:
        pos_base = pos_base[::STRIDE_MOVIL]
        nor_base = nor_base[::STRIDE_MOVIL]
        mat_base = mat_base[::STRIDE_MOVIL]
        rev_base = rev_base[::STRIDE_MOVIL]
        jit_base = jit_base[::STRIDE_MOVIL]

    total_puntos = len(pos_base)
    total_flores = len(flores_meta)

    wing_pts, wing_sides, wing_edge, body_pts = construir_mariposa_3d()
    halo_bf = crear_halo_mariposa(radio=42)
    estrellas = crear_estrellas()
    cache = CacheGlifos()

    rng_efectos = random.Random()

    rot_x = 0.24
    rot_y = -0.32
    cam_dist = CAM_DIST_INICIAL
    auto_rotacion = True
    modo_pixel = False
    arrastrando = False
    ultimo_mouse = (0, 0)

    tiempo_revelado = 0.0
    tiempo_global = 0.0
    petalos_cayendo = []
    estela_bf = []
    acum_estela = 0.0
    acum_petalo = 0.0
    total_letras = 0

    # Z-buffer ligero: índice de celda -> (z, char_idx, mat, lum_idx)
    celdas = {}
    celdas_get = celdas.get

    # Alias locales para el bucle caliente (evita búsquedas repetidas)
    lp0, lp1, lp2 = LUZ_PRINCIPAL
    lb0, lb1, lb2 = LUZ_BORDE
    ls0, ls1, ls2 = LUZ_SPEC
    base_ch = N_ASCII - 2
    max_ch = N_ASCII - 1
    max_lum = NIVELES_LUM - 1
    redondear = round

    def rotar(p):
        x, y, z = p
        return (
            cy * x + sy * z,
            m10 * x + cx * y + m12 * z,
            m20 * x + sx * y + m22 * z,
        )

    ejecutando = True
    while ejecutando:
        # Cede al event loop de asyncio en cada fotograma (requerido por pygbag).
        await asyncio.sleep(0)

        dt = min(reloj.tick(FPS) / 1000.0, 0.06)
        tiempo_global += dt

        # ------------------- Eventos e interactividad -------------------
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                ejecutando = False
            elif evento.type == pygame.KEYDOWN:
                if evento.key == pygame.K_ESCAPE:
                    ejecutando = False
                elif evento.key == pygame.K_SPACE:
                    auto_rotacion = not auto_rotacion
                elif evento.key == pygame.K_m:
                    modo_pixel = not modo_pixel
                elif evento.key == pygame.K_r:
                    tiempo_revelado = 0.0
                    petalos_cayendo.clear()
                    estela_bf.clear()
                    acum_estela = 0.0
                    acum_petalo = 0.0
            elif evento.type == pygame.MOUSEBUTTONDOWN:
                if evento.button == 1:
                    arrastrando = True
                    ultimo_mouse = evento.pos
            elif evento.type == pygame.MOUSEBUTTONUP:
                if evento.button == 1:
                    arrastrando = False
            elif evento.type == pygame.MOUSEMOTION and arrastrando:
                mx, my = evento.pos
                dx = mx - ultimo_mouse[0]
                dy = my - ultimo_mouse[1]
                ultimo_mouse = (mx, my)
                rot_y += dx * SENSIBILIDAD_MOUSE
                rot_x = max(PITCH_MIN, min(PITCH_MAX, rot_x + dy * SENSIBILIDAD_MOUSE))
            elif evento.type == pygame.MOUSEWHEEL:
                cam_dist = max(CAM_DIST_MIN, min(CAM_DIST_MAX, cam_dist - evento.y * 0.34))

        if auto_rotacion and not arrastrando:
            rot_y += AUTO_ROT_VEL_Y * dt

        tiempo_revelado += dt
        t_norm = tiempo_revelado / DURACION_REVELADO

        if tiempo_revelado <= DURACION_REVELADO:
            alpha_bf = 1.0
        else:
            alpha_bf = max(0.0, 1.0 - (tiempo_revelado - DURACION_REVELADO) / DURACION_DESVANECIMIENTO)

        # Matriz de rotación Y -> X en tupla plana (sin numpy)
        cy = math.cos(rot_y)
        sy = math.sin(rot_y)
        cx = math.cos(rot_x)
        sx = math.sin(rot_x)
        m10 = sx * sy
        m12 = -sx * cy
        m20 = -cx * sy
        m22 = cx * cy

        # ------------------- Actualizar mariposa y estela ---------------
        pos_bf, dir_bf = orbita_mariposa(t_norm, tiempo_revelado)
        if alpha_bf > 0.02:
            acum_estela += dt
            while acum_estela >= 0.028:
                acum_estela -= 0.028
                estela_bf.append({
                    "pos": (
                        pos_bf[0] + rng_efectos.uniform(-0.08, 0.08),
                        pos_bf[1] + rng_efectos.uniform(-0.08, 0.08),
                        pos_bf[2] + rng_efectos.uniform(-0.08, 0.08),
                    ),
                    "vida": 1.0,
                    "brillo": alpha_bf,
                })

        if estela_bf:
            nuevos = []
            for p in estela_bf:
                vida = p["vida"] - dt * 1.1
                if vida > 0.0:
                    px, py, pz = p["pos"]
                    nuevos.append({
                        "pos": (px, py + dt * 0.06, pz),
                        "vida": vida,
                        "brillo": p["brillo"],
                    })
            estela_bf = nuevos

        # ------------------- Actualizar pétalos cayendo -----------------
        flores_abiertas = sum(1 for _, rev_f in flores_meta if t_norm >= rev_f)
        if flores_abiertas >= 3:
            acum_petalo += dt
            if acum_petalo >= 0.65 and len(petalos_cayendo) < 14:
                acum_petalo = 0.0
                idx_f = rng_efectos.randrange(flores_abiertas)
                cf = flores_meta[idx_f][0]
                petalos_cayendo.append({
                    "pos": (
                        cf[0] + rng_efectos.uniform(-0.28, 0.28),
                        cf[1] + rng_efectos.uniform(-0.28, 0.28),
                        cf[2] + rng_efectos.uniform(-0.28, 0.28),
                    ),
                    "vel_y": -rng_efectos.uniform(0.28, 0.48),
                    "fase": rng_efectos.uniform(0.0, math.tau),
                    "vida": 1.0,
                })

        if petalos_cayendo:
            nuevos = []
            for p in petalos_cayendo:
                px, py, pz = p["pos"]
                px += math.sin(tiempo_global * 2.2 + p["fase"]) * 0.16 * dt
                py += p["vel_y"] * dt
                pz += math.cos(tiempo_global * 1.7 + p["fase"]) * 0.10 * dt
                vida = p["vida"] - dt * 0.19
                if vida > 0.0 and py > -1.85:
                    p["pos"] = (px, py, pz)
                    p["vida"] = vida
                    nuevos.append(p)
            petalos_cayendo = nuevos

        # ------------------- Fondo y campo de estrellas ASCII -----------
        pantalla.fill(COLOR_FONDO)
        blit_fn = pantalla.blit
        rect_fn = pygame.draw.rect

        for est in estrellas:
            pulso = (math.sin(tiempo_global * est["vel"] + est["fase"]) + 1.0) * 0.5
            if est["tipo"] == "estrella":
                if pulso < 0.22:
                    continue
                niv = min(7, 1 + int(pulso * 6.5))
                blit_fn(cache.obtener_estrella(est["char"], niv), (est["col"] * CELL_W, est["row"] * CELL_H))
            else:
                if pulso < 0.30:
                    continue
                niv_c = min(7, 3 + int(pulso * 4.5))
                cc, rr = est["col"], est["row"]
                blit_fn(cache.obtener_estrella("+", niv_c), (cc * CELL_W, rr * CELL_H))
                for k in range(1, est["largo"] + 1):
                    niv_r = max(1, niv_c - k - 1)
                    if cc + k < GRID_COLS:
                        blit_fn(cache.obtener_estrella("-", niv_r), ((cc + k) * CELL_W, rr * CELL_H))
                    if cc - k >= 0:
                        blit_fn(cache.obtener_estrella("-", niv_r), ((cc - k) * CELL_W, rr * CELL_H))
                    if rr + k < GRID_ROWS:
                        blit_fn(cache.obtener_estrella("|", niv_r), (cc * CELL_W, (rr + k) * CELL_H))
                    if rr - k >= 0:
                        blit_fn(cache.obtener_estrella("|", niv_r), (cc * CELL_W, (rr - k) * CELL_H))

        celdas.clear()

        # ------------------- Proyección y sombreado del ramo ------------
        for i in range(total_puntos):
            if rev_base[i] > t_norm:
                continue

            x, y, z = pos_base[i]
            xr = cy * x + sy * z
            yr = m10 * x + cx * y + m12 * z
            zr = m20 * x + sx * y + m22 * z
            dist = cam_dist - zr
            if dist <= 0.30:
                continue

            esc = ESCALA_PROY / dist
            col = int(redondear(CENTRO_COL + (xr * esc) / ASPECTO_CELDA))
            row = int(redondear(CENTRO_ROW - yr * esc))
            if col < 0 or col >= GRID_COLS or row < 0 or row >= GRID_ROWS:
                continue

            nx, ny, nz = nor_base[i]
            nrx = cy * nx + sy * nz
            nry = m10 * nx + cx * ny + m12 * nz
            nrz = m20 * nx + sx * ny + m22 * nz

            ndotl = abs(nrx * lp0 + nry * lp1 + nrz * lp2)
            ndotv = abs(nrz)
            rim = 1.0 - ndotv
            rim_vista = rim ** 2.2
            rim_back = nrx * lb0 + nry * lb1 + nrz * lb2
            if rim_back < 0.0:
                rim_back = 0.0
            elif rim_back > 1.0:
                rim_back = 1.0
            spec_base = (nrx * ls0 + nry * ls1 + nrz * ls2) * 0.5
            if spec_base < 0.0:
                spec_base = 0.0
            elif spec_base > 1.0:
                spec_base = 1.0
            s2 = spec_base * spec_base
            s4 = s2 * s2
            spec = s4 * s4

            z_norm = (zr + 1.45) / 2.90
            if z_norm < 0.0:
                z_norm = 0.0
            elif z_norm > 1.0:
                z_norm = 1.0

            lum = 0.12 + 0.54 * ndotl + 0.22 * rim_vista + 0.14 * rim_back + 0.24 * spec + 0.22 * z_norm
            flash = 1.0 - (t_norm - rev_base[i]) / 0.045
            if flash < 0.0:
                flash = 0.0
            elif flash > 1.0:
                flash = 1.0
            lum += 0.35 * flash
            if lum < 0.08:
                lum = 0.08
            elif lum > 1.0:
                lum = 1.0

            ch_idx = int(lum * base_ch) + 1 + jit_base[i]
            if ch_idx < 1:
                ch_idx = 1
            elif ch_idx > max_ch:
                ch_idx = max_ch
            lum_idx = int(lum * max_lum)
            if lum_idx < 0:
                lum_idx = 0
            elif lum_idx > max_lum:
                lum_idx = max_lum

            fi = row * GRID_COLS + col
            anterior = celdas_get(fi)
            if anterior is None or zr > anterior[0]:
                celdas[fi] = (zr, ch_idx, mat_base[i], lum_idx)

        # ------------------- Pétalos cayendo en el Z-buffer -------------
        for i, p in enumerate(petalos_cayendo):
            px, py, pz = rotar(p["pos"])
            dist = cam_dist - pz
            if dist <= 0.30:
                continue
            esc = ESCALA_PROY / dist
            cc = int(round(CENTRO_COL + (px * esc) / ASPECTO_CELDA))
            rr = int(round(CENTRO_ROW - py * esc))
            if 0 <= cc < GRID_COLS and 0 <= rr < GRID_ROWS:
                fi = rr * GRID_COLS + cc
                anterior = celdas.get(fi)
                if anterior is None or pz > anterior[0]:
                    celdas[fi] = (
                        pz,
                        10 + (i % 7),
                        MAT_PETAL_EDGE if i % 2 == 0 else MAT_PETAL,
                        max(2, int(p["vida"] * (NIVELES_LUM - 2))),
                    )

        # ------------------- Renderizar grilla ocupada ------------------
        total_letras = len(celdas)
        if modo_pixel:
            for fi, (_, _, mat, lum_idx) in celdas.items():
                cc = fi % GRID_COLS
                rr = fi // GRID_COLS
                rect_fn(pantalla, cache.color(mat, lum_idx),
                        (cc * CELL_W + 1, rr * CELL_H + 1, CELL_W - 1, CELL_H - 1))
        else:
            obtener_glifo = cache.obtener
            for fi, (_, ch_idx, mat, lum_idx) in celdas.items():
                cc = fi % GRID_COLS
                rr = fi // GRID_COLS
                blit_fn(obtener_glifo(ch_idx, mat, lum_idx), (cc * CELL_W, rr * CELL_H))

        # ------------------- Estela luminosa de la mariposa -------------
        for p in estela_bf:
            ex, ey, ez = rotar(p["pos"])
            dist = cam_dist - ez
            if dist <= 0.30:
                continue
            esc = ESCALA_PROY / dist
            cc = int(round(CENTRO_COL + (ex * esc) / ASPECTO_CELDA))
            rr = int(round(CENTRO_ROW - ey * esc))
            if 0 <= cc < GRID_COLS and 0 <= rr < GRID_ROWS:
                intens = max(0.0, min(1.0, p["vida"] * p["brillo"]))
                lum_e = int(intens * (NIVELES_LUM - 1))
                if modo_pixel:
                    rect_fn(pantalla, cache.color(MAT_BF, lum_e),
                            (cc * CELL_W + 1, rr * CELL_H + 1, CELL_W - 2, CELL_H - 2))
                else:
                    ch_e = IDX_ESTELA_VIVA if intens > 0.55 else IDX_ESTELA_FINA
                    blit_fn(cache.obtener(ch_e, MAT_BF, lum_e), (cc * CELL_W, rr * CELL_H))

        # ------------------- Mariposa luminosa azul/celeste -------------
        if alpha_bf > 0.01:
            u_bf, v_bf, n_bf = crear_base_ortonormal(dir_bf)
            angulo_aleteo = 0.32 + 0.72 * math.sin(tiempo_revelado * 11.5)

            # Halo celeste aditivo que deja brillar los lirios rojos a través
            bc = rotar(pos_bf)
            bcd = cam_dist - bc[2]
            if bcd > 0.30:
                esc_h = ESCALA_PROY / bcd
                hx = int(CENTRO_COL * CELL_W + bc[0] * esc_h * CELL_H)
                hy = int((CENTRO_ROW - bc[1] * esc_h) * CELL_H)
                halo_bf.set_alpha(int(alpha_bf * 255))
                blit_fn(
                    halo_bf,
                    (hx - halo_bf.get_width() // 2, hy - halo_bf.get_height() // 2),
                    special_flags=pygame.BLEND_RGB_ADD,
                )

            lum_in = max(0, int(alpha_bf * (NIVELES_LUM - 3)))
            lum_bd = max(0, int(alpha_bf * (NIVELES_LUM - 1)))

            for i, wp in enumerate(wing_pts):
                lado = wing_sides[i]
                angulo = lado * angulo_aleteo
                ca = math.cos(angulo)
                sa = math.sin(angulo)
                wx = wp[0] * ca - wp[1] * sa
                wy = wp[0] * sa + wp[1] * ca
                wz = wp[2]
                mundo = (
                    pos_bf[0] + wx * u_bf[0] + wy * v_bf[0] + wz * n_bf[0],
                    pos_bf[1] + wx * u_bf[1] + wy * v_bf[1] + wz * n_bf[1],
                    pos_bf[2] + wx * u_bf[2] + wy * v_bf[2] + wz * n_bf[2],
                )
                px, py, pz = rotar(mundo)
                dist = cam_dist - pz
                if dist <= 0.30:
                    continue
                esc = ESCALA_PROY / dist
                cc = int(round(CENTRO_COL + (px * esc) / ASPECTO_CELDA))
                rr = int(round(CENTRO_ROW - py * esc))
                if 0 <= cc < GRID_COLS and 0 <= rr < GRID_ROWS:
                    borde = wing_edge[i]
                    lum = lum_bd if borde else lum_in
                    if modo_pixel:
                        rect_fn(pantalla, cache.color(MAT_BF, lum),
                                (cc * CELL_W + 1, rr * CELL_H + 1, CELL_W - 1, CELL_H - 1))
                    else:
                        ch_b = IDX_BF_BORDE if borde else IDX_BF_ALA
                        blit_fn(cache.obtener(ch_b, MAT_BF, lum), (cc * CELL_W, rr * CELL_H))

            for bp in body_pts:
                mundo = (
                    pos_bf[0] + bp[0] * u_bf[0] + bp[1] * v_bf[0] + bp[2] * n_bf[0],
                    pos_bf[1] + bp[0] * u_bf[1] + bp[1] * v_bf[1] + bp[2] * n_bf[1],
                    pos_bf[2] + bp[0] * u_bf[2] + bp[1] * v_bf[2] + bp[2] * n_bf[2],
                )
                px, py, pz = rotar(mundo)
                dist = cam_dist - pz
                if dist <= 0.30:
                    continue
                esc = ESCALA_PROY / dist
                cc = int(round(CENTRO_COL + (px * esc) / ASPECTO_CELDA))
                rr = int(round(CENTRO_ROW - py * esc))
                if 0 <= cc < GRID_COLS and 0 <= rr < GRID_ROWS:
                    if modo_pixel:
                        rect_fn(pantalla, cache.color(MAT_BF, lum_bd),
                                (cc * CELL_W + 1, rr * CELL_H + 1, CELL_W - 1, CELL_H - 1))
                    else:
                        blit_fn(cache.obtener(IDX_BF_CUERPO, MAT_BF, lum_bd),
                                (cc * CELL_W, rr * CELL_H))

        # ------------------- Lectura terminal minimalista ---------------
        etiqueta_modo = "Pixel" if modo_pixel else "ASCII"
        rot_str = "ON" if auto_rotacion else "OFF"
        linea1 = f"lilies open {flores_abiertas}/{total_flores}   • petals falling {len(petalos_cayendo)}"
        sufijo_movil = "  [movil 1/2]" if MOVIL else ""
        linea2 = f"letters {total_letras:,}{sufijo_movil}"
        linea3 = f"[Arrastrar] Rotar  [Rueda] Zoom  [Espacio] Auto {rot_str}  [M] {etiqueta_modo}  [R] Reiniciar"

        blit_fn(fuente_hud.render(linea1, True, COLOR_HUD), (22, HEIGHT - 66))
        blit_fn(fuente_hud.render(linea2, True, COLOR_HUD), (22, HEIGHT - 48))
        blit_fn(fuente_hud.render(linea3, True, COLOR_HUD_DIM), (22, HEIGHT - 26))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
