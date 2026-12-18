# -*- coding: utf-8 -*-
"""
Ramo de Lirios 3D en ASCII / Arte Generativo (pygame / pygame-ce + numpy).

Estética basada en renderizado ASCII 3D con Z-buffer sobre fondo negro puro:
- Grilla monospace densa con iluminación 3D real (luz principal, contra-luz
  de borde y brillo especular) mapeada a una rampa de caracteres ASCII.
- Paleta dominante en rojos, carmesí y rubí profundos para los lirios,
  hojas y envoltorio en contraste plata/gris claro y centros/estambres dorados.
- Estrellas y destellos ASCII en cruz parpadeantes alrededor del ramo,
  además de pétalos cayendo suavemente en 3D.
- Transición inicial con una mariposa luminosa azul/celeste orbitando en 3D
  que revela primero envoltorio y tallos, luego hojas y finalmente hace
  aparecer los lirios uno por uno, desvaneciéndose suavemente al terminar.

Controles:
- Arrastrar (botón izquierdo): girar el ramo manualmente en 3D.
- Rueda del mouse: hacer zoom.
- Espacio: activar / pausar la auto-rotación suave.
- M: alternar entre modo ASCII/Código y modo bloques pixel art.
- R: reiniciar la transición de la mariposa y los pétalos.

Requisitos:
  pip install pygame numpy
  (totalmente compatible con pygame-ce)
"""

import math
import numpy as np
import pygame

# ---------------------------------------------------------------------------
# Configuración de ventana, grilla ASCII y cámara 3D
# ---------------------------------------------------------------------------
WIDTH = 980
HEIGHT = 820
FPS = 30

# Tamaño de celda de la grilla monospace (~9,000 celdas en pantalla)
CELL_W = 8
CELL_H = 11
GRID_COLS = WIDTH // CELL_W
GRID_ROWS = HEIGHT // CELL_H

COLOR_FONDO = (5, 5, 7)              # Negro puro #050507
COLOR_HUD = (158, 162, 170)          # Lectura terminal sutil (gris plata)
COLOR_HUD_DIM = (96, 100, 108)

FOV = 2.62                           # Encuadre amplio y escultórico del ramo
CAM_DIST_INICIAL = 4.65              # Distancia inicial de la cámara
CAM_DIST_MIN = 2.65                  # Acercamiento máximo
CAM_DIST_MAX = 8.40                  # Alejamiento máximo

AUTO_ROT_VEL_Y = 0.28                # Auto-rotación suave en eje Y (rad/s)
SENSIBILIDAD_MOUSE = 0.0085          # Sensibilidad de rotación manual
PITCH_MIN = -1.20
PITCH_MAX = 1.20

DURACION_REVELADO = 8.6              # Segundos de vuelo y revelación principal
DURACION_DESVANECIMIENTO = 2.2       # Segundos del fade-out de la mariposa

# Rampa ASCII densa fiel al estilo de arte ASCII 3D sombreado
ASCII_RAMP = " .:-=+*/\\|rcvjzntuoaexO0Q%&$B8#@"
N_ASCII = len(ASCII_RAMP)
IDX_ESTELA_FINA = ASCII_RAMP.index(".")
IDX_ESTELA_VIVA = ASCII_RAMP.index("*")
IDX_BF_ALA = ASCII_RAMP.index("B")
IDX_BF_BORDE = ASCII_RAMP.index("$")
IDX_BF_CUERPO = ASCII_RAMP.index("#")

NIVELES_LUM = 12                     # Niveles cuantizados de color por material

# ---------------------------------------------------------------------------
# Materiales e identificadores
# ---------------------------------------------------------------------------
MAT_WRAP = 0          # Papel envoltorio plata/gris claro con pliegues
MAT_STEM = 1          # Tallos en carmesí oscuro / rubí
MAT_RIBBON = 2        # Cinta y lazo carmesí vivo
MAT_LEAF = 3          # Hojas y collar en blanco-plata / gris frío
MAT_PETAL = 4         # Pétalos de lirio en rojo, carmesí y rubí
MAT_PETAL_EDGE = 5    # Bordes de pétalos con brillo carmesí-rosado
MAT_GOLD = 6          # Centros y estambres dorados / amarillo cálido
MAT_BF = 7            # Mariposa luminosa azul / celeste

# Rampas RGB por material (sombra profunda -> tono medio -> luz brillante)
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

# Direcciones de iluminación en espacio de cámara
LUZ_PRINCIPAL = np.array([-0.38, 0.64, 0.67], dtype=np.float32)
LUZ_PRINCIPAL /= np.linalg.norm(LUZ_PRINCIPAL)
LUZ_BORDE = np.array([0.62, 0.30, -0.72], dtype=np.float32)
LUZ_BORDE /= np.linalg.norm(LUZ_BORDE)
VISTA_DIR = np.array([0.0, 0.0, 1.0], dtype=np.float32)


def mezclar_3(c0, c1, c2, t):
    """Interpola suavemente entre 3 colores RGB (sombra, medio, brillo)."""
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
    """Interpola linealmente entre dos colores RGB."""
    t = max(0.0, min(1.0, float(t)))
    return (
        int(c0[0] + (c1[0] - c0[0]) * t),
        int(c0[1] + (c1[1] - c0[1]) * t),
        int(c0[2] + (c1[2] - c0[2]) * t),
    )


def crear_base_ortonormal(direccion):
    """Construye una base ortonormal (u, v, n) alineada con 'direccion'."""
    n = np.asarray(direccion, dtype=np.float32)
    n = n / (np.linalg.norm(n) + 1e-8)
    ref = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    if abs(float(np.dot(n, ref))) > 0.92:
        ref = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    u = np.cross(ref, n)
    u /= (np.linalg.norm(u) + 1e-8)
    v = np.cross(n, u)
    v /= (np.linalg.norm(v) + 1e-8)
    return u, v, n


def bezier_cuadratica(p0, p1, p2, t):
    """Evalúa una curva Bézier cuadrática 3D para un array 1D de parámetros t."""
    t = np.asarray(t, dtype=np.float32)[:, None]
    omt = 1.0 - t
    return (omt * omt) * p0 + 2.0 * omt * t * p1 + (t * t) * p2


def generar_ramo_3d(semilla=2026):
    """
    Genera la geometría 3D densa del ramo de lirios con normales reales
    para el sombreado ASCII / Z-buffer.
    """
    rng = np.random.default_rng(semilla)

    pos_list = []
    nor_list = []
    mat_list = []
    rev_list = []
    jitter_list = []

    def agregar(pts, nors, mat, rev):
        pts = np.asarray(pts, dtype=np.float32).reshape(-1, 3)
        nors = np.asarray(nors, dtype=np.float32).reshape(-1, 3)
        m = len(pts)
        if m == 0:
            return
        normas = np.linalg.norm(nors, axis=1, keepdims=True) + 1e-8
        pos_list.append(pts)
        nor_list.append(nors / normas)
        mat_list.append(np.full(m, mat, dtype=np.int32))
        rev_list.append(np.broadcast_to(np.asarray(rev, dtype=np.float32), (m,)).copy())
        jitter_list.append(rng.integers(-2, 3, size=m, dtype=np.int32))

    # 1. Envoltorio / collar plisado y falda inferior
    nv_wrap, nt_wrap = 28, 82
    vs = np.linspace(0.0, 1.0, nv_wrap)
    ts = np.linspace(0.0, 2.0 * math.pi, nt_wrap, endpoint=False)
    vv, tt = np.meshgrid(vs, ts, indexing="ij")

    pliegues = 1.0 + vv * (0.10 * np.cos(6.0 * tt + 0.3) + 0.045 * np.sin(11.0 * tt))
    altura_borde = 0.24 - 0.14 * np.cos(tt) + 0.10 * np.sin(3.0 * tt + 0.5)
    y_wrap = -0.68 + vv * (altura_borde + 0.68)
    r_wrap = (0.20 + (vv ** 0.92) * 0.78) * pliegues
    x_wrap = r_wrap * np.cos(tt)
    z_wrap = r_wrap * np.sin(tt)

    pts_w = np.stack([x_wrap, y_wrap, z_wrap], axis=-1).reshape(-1, 3)
    nx_w = np.cos(tt) - 0.16 * np.sin(6.0 * tt + 0.3) * np.sin(tt)
    nz_w = np.sin(tt) + 0.16 * np.sin(6.0 * tt + 0.3) * np.cos(tt)
    ny_w = np.full_like(nx_w, -0.35)
    nors_w = np.stack([nx_w, ny_w, nz_w], axis=-1).reshape(-1, 3)
    rev_w = (0.04 + vv * 0.26 + (tt / (2.0 * math.pi)) * 0.04).reshape(-1)
    agregar(pts_w, nors_w, MAT_WRAP, rev_w)

    # Falda inferior acampanada
    nv_sk, nt_sk = 18, 46
    vsk = np.linspace(0.0, 1.0, nv_sk)
    tsk = np.linspace(0.0, 2.0 * math.pi, nt_sk, endpoint=False)
    vv, tt = np.meshgrid(vsk, tsk, indexing="ij")
    r_sk = (0.21 + vv * 0.22) * (1.0 + 0.08 * np.cos(5.0 * tt))
    y_sk = -0.68 - vv * 0.74
    pts_sk = np.stack([r_sk * np.cos(tt), y_sk, r_sk * np.sin(tt)], axis=-1).reshape(-1, 3)
    nors_sk = np.stack([np.cos(tt), np.full_like(tt, 0.12), np.sin(tt)], axis=-1).reshape(-1, 3)
    rev_sk = (0.01 + (1.0 - vv) * 0.16).reshape(-1)
    mat_sk_mask = (np.cos(2.0 * tt + 0.2) > 0.35).reshape(-1)
    agregar(pts_sk[~mat_sk_mask], nors_sk[~mat_sk_mask], MAT_WRAP, rev_sk[~mat_sk_mask])
    agregar(pts_sk[mat_sk_mask], nors_sk[mat_sk_mask], MAT_STEM, rev_sk[mat_sk_mask])

    # Cinta y lazo en la cintura
    tc = np.linspace(0.0, 2.0 * math.pi, 72, endpoint=False)
    for dy in (-0.045, -0.015, 0.015, 0.045):
        rc = 0.235
        pts_r = np.stack([rc * np.cos(tc), np.full_like(tc, -0.68 + dy), rc * np.sin(tc)], axis=1)
        nors_r = np.stack([np.cos(tc), np.full_like(tc, dy * 4.0), np.sin(tc)], axis=1)
        agregar(pts_r, nors_r, MAT_RIBBON, 0.20 + abs(dy))

    tl = np.linspace(0.0, 2.0 * math.pi, 36, endpoint=False)
    for signo in (-1.0, 1.0):
        for dr in (-0.025, 0.0, 0.025):
            lx = signo * (0.19 + (0.16 + dr) * np.cos(tl))
            ly = -0.66 + (0.10 + dr * 0.6) * np.sin(tl)
            lz = 0.25 + 0.06 * np.sin(tl) * signo
            n_l = np.stack([np.cos(tl) * 0.3 * signo, np.sin(tl) * 0.4, np.ones_like(tl)], axis=1)
            agregar(np.stack([lx, ly, lz], axis=1), n_l, MAT_RIBBON, 0.25)

        t_tira = np.linspace(0.0, 1.0, 30)
        for ancho in (-0.025, 0.0, 0.025):
            tx = signo * (0.07 + 0.21 * t_tira + 0.04 * np.sin(t_tira * 4.5)) + ancho
            ty = -0.71 - 0.64 * t_tira
            tz = 0.26 + 0.07 * np.sin(t_tira * math.pi)
            n_t = np.stack([np.full_like(t_tira, 0.2 * signo), np.zeros_like(t_tira), np.ones_like(t_tira)], axis=1)
            agregar(np.stack([tx, ty, tz], axis=1), n_t, MAT_RIBBON, 0.24 + 0.06 * t_tira)

    # 2. Cúpula de 12 lirios
    lirios_spec = [
        (np.array([0.00, 1.06, 0.14], dtype=np.float32), [0.00, 0.92, 0.38], 0.56, 0.10),
    ]
    for i in range(5):
        ang = i * (2.0 * math.pi / 5.0) + 0.25
        rad_anillo = 0.56
        centro = np.array([
            rad_anillo * math.cos(ang),
            0.78 + 0.08 * math.sin(ang * 2.0),
            rad_anillo * math.sin(ang),
        ], dtype=np.float32)
        lirios_spec.append((centro, [0.68 * math.cos(ang), 0.72, 0.68 * math.sin(ang)], 0.49, ang * 0.7))

    for i in range(6):
        ang = i * (2.0 * math.pi / 6.0) + 0.52
        rad_anillo = 0.90
        centro = np.array([
            rad_anillo * math.cos(ang),
            0.40 + 0.09 * math.cos(ang * 2.0),
            rad_anillo * math.sin(ang),
        ], dtype=np.float32)
        lirios_spec.append((centro, [0.88 * math.cos(ang), 0.44, 0.88 * math.sin(ang)], 0.47, ang * 0.5 + 0.4))

    # 3. Tallos 3D
    for i, (destino, _, _, _) in enumerate(lirios_spec):
        ang = i * (2.0 * math.pi / len(lirios_spec))
        inicio = np.array([
            0.16 * math.cos(ang) - destino[0] * 0.08,
            -1.46 + rng.uniform(-0.07, 0.07),
            0.16 * math.sin(ang) - destino[2] * 0.08,
        ], dtype=np.float32)
        control = np.array([0.05 * math.cos(ang), -0.66, 0.05 * math.sin(ang)], dtype=np.float32)
        t = np.linspace(0.0, 1.0, 32)
        eje = bezier_cuadratica(inicio, control, destino, t)
        for phi in (0.0, 2.1, 4.2):
            off = np.array([0.03 * math.cos(phi), 0.0, 0.03 * math.sin(phi)], dtype=np.float32)
            n_s = np.tile(np.array([math.cos(phi), 0.1, math.sin(phi)], dtype=np.float32), (len(t), 1))
            agregar(eje + off, n_s, MAT_STEM, 0.06 + 0.28 * t)

    # 4. Hojas y sépalos
    n_hojas = 16
    for hi in range(n_hojas):
        ang = hi * (2.0 * math.pi / n_hojas) + rng.uniform(-0.10, 0.10)
        base = np.array([0.22 * math.cos(ang), -0.18 + rng.uniform(-0.08, 0.08), 0.22 * math.sin(ang)], dtype=np.float32)
        largo = rng.uniform(1.06, 1.38)
        elev = rng.uniform(0.28, 0.72)
        punta = np.array([largo * math.cos(ang), base[1] + elev, largo * math.sin(ang)], dtype=np.float32)
        ctrl = np.array([0.55 * largo * math.cos(ang), base[1] + elev + 0.34, 0.55 * largo * math.sin(ang)], dtype=np.float32)
        lateral = np.array([-math.sin(ang), 0.0, math.cos(ang)], dtype=np.float32)
        u_vals = np.linspace(0.06, 1.0, 14)
        pts_h, nors_h, revs_h = [], [], []
        for u in u_vals:
            c = bezier_cuadratica(base, ctrl, punta, [u])[0]
            ancho = 0.15 * math.sin(math.pi * (u ** 0.76))
            for v in np.linspace(-1.0, 1.0, 5):
                p = c + lateral * (v * ancho)
                p[1] -= 0.03 * (v * v)
                pts_h.append(p)
                nors_h.append(
                    np.array([0.4 * math.cos(ang), 0.85, 0.4 * math.sin(ang)], dtype=np.float32)
                    + lateral * (v * 0.25)
                )
                revs_h.append(0.34 + 0.20 * u + (hi / n_hojas) * 0.025)
        agregar(pts_h, nors_h, MAT_LEAF, revs_h)

    # 5. Los 12 lirios 3D
    flores_meta = []
    for fi, (centro, direccion, radio, fase_rot) in enumerate(lirios_spec):
        u_ax, v_ax, n_ax = crear_base_ortonormal(direccion)
        rev_inicio = 0.55 + (fi / len(lirios_spec)) * 0.34
        flores_meta.append((centro, rev_inicio))

        gt = rng.normal(0.0, 0.055, size=(28, 3)).astype(np.float32)
        g_pts = centro + gt[:, 0:1] * u_ax + gt[:, 1:2] * v_ax + abs(gt[:, 2:3]) * n_ax
        g_nors = np.tile(n_ax, (len(g_pts), 1))
        agregar(g_pts, g_nors, MAT_GOLD, rev_inicio + 0.06)

        for verticilo in (0, 1):
            for k in range(3):
                ang = fase_rot + k * (2.0 * math.pi / 3.0) + (math.pi / 3.0 if verticilo == 1 else 0.0)
                dir_rad = math.cos(ang) * u_ax + math.sin(ang) * v_ax
                dir_lat = -math.sin(ang) * u_ax + math.cos(ang) * v_ax
                plen = radio * (1.06 if verticilo == 0 else 0.94)
                pwid = radio * (0.31 if verticilo == 0 else 0.35)

                us = np.linspace(0.06, 1.0, 12)
                pts_in, nors_in, rev_in = [], [], []
                pts_ed, nors_ed, rev_ed = [], [], []

                for u in us:
                    avance = plen * (0.14 * u + 0.86 * (u ** 1.08))
                    elev = plen * (0.48 * math.sin(u * 2.15) - 0.14 * (u ** 3))
                    if verticilo == 1:
                        elev += 0.03 * u

                    d_av = plen * (0.14 + 0.86 * 1.08 * (max(u, 1e-3) ** 0.08))
                    d_el = plen * (0.48 * 2.15 * math.cos(u * 2.15) - 0.42 * (u ** 2))
                    tang_u = dir_rad * d_av + n_ax * d_el

                    ancho = pwid * math.sin(math.pi * (u ** 0.72)) * (1.0 - 0.10 * (u ** 3))
                    n_lat = 7 if ancho > 0.08 else 5
                    for v in np.linspace(-1.0, 1.0, n_lat):
                        pos = (
                            centro
                            + dir_rad * avance
                            + dir_lat * (v * ancho)
                            + n_ax * (elev + 0.045 * (1.0 - v * v) * math.sin(math.pi * u))
                        )
                        tang_v = dir_lat * ancho - n_ax * (0.09 * v * math.sin(math.pi * u))
                        nor = np.cross(tang_u, tang_v)
                        if float(np.dot(nor, n_ax)) < 0.0:
                            nor = -nor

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

        for s_idx in range(6):
            ang = fase_rot + 0.25 + s_idx * (2.0 * math.pi / 6.0)
            dir_rad = math.cos(ang) * u_ax + math.sin(ang) * v_ax
            p0 = centro + n_ax * 0.02
            p1 = centro + dir_rad * (radio * 0.18) + n_ax * (radio * 0.34)
            p2 = centro + dir_rad * (radio * 0.36) + n_ax * (radio * 0.45)

            t_st = np.linspace(0.16, 0.95, 6)
            pts_st = bezier_cuadratica(p0, p1, p2, t_st)
            nors_st = np.tile(n_ax, (len(pts_st), 1))
            agregar(pts_st, nors_st, MAT_GOLD, rev_inicio + 0.08 + 0.02 * t_st)

            dir_an = -math.sin(ang) * u_ax + math.cos(ang) * v_ax
            pts_an = np.stack([p2 - dir_an * 0.028, p2, p2 + dir_an * 0.028], axis=0)
            nors_an = np.tile(n_ax + dir_rad * 0.3, (3, 1))
            agregar(pts_an, nors_an, MAT_GOLD, rev_inicio + 0.10)

    # 3 capullos cerrados
    capullos = [
        (np.array([-0.42, 1.18, -0.34], dtype=np.float32), [-0.36, 0.90, -0.26], 0.38),
        (np.array([0.44,  1.15,  0.34], dtype=np.float32), [0.38,  0.88,  0.28], 0.36),
        (np.array([0.08,  1.16, -0.58], dtype=np.float32), [0.06,  0.88, -0.46], 0.34),
    ]
    for ci, (centro, direccion, largo) in enumerate(capullos):
        u_ax, v_ax, n_ax = crear_base_ortonormal(direccion)
        us = np.linspace(0.0, 1.0, 10)
        pts_b, nors_b = [], []
        for u in us:
            r = largo * 0.28 * math.sin(math.pi * (u ** 0.72))
            n_th = 8 if r > 0.04 else 3
            for th in np.linspace(0.0, 2.0 * math.pi, n_th, endpoint=False) + u * 0.7:
                rad = math.cos(th) * u_ax + math.sin(th) * v_ax
                pts_b.append(centro + n_ax * (u * largo) + rad * r)
                nors_b.append(rad + n_ax * 0.35)
        agregar(pts_b, nors_b, MAT_PETAL_EDGE, 0.70 + 0.06 * ci)

    return {
        "pos": np.concatenate(pos_list, axis=0),
        "nor": np.concatenate(nor_list, axis=0),
        "mat": np.concatenate(mat_list, axis=0),
        "rev": np.clip(np.concatenate(rev_list, axis=0), 0.0, 1.0),
        "jit": np.concatenate(jitter_list, axis=0),
        "flores": flores_meta,
    }


def construir_mariposa_3d():
    """Geometría local de la mariposa luminosa 3D (alas superior/inferior y cuerpo)."""
    ala_der, es_borde = [], []

    for r in np.linspace(0.18, 1.0, 9):
        for ang in np.linspace(-0.22, 1.38, 13):
            forma = 0.28 * (0.65 + 0.35 * math.sin(ang * 1.4))
            x = r * forma * math.cos(ang * 0.65)
            z = r * forma * 0.88 * math.sin(ang) + 0.04 * r
            y = 0.014 * math.sin(r * math.pi)
            ala_der.append((x, y, z))
            es_borde.append(r > 0.86 or ang > 1.24 or ang < -0.14)

    for r in np.linspace(0.16, 1.0, 6):
        for ang in np.linspace(-1.25, -0.16, 9):
            forma = 0.20 * (0.75 + 0.25 * math.cos(ang * 1.5))
            x = r * forma * math.cos(ang * 0.60)
            z = r * forma * math.sin(ang)
            y = -0.008 * r
            ala_der.append((x, y, z))
            es_borde.append(r > 0.85 or ang < -1.12)

    ala_der = np.asarray(ala_der, dtype=np.float32)
    es_borde = np.asarray(es_borde, dtype=bool)
    ala_izq = ala_der.copy()
    ala_izq[:, 0] *= -1.0

    wing_pts = np.concatenate([ala_der, ala_izq], axis=0)
    wing_sides = np.concatenate([
        np.ones(len(ala_der), dtype=np.float32),
        -np.ones(len(ala_izq), dtype=np.float32),
    ])
    wing_edge = np.concatenate([es_borde, es_borde], axis=0)

    body_z = np.linspace(-0.15, 0.17, 12)
    cuerpo = np.stack([np.zeros_like(body_z), np.zeros_like(body_z), body_z], axis=1)
    ant_t = np.linspace(0.1, 1.0, 4)
    ant_r = np.stack([0.06 * ant_t, 0.05 * ant_t, 0.17 + 0.09 * ant_t], axis=1)
    ant_l = ant_r.copy()
    ant_l[:, 0] *= -1.0
    body_pts = np.concatenate([cuerpo, ant_r, ant_l], axis=0).astype(np.float32)

    return wing_pts, wing_sides, wing_edge, body_pts


def orbita_mariposa(t_norm, t_seg):
    """Devuelve posición 3D y dirección tangente de la mariposa en órbita."""
    def pos(tn, ts):
        ang = ts * 1.95
        if tn <= 1.0:
            y = -1.32 + tn * 2.75 + 0.12 * math.sin(ts * 3.0)
            r = 1.48 - 0.18 * math.sin(tn * math.pi)
        else:
            extra = tn - 1.0
            y = 1.43 + extra * 3.2
            r = 1.48 + extra * 2.6
        return np.array([r * math.cos(ang), y, r * math.sin(ang)], dtype=np.float32)

    p0 = pos(t_norm, t_seg)
    p1 = pos(t_norm + 0.004, t_seg + 0.03)
    d = p1 - p0
    n = float(np.linalg.norm(d))
    return p0, (d / n if n > 1e-6 else np.array([0.0, 0.0, 1.0], dtype=np.float32))


def crear_estrellas(semilla=123):
    """Genera estrellas sutiles y destellos en cruz sobre la grilla ASCII."""
    rng = np.random.default_rng(semilla)
    estrellas = []

    for _ in range(145):
        col = int(rng.integers(1, GRID_COLS - 1))
        row = int(rng.integers(1, GRID_ROWS - 4))
        estrellas.append({
            "col": col,
            "row": row,
            "fase": float(rng.uniform(0.0, math.tau)),
            "vel": float(rng.uniform(0.8, 2.2)),
            "tipo": "estrella",
            "char": str(rng.choice([".", ".", "+", "*"])),
        })

    for _ in range(14):
        col = int(rng.integers(6, GRID_COLS - 6))
        row = int(rng.integers(4, GRID_ROWS - 8))
        if 34 < col < GRID_COLS - 34 and 16 < row < GRID_ROWS - 18:
            continue
        estrellas.append({
            "col": col,
            "row": row,
            "fase": float(rng.uniform(0.0, math.tau)),
            "vel": float(rng.uniform(0.9, 1.6)),
            "tipo": "cruz",
            "largo": int(rng.integers(2, 4)),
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


def construir_matriz_rotacion(rot_x, rot_y):
    """Construye la matriz de rotación 3x3 (primero eje Y, luego eje X)."""
    cy, sy = math.cos(rot_y), math.sin(rot_y)
    cx, sx = math.cos(rot_x), math.sin(rot_x)
    ry = np.array([
        [cy,  0.0, sy],
        [0.0, 1.0, 0.0],
        [-sy, 0.0, cy],
    ], dtype=np.float32)
    rx = np.array([
        [1.0, 0.0, 0.0],
        [0.0, cx,  -sx],
        [0.0, sx,  cx],
    ], dtype=np.float32)
    return (rx @ ry).astype(np.float32)


class CacheGlifos:
    """Caché perezoso de glifos ASCII pre-renderizados por (carácter, material, nivel_lum)."""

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


def main():
    pygame.init()
    pantalla = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Ramo de Lirios 3D - Arte Generativo ASCII")
    reloj = pygame.time.Clock()

    try:
        fuente_hud = pygame.font.SysFont(["Consolas", "DejaVu Sans Mono", "Courier New"], 13)
    except Exception:
        fuente_hud = pygame.font.Font(None, 15)

    rng_runtime = np.random.default_rng(20261218)

    ramo = generar_ramo_3d()
    pos_base = ramo["pos"]
    nor_base = ramo["nor"]
    mat_base = ramo["mat"]
    rev_base = ramo["rev"]
    jit_base = ramo["jit"]
    flores_meta = ramo["flores"]
    total_flores = len(flores_meta)

    wing_pts, wing_sides, wing_edge, body_pts = construir_mariposa_3d()
    halo_bf = crear_halo_mariposa(radio=42)
    estrellas = crear_estrellas()
    cache = CacheGlifos()

    # Estado interactivo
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

    total_celdas = GRID_ROWS * GRID_COLS
    z_buf = np.empty(total_celdas, dtype=np.float32)
    ch_buf = np.empty(total_celdas, dtype=np.int32)
    mat_buf = np.empty(total_celdas, dtype=np.int32)
    lum_buf = np.empty(total_celdas, dtype=np.int32)

    centro_col = GRID_COLS * 0.5
    centro_row = GRID_ROWS * 0.49
    aspecto_celda = CELL_W / CELL_H

    ejecutando = True
    while ejecutando:
        dt = min(reloj.tick(FPS) / 1000.0, 0.06)
        tiempo_global += dt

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
                    rng_runtime = np.random.default_rng(20261218)
            elif evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
                arrastrando = True
                ultimo_mouse = evento.pos
            elif evento.type == pygame.MOUSEBUTTONUP and evento.button == 1:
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

        # Actualizar mariposa y estela
        pos_bf, dir_bf = orbita_mariposa(t_norm, tiempo_revelado)
        if alpha_bf > 0.02:
            acum_estela += dt
            while acum_estela >= 0.028:
                acum_estela -= 0.028
                estela_bf.append({
                    "pos": pos_bf + rng_runtime.uniform(-0.08, 0.08, size=3).astype(np.float32),
                    "vida": 1.0,
                    "brillo": alpha_bf,
                })

        if estela_bf:
            estela_bf = [
                {
                    "pos": p["pos"] + np.array([0.0, dt * 0.06, 0.0], dtype=np.float32),
                    "vida": p["vida"] - dt * 1.1,
                    "brillo": p["brillo"],
                }
                for p in estela_bf
                if p["vida"] - dt * 1.1 > 0.0
            ]

        # Actualizar pétalos cayendo
        flores_abiertas = sum(1 for _, rev_f in flores_meta if t_norm >= rev_f)
        if flores_abiertas >= 3:
            acum_petalo += dt
            if acum_petalo >= 0.65 and len(petalos_cayendo) < 14:
                acum_petalo = 0.0
                idx_f = int(rng_runtime.integers(0, flores_abiertas))
                cf = flores_meta[idx_f][0]
                petalos_cayendo.append({
                    "pos": cf + rng_runtime.uniform(-0.28, 0.28, size=3).astype(np.float32),
                    "vel_y": -float(rng_runtime.uniform(0.28, 0.48)),
                    "fase": float(rng_runtime.uniform(0.0, math.tau)),
                    "vida": 1.0,
                })

        if petalos_cayendo:
            nuevos = []
            for p in petalos_cayendo:
                p["pos"][1] += p["vel_y"] * dt
                p["pos"][0] += math.sin(tiempo_global * 2.2 + p["fase"]) * 0.16 * dt
                p["pos"][2] += math.cos(tiempo_global * 1.7 + p["fase"]) * 0.10 * dt
                p["vida"] -= dt * 0.19
                if p["vida"] > 0.0 and p["pos"][1] > -1.85:
                    nuevos.append(p)
            petalos_cayendo = nuevos

        # Fondo y campo de estrellas ASCII
        pantalla.fill(COLOR_FONDO)

        for est in estrellas:
            parpadeo = 0.5 + 0.5 * math.sin(tiempo_global * est["vel"] + est["fase"])
            if est["tipo"] == "estrella":
                nivel = int(parpadeo * 5.5)
                if nivel > 0:
                    pantalla.blit(
                        cache.obtener_estrella(est["char"], nivel),
                        (est["col"] * CELL_W, est["row"] * CELL_H),
                    )
            else:
                nivel = int(parpadeo * 7.0)
                if nivel > 1:
                    c, r, l = est["col"], est["row"], est["largo"]
                    surf_c = cache.obtener_estrella("+", nivel)
                    pantalla.blit(surf_c, (c * CELL_W, r * CELL_H))
                    surf_h = cache.obtener_estrella("-", max(1, nivel - 1))
                    surf_v = cache.obtener_estrella("|", max(1, nivel - 1))
                    for d in range(1, l + 1):
                        if c - d >= 0:
                            pantalla.blit(surf_h, ((c - d) * CELL_W, r * CELL_H))
                        if c + d < GRID_COLS:
                            pantalla.blit(surf_h, ((c + d) * CELL_W, r * CELL_H))
                        if r - d >= 0:
                            pantalla.blit(surf_v, (c * CELL_W, (r - d) * CELL_H))
                        if r + d < GRID_ROWS:
                            pantalla.blit(surf_v, (c * CELL_W, (r + d) * CELL_H))

        # Z-buffer vectorizado del ramo
        z_buf.fill(1e9)
        ch_buf.fill(-1)

        rot_mat = construir_matriz_rotacion(rot_x, rot_y)
        vis_mask = t_norm >= rev_base
        if np.any(vis_mask):
            pos_v = pos_base[vis_mask] @ rot_mat.T
            nor_v = nor_base[vis_mask] @ rot_mat.T
            mat_v = mat_base[vis_mask]
            jit_v = jit_base[vis_mask]

            z_cam = cam_dist - pos_v[:, 2]
            valid = z_cam > 0.35
            if np.any(valid):
                pos_v = pos_v[valid]
                nor_v = nor_v[valid]
                mat_v = mat_v[valid]
                jit_v = jit_v[valid]
                z_cam = z_cam[valid]

                inv_z = FOV / z_cam
                cols = np.floor(centro_col + (pos_v[:, 0] * inv_z) * (GRID_ROWS * 0.5) * aspecto_celda).astype(np.int32)
                rows = np.floor(centro_row - (pos_v[:, 1] * inv_z) * (GRID_ROWS * 0.5)).astype(np.int32)

                in_bounds = (cols >= 0) & (cols < GRID_COLS) & (rows >= 0) & (rows < GRID_ROWS)
                if np.any(in_bounds):
                    cols = cols[in_bounds]
                    rows = rows[in_bounds]
                    nor_v = nor_v[in_bounds]
                    mat_v = mat_v[in_bounds]
                    jit_v = jit_v[in_bounds]
                    z_cam = z_cam[in_bounds]

                    ndotl = np.clip(np.sum(nor_v * LUZ_PRINCIPAL, axis=1), 0.0, 1.0)
                    rim = np.clip(np.sum(nor_v * LUZ_BORDE, axis=1), 0.0, 1.0)
                    refl = 2.0 * ndotl[:, None] * nor_v - LUZ_PRINCIPAL
                    spec = np.clip(np.sum(refl * VISTA_DIR, axis=1), 0.0, 1.0) ** 14.0

                    ilum = np.clip(0.22 + 0.72 * ndotl + 0.28 * rim + 0.42 * spec, 0.0, 1.0)
                    ch_idx = np.clip((ilum * (N_ASCII - 1) + jit_v).astype(np.int32), 0, N_ASCII - 1)
                    lum_idx = np.clip((ilum * (NIVELES_LUM - 1)).astype(np.int32), 0, NIVELES_LUM - 1)

                    idx_flat = rows * GRID_COLS + cols
                    orden = np.argsort(-z_cam)
                    idx_s = idx_flat[orden]
                    z_s = z_cam[orden]
                    ch_s = ch_idx[orden]
                    mat_s = mat_v[orden]
                    lum_s = lum_idx[orden]

                    z_buf[idx_s] = z_s
                    ch_buf[idx_s] = ch_s
                    mat_buf[idx_s] = mat_s
                    lum_buf[idx_s] = lum_s

        # Pétalos cayendo en el Z-buffer
        if petalos_cayendo:
            p_coords = np.stack([p["pos"] for p in petalos_cayendo], axis=0) @ rot_mat.T
            pz_cam = cam_dist - p_coords[:, 2]
            for i, p in enumerate(petalos_cayendo):
                if pz_cam[i] <= 0.35:
                    continue
                inv_z = FOV / pz_cam[i]
                c = int(math.floor(centro_col + (p_coords[i, 0] * inv_z) * (GRID_ROWS * 0.5) * aspecto_celda))
                r = int(math.floor(centro_row - (p_coords[i, 1] * inv_z) * (GRID_ROWS * 0.5)))
                if 0 <= c < GRID_COLS and 0 <= r < GRID_ROWS:
                    flat = r * GRID_COLS + c
                    if pz_cam[i] < z_buf[flat]:
                        z_buf[flat] = pz_cam[i]
                        ch_buf[flat] = IDX_ESTELA_VIVA
                        mat_buf[flat] = MAT_PETAL_EDGE
                        lum_buf[flat] = min(NIVELES_LUM - 1, max(3, int(p["vida"] * (NIVELES_LUM - 1))))

        # Estela de la mariposa
        if estela_bf:
            e_coords = np.stack([p["pos"] for p in estela_bf], axis=0) @ rot_mat.T
            ez_cam = cam_dist - e_coords[:, 2]
            for i, p in enumerate(estela_bf):
                if ez_cam[i] <= 0.35:
                    continue
                inv_z = FOV / ez_cam[i]
                c = int(math.floor(centro_col + (e_coords[i, 0] * inv_z) * (GRID_ROWS * 0.5) * aspecto_celda))
                r = int(math.floor(centro_row - (e_coords[i, 1] * inv_z) * (GRID_ROWS * 0.5)))
                if 0 <= c < GRID_COLS and 0 <= r < GRID_ROWS:
                    flat = r * GRID_COLS + c
                    if ez_cam[i] < z_buf[flat]:
                        z_buf[flat] = ez_cam[i]
                        f = p["vida"] * p["brillo"]
                        ch_buf[flat] = IDX_ESTELA_VIVA if f > 0.45 else IDX_ESTELA_FINA
                        mat_buf[flat] = MAT_BF
                        lum_buf[flat] = min(NIVELES_LUM - 1, max(1, int(f * (NIVELES_LUM - 1))))

        # Mariposa 3D con aleteo
        if alpha_bf > 0.02:
            aleteo = 0.62 * math.sin(tiempo_global * 18.5)
            frente = dir_bf
            arriba = np.array([0.0, 1.0, 0.0], dtype=np.float32)
            lado = np.cross(arriba, frente)
            lado /= (np.linalg.norm(lado) + 1e-8)
            arriba = np.cross(frente, lado)
            base_bf = np.stack([lado, arriba, frente], axis=1)

            ca, sa = math.cos(aleteo), math.sin(aleteo)
            rot_ala_r = np.array([[ca, sa, 0.0], [-sa, ca, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
            rot_ala_l = np.array([[ca, -sa, 0.0], [sa, ca, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)

            alas_rot = np.empty_like(wing_pts)
            mask_r = wing_sides > 0
            alas_rot[mask_r] = wing_pts[mask_r] @ rot_ala_r.T
            alas_rot[~mask_r] = wing_pts[~mask_r] @ rot_ala_l.T

            bf_mundo = np.concatenate([alas_rot, body_pts], axis=0) @ base_bf.T + pos_bf
            bf_cam = bf_mundo @ rot_mat.T
            bz_cam = cam_dist - bf_cam[:, 2]

            n_alas = len(wing_pts)
            for i in range(len(bf_cam)):
                if bz_cam[i] <= 0.35:
                    continue
                inv_z = FOV / bz_cam[i]
                c = int(math.floor(centro_col + (bf_cam[i, 0] * inv_z) * (GRID_ROWS * 0.5) * aspecto_celda))
                r = int(math.floor(centro_row - (bf_cam[i, 1] * inv_z) * (GRID_ROWS * 0.5)))
                if 0 <= c < GRID_COLS and 0 <= r < GRID_ROWS:
                    flat = r * GRID_COLS + c
                    z_buf[flat] = bz_cam[i]
                    if i < n_alas:
                        ch_buf[flat] = IDX_BF_BORDE if wing_edge[i] else IDX_BF_ALA
                    else:
                        ch_buf[flat] = IDX_BF_CUERPO
                    mat_buf[flat] = MAT_BF
                    lum_buf[flat] = min(NIVELES_LUM - 1, max(3, int(alpha_bf * (NIVELES_LUM - 1))))

            # Halo celeste aditivo sobre la mariposa
            bf_centro_cam = (pos_bf @ rot_mat.T)
            bz_c = cam_dist - bf_centro_cam[2]
            if bz_c > 0.35:
                inv_z = FOV / bz_c
                sx_bf = int(centro_col * CELL_W + (bf_centro_cam[0] * inv_z) * (GRID_ROWS * 0.5) * WIDTH * 0.5)
                sy_bf = int(centro_row * CELL_H - (bf_centro_cam[1] * inv_z) * (GRID_ROWS * 0.5) * HEIGHT * 0.5)
                hr = halo_bf.get_width() // 2
                pantalla.blit(halo_bf, (sx_bf - hr, sy_bf - hr), special_flags=pygame.BLEND_RGB_ADD)

        # Renderizado final de la grilla (ASCII o bloques pixel art)
        ocupadas = np.flatnonzero(ch_buf >= 0)
        total_letras = int(len(ocupadas))
        for flat in ocupadas:
            r = int(flat // GRID_COLS)
            c = int(flat % GRID_COLS)
            x = c * CELL_W
            y = r * CELL_H
            mat_i = int(mat_buf[flat])
            lum_i = int(lum_buf[flat])
            if modo_pixel:
                pygame.draw.rect(pantalla, cache.color(mat_i, lum_i), (x, y, CELL_W, CELL_H))
            else:
                pantalla.blit(cache.obtener(int(ch_buf[flat]), mat_i, lum_i), (x, y))

        # HUD minimalista inferior
        estado_rot = "ON" if auto_rotacion else "OFF"
        modo_txt = "Pixel" if modo_pixel else "ASCII"
        linea1 = (
            f"lilies open {flores_abiertas}/{total_flores}  •  "
            f"petals falling {len(petalos_cayendo)}  •  "
            f"letters {total_letras:,}"
        )
        linea2 = f"Arrastra: girar 3D  |  Rueda: zoom  |  Espacio: auto-rotar ({estado_rot})  |  M: {modo_txt}  |  R: reiniciar"
        pantalla.blit(fuente_hud.render(linea1, True, COLOR_HUD_DIM), (14, HEIGHT - 34))
        pantalla.blit(fuente_hud.render(linea2, True, COLOR_HUD), (14, HEIGHT - 18))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()