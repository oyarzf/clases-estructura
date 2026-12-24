# -*- coding: utf-8 -*-
"""Empleo indirecto por puesto directo.
1997: matriz insumo-producto de INDEC (cuadros 12, 15 y 16), resultado exacto por rama y agregado por letra.
2023: estimacion con los cuadros de oferta y utilizacion de INDEC (107 actividades) y los puestos de la CGI.
Salida: web/empleo/datos/indirecto.json."""
import io
from datetime import date
import numpy as np
import pandas as pd
import requests
from calcular import guardar, r

W = "https://www.indec.gob.ar/ftp/"
LETRAS = {"A": "Agro y pesca", "C": "Minería", "D": "Industria", "E": "Electricidad, gas y agua", "F": "Construcción", "G": "Comercio", "H": "Hoteles y restaurantes",
          "I": "Transporte y comunicaciones", "J": "Finanzas", "K": "Serv. inmobiliarios y empresariales", "L": "Administración pública", "M": "Enseñanza",
          "N": "Salud y serv. sociales", "O": "Otros servicios", "P": "Servicio doméstico"}


def xls(ruta, hoja=0):
    c = requests.get(W + ruta, timeout=90, headers={"User-Agent": "Mozilla/5.0 (material docente)"}).content
    if c[:4] != b"\xd0\xcf\x11\xe0":
        return None
    return pd.read_excel(io.BytesIO(c), sheet_name=hoja, header=None)


def numeros(d, filas, cols):
    return d.iloc[filas, cols].apply(pd.to_numeric, errors="coerce").fillna(0).to_numpy(float)


def coef(Z, x, L):
    """Puestos indirectos (en toda la economia) por cada puesto directo, ante un aumento de la demanda final del sector."""
    l = L / x
    return l @ np.linalg.inv(np.eye(len(x)) - Z / x) / l - 1


def agrupar(Z, x, letras):
    S = np.array([[k == q for q in letras] for k in LETRAS], float)
    return S @ Z @ S.T, S @ x


# ---------------------------------------------------------------- 1997
m12, m15, m16 = (xls(f"nuevaweb/cuadros/17/mip_matriz{i}.xls") for i in (12, 15, 16))
let = np.array(["A" if str(v)[0] == "B" else str(v)[0] for v in m15.iloc[6].ffill()[2:126]]); nom = [str(v).strip() for v in m15.iloc[7, 2:126]]
req = numeros(m15, slice(8, 132), slice(2, 126)); dire = numeros(m15, slice(135, 136), slice(2, 126))[0]; mult = numeros(m15, slice(137, 138), slice(2, 126))[0]
Z97, x97, L97 = numeros(m12, slice(8, 132), slice(2, 126)), numeros(m12, slice(156, 157), slice(2, 126))[0], numeros(m16, slice(19, 20), slice(1, 125))[0]
assert len(nom) == 124 and abs(L97 / x97 - dire).max() < .001 and 12e6 < L97.sum() < 14e6
propio = coef(Z97, x97, L97)
print("Leontief propio contra multiplicador oficial, dif. maxima:", abs(propio + 1 - mult)[mult > 0].max())
e97 = {k: ((req.sum(0) * x97)[let == k].sum() / L97[let == k].sum()) - 1 for k in LETRAS}
simple = {k: float(np.mean(mult[let == k]) - 1) for k in LETRAS}
ramas = sorted(({"n": nom[i], "l": let[i], "c": r(mult[i] - 1, 2), "puestos": r(L97[i] / 1e3, 1)} for i in range(124)), key=lambda q: -q["c"])

# ---------------------------------------------------------------- 2023
cou = xls("cuadros/economia/sh_cou_2023_06_26.xls", None); o, u = cou["Mat_Of_pc_2023"], cou["Mat_Ut_pc_2023"]
fil = slice(5, 227); act = [str(v) for v in o.iloc[3, 2:109]]
assert (o.iloc[fil, 1].astype(str).values == u.iloc[fil, 1].astype(str).values).all()
V, U = numeros(o, fil, slice(2, 109)), numeros(u, fil, slice(2, 109)); q, x = V.sum(1), V.sum(0)
imp, der, tax, mar, tot = (numeros(o, fil, [c])[:, 0] for c in (110, 112, 113, 114, 117)); expo = numeros(u, fil, [112])[:, 0]
assert abs(x - numeros(u, slice(229, 230), slice(2, 109))[0]).max() < 1, "el valor de produccion no cierra entre cuadros"
# de precios de comprador a produccion nacional a precios basicos: lo importado se reparte en la absorcion interna;
# impuestos y margenes, en proporcion; los margenes pasan a ser compras de comercio y transporte
sm = np.clip((imp + der) / np.maximum(tot - expo, 1e-9), 0, 1); mp = np.maximum(mar, 0) / np.maximum(tot, 1e-9); tx = tax / np.maximum(tot, 1e-9)
Ud = U * np.clip(1 - sm - mp - tx, 0, None)[:, None]; neg = np.maximum(-mar, 0); Ud += np.outer(neg / neg.sum(), (U * mp[:, None]).sum(0))
Z23 = (V / np.maximum(q, 1e-9)[:, None]).T @ Ud                     # tecnologia de industria
DIV = [(1, 5, "A"), (10, 14, "C"), (15, 37, "D"), (40, 41, "E"), (45, 45, "F"), (50, 52, "G"), (55, 55, "H"), (60, 64, "I"), (65, 67, "J"), (70, 74, "K"), (75, 75, "L"), (80, 80, "M"), (85, 85, "N"), (90, 93, "O"), (95, 95, "P")]
l23 = ["K" if a.startswith("Servicios de Inv") else "M" if a.startswith("Ense") else next(k for i, j, k in DIV if i <= int(a[:2]) <= j) for a in act]
h = date.today().year * 12 + date.today().month; cgi = None
for k in range(h, h - 18, -1):
    cgi = xls(f"cuadros/economia/serie_cgi_{(k - 1) % 12 + 1:02d}_{(k - 1) // 12 % 100:02d}.xls", "Puestos")
    if cgi is not None:
        break
col = next(j for j in range(cgi.shape[1]) if str(cgi.iat[2, j]).startswith("2023")) + 4; assert str(cgi.iat[3, col]).strip() == "Total"
P = {str(cgi.iat[i, 0]).strip(): float(cgi.iat[i, col]) for i in range(10, 30) if isinstance(cgi.iat[i, 0], str)}; P["A"] += P.pop("B"); L23 = np.array([P[k] for k in LETRAS])
assert abs(L23.sum() - float(cgi.iat[6, col])) < 1
e23 = dict(zip(LETRAS, coef(*agrupar(Z23, x, l23), L23)))
# control: el mismo agrupamiento por letra aplicado a 1997, contra el resultado oficial con 124 ramas
c97 = dict(zip(LETRAS, coef(*agrupar(Z97, x97, let), np.array([L97[let == k].sum() for k in LETRAS]))))
print(pd.DataFrame({"1997": e97, "1997 por letra": c97, "1997 promedio simple": simple, "2023": e23, "puestos23": P}).round(2).to_string())
dif = max(abs(c97[k] - e97[k]) for k in LETRAS); print("error maximo por agrupar: %.2f" % dif); assert dif < .3
assert 1.4 < e97["D"] < 1.7 and all(-.01 < v < 5 for v in e23.values())
guardar("indirecto.json", {"sectores": [{"l": k, "n": LETRAS[k], "c97": r(e97[k], 2), "c23": r(e23[k], 2), "simple97": r(simple[k], 2), "puestos23": r(P[k], 0)} for k in LETRAS],
                           "ramas97": ramas, "error_agrupar": r(dif, 2)})
