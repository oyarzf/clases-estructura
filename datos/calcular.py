# -*- coding: utf-8 -*-
"""Tablas de la clase de empleo a partir de _cache/eph (ver preparar.py).
Salida: web/empleo/datos/*.json (solo agregados)."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import requests

ENT, SAL = Path("_cache/eph"), Path("web/empleo/datos")
SAL.mkdir(parents=True, exist_ok=True)
CAT = ["Inactivo", "Desocupado", "Asal. privado formal", "Asal. privado informal", "Asal. público", "Independiente", "Familiar sin remuneración"]
REG = {1: "Gran Buenos Aires", 40: "Noroeste", 41: "Noreste", 42: "Cuyo", 43: "Pampeana", 44: "Patagonia"}
CLAVE = ["CODUSU", "NRO_HOGAR", "COMPONENTE", "AGLOMERADO"]


def guardar(nombre, obj):
    (SAL / nombre).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")


def r(x, n=1):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def leer(a, t):
    f = ENT / f"{a}T{t}.parquet"
    if not f.exists():
        return None
    d = pd.read_parquet(f)
    for c in ["PP04B_COD", "PP04B_CAES", "EMPLEO", "SECTOR", "PONDIIO", "PP04C99", "CAT_INAC", "PP03G", "PP07E", "PP02H"]:
        if c not in d:
            d[c] = np.nan
    oc, asal = d.ESTADO.eq(1), d.ESTADO.eq(1) & d.CAT_OCUP.eq(3)
    # Di Capua: 7 categorias
    d["C7"] = np.select([d.ESTADO.eq(3), d.ESTADO.eq(2), asal & d.PP04A.eq(1), asal & d.PP07H.eq(1), asal & d.PP07H.eq(2),
                         oc & d.CAT_OCUP.isin([1, 2]), oc & d.CAT_OCUP.eq(4)],
                        [0, 1, 4, 2, 3, 5, 6], -1)   # indices de CAT; publico se evalua primero
    # Bertranou: calificacion = 5.o digito del CNO-2001 (1 profesional ... 4 no calificada)
    cno = d.PP04D_COD.where(d.PP04D_COD.str.fullmatch(r"\d{3,5}")).str.zfill(5)
    d["CALIF"] = pd.to_numeric(cno.str[4], errors="coerce")
    d.loc[~d.CALIF.isin([1, 2, 3, 4]), "CALIF"] = np.nan
    f1, inf = asal & d.PP07H.eq(1), asal & d.PP07H.eq(2)
    # atipico: contrato con plazo, o tiempo parcial (hasta 32 hs, umbral del texto) queriendo trabajar mas horas
    atip = d.PP07C.eq(1) | d.PP3E_TOT.between(1, 32) & d.PP03G.eq(1)
    cp = oc & d.CAT_OCUP.eq(2)
    d["B"] = np.select([d.ESTADO.eq(3), d.ESTADO.eq(2), oc & d.CAT_OCUP.eq(1) | cp & d.CALIF.eq(1), cp & d.CALIF.isin([2, 3]), cp & d.CALIF.eq(4),
                        inf & d.CALIF.isin([1, 2, 3]), inf & d.CALIF.eq(4), f1 & ~atip, f1 & atip],
                       ["INA", "DES", "CPPyP", "CPO", "CPS", "AIC", "AINC", "AFMCT", "AFMCA"], "")
    d["EDUC"] = np.select([d.NIVEL_ED.isin([1, 2, 3, 7]), d.NIVEL_ED.eq(4), d.NIVEL_ED.isin([5, 6])], [0, 1, 2], -1)
    d["ORD"] = a * 4 + t - 1
    return d


# ---------------------------------------------------------------- panel anual
def par(d0, d1):
    x = d0[d0.CH06 >= 10]   # universo de Bertranou; Di Capua y brechas filtran 15-64 despues
    y = d1[CLAVE + ["CH04", "CH06", "C7", "B", "CALIF", "P21", "PP3E_TOT", "PP04A", "PP04C", "PP07A", "PONDIIO", "ORD"]]
    m = x.merge(y, on=CLAVE, suffixes=("", "_1"))
    ok = m.CH04.eq(m.CH04_1) & (m.CH06_1 - m.CH06).between(-1, 2)
    q = x.CH06.between(15, 64); z = m.CH06.between(15, 64)
    return m[ok].copy(), int(q.sum()), int(z.sum()), int((ok & z).sum())


def matriz(m, col="C7", k=7, peso="PONDERA"):
    """Matriz fila->columna en %, error estandar por vivienda y n por fila."""
    m = m[(m[col] >= 0) & (m[col + "_1"] >= 0)]
    P, SE, N = [], [], []
    for i in range(k):
        s = m[m[col] == i]
        w = s[peso].to_numpy(float)
        N.append(int(len(s)))
        if len(s) < 50:
            P.append([None] * k); SE.append([None] * k); continue
        Y = (s[col + "_1"].to_numpy()[:, None] == np.arange(k)).astype(float)
        p = (w[:, None] * Y).sum(0) / w.sum()
        g = pd.DataFrame(w[:, None] * (Y - p)).groupby((s.CODUSU + "_" + s.AGLOMERADO.astype(str)).to_numpy()).sum().to_numpy()
        se = np.sqrt((g ** 2).sum(0)) / w.sum()
        P.append([r(100 * v, 2) for v in p]); SE.append([r(100 * v, 2) for v in se])
    return {"p": P, "se": SE, "n": N}


PUB_DC = [[76.4, 6.0, 2.4, 9.2, 1.3, 4.1, .6], [27.2, 24.1, 10.9, 23.3, 3.1, 11.0, .5], [3.0, 2.6, 80.1, 6.5, 4.5, 3.1, .1],
          [14.4, 6.5, 12.8, 51.9, 2.9, 10.9, .4], [4.7, 1.2, 8.2, 4.2, 79.5, 2.3, .1], [10.1, 3.7, 4.4, 12.1, 1.7, 67.3, .8],
          [35.1, 3.2, 4.5, 15.7, 1.3, 25.0, 15.2]]


def ventana(o0):
    q = lambda a, t: a * 4 + t - 1
    o1 = o0 + 4
    if any(q(2020, 2) <= o <= q(2021, 1) for o in (o0, o1)):
        return "Pandemia (con un extremo entre 2T2020 y 1T2021)"
    for ini, fin, nom in [((2003, 3), (2007, 4), "2003-2008"), ((2008, 1), (2011, 4), "2008-2012"), ((2012, 1), (2014, 2), "2012-2015"),
                          ((2016, 2), (2020, 1), "2016-2020"), ((2021, 2), (2023, 4), "2021-2024"), ((2024, 1), (2030, 4), "2024-2026")]:
        if q(*ini) <= o0 <= q(*fin):
            return nom
    return None


# ------------------------------------------------------------- brechas (EF)
def ols_cl(y, X, w, g):
    XtW = X.T * w
    A = np.linalg.pinv(XtW @ X)
    b = A @ (XtW @ y)
    u = pd.DataFrame(X * (w * (y - X @ b))[:, None]).groupby(g).sum().to_numpy()
    G = len(u)
    return b, A @ (u.T @ u) @ A * G / (G - 1)


# Cada modelo agrupa categorias; las brechas del mismo modelo son transitivas, como en el anexo 5 de Bertranou et al.
MOD = [({"AFMCT": ["AFMCT"], "AFMCA": ["AFMCA"], "AI": ["AIC", "AINC"]}, [("AFMCT", "AFMCA"), ("AFMCT", "AI"), ("AFMCA", "AI")], True),
       ({"AF": ["AFMCT", "AFMCA"], "AI": ["AIC", "AINC"]}, [("AF", "AI")], True),
       ({"AIC": ["AIC"], "AINC": ["AINC"]}, [("AIC", "AINC")], False),   # la calificacion define a los grupos: no va como control
       ({"AF": ["AFMCT", "AFMCA"], "CPOyS": ["CPO", "CPS"]}, [("AF", "CPOyS")], True)]
# Anexo 5: brecha sin condicionar y condicionada (no corregidas por seleccion), con error estandar
PUB_B = {"2005-2006": {"AF / AI": [29.1, 3.0, 23.2, 3.1], "AFMCT / AFMCA": [5.0, 2.9, 1.8, 3.0], "AFMCT / AI": [29.5, 3.4, 19.3, 3.1], "AFMCA / AI": [24.6, 4.1, 17.5, 3.9], "AF / CPOyS": [46.6, 7.8, 46.2, 7.6], "AIC / AINC": [22.5, 3.5, 18.1, 3.8]},
         "2010-2011": {"AF / AI": [29.1, 3.6, 23.9, 3.3], "AFMCT / AFMCA": [18.1, 4.4, 7.5, 3.8], "AFMCT / AI": [34.6, 4.6, 25.1, 3.5], "AFMCA / AI": [16.6, 5.9, 17.7, 4.9], "AF / CPOyS": [35.5, 6.7, 38.1, 7.1], "AIC / AINC": [15.6, 5.6, 10.9, 5.4]}}


def brechas(m):
    """Efectos fijos con T=2: equivale a primeras diferencias del log del ingreso.
    Coeficientes x100 (puntos logaritmicos), error estandar por vivienda."""
    # una sola comparacion por persona: como en el texto, se descartan las observaciones repetidas entre trimestres consecutivos
    m = m.sort_values("ORD").drop_duplicates(CLAVE)
    m = m[(m.P21 > 0) & (m.P21_1 > 0)].copy()
    for s in ("", "_1"):   # desde 2016 PONDIIO = 0 marca no respuesta de ingresos
        m = m[~(m["PONDIIO" + s] == 0)]
    m["dy"] = np.log(m.P21_1) - np.log(m.P21)
    h = [m["PP3E_TOT" + s].where(m["PP3E_TOT" + s].between(1, 120)) for s in ("", "_1")]
    m["dh"] = np.log(h[1]) - np.log(h[0])
    for v, vals in (("CALIF", [1, 2, 3]), ("PP04A", [1]), ("PP04C", None), ("PP07A", [1, 2, 3, 4, 5])):
        if v == "PP04C":
            for n, a, b in (("chico", 1, 5), ("medio", 6, 9)):
                m["d_" + n] = m.PP04C_1.between(a, b).astype(float) - m.PP04C.between(a, b)
        else:
            for k in vals:
                m[f"d_{v}{k}"] = m[v + "_1"].eq(k).astype(float) - m[v].eq(k)
    res = {}
    for grupos, contrastes, calif in MOD:
        g = {c: k for k, l in grupos.items() for c in l}; ks = list(grupos)[1:]
        s = m[m.B.isin(g) & m.B_1.isin(g)]; g0, g1 = s.B.map(g), s.B_1.map(g)
        D = np.column_stack([g1.eq(k).astype(float) - g0.eq(k) for k in ks]); T = pd.get_dummies(s.ORD).to_numpy(float)
        C = s[["dh"] + [c for c in s if c.startswith("d_") and (calif or not c.startswith("d_CALIF"))]].to_numpy(float)
        ok = s.dh.notna().to_numpy(); w = s.PONDERA.to_numpy(float); viv = (s.CODUSU + "_" + s.AGLOMERADO.astype(str)).to_numpy(); y = s.dy.to_numpy()
        est = {"sin": ols_cl(y, np.hstack([D, T]), w, viv), "con": ols_cl(y[ok], np.hstack([D, T, C])[ok], w[ok], viv[ok])}
        for a, b in contrastes:
            fila = {"n": int(len(s)), "cambian": int((g0.eq(a) & g1.eq(b) | g0.eq(b) & g1.eq(a)).sum())}
            for k, (coef, V) in est.items():
                e = np.zeros(len(coef))
                for c, sg in ((a, 1), (b, -1)):
                    if c in ks:
                        e[ks.index(c)] += sg
                fila[k] = [r(100 * e @ coef), r(100 * np.sqrt(e @ V @ e))]
            res[f"{a} / {b}"] = fila
    return res


BORD = ["INA", "DES", "CPPyP", "CPO", "CPS", "AIC", "AINC", "AFMCT", "AFMCA"]
PUB_ROT = {"2005-2006": {"ent": [17.3, 69.9, 45.2, 47.0, 72.9, 56.9, 54.4, 28.9, 81.7], "sal": [15.1, 74.6, 46.1, 46.0, 61.9, 56.9, 53.3, 21.3, 82.3]},
           "2010-2011": {"ent": [16.5, 78.3, 42.4, 46.5, 60.7, 63.2, 58.1, 24.6, 81.8], "sal": [13.8, 79.5, 42.8, 47.7, 61.6, 63.3, 57.9, 20.5, 82.8]}}


def rotacion(m):
    m = m[m.B.ne("") & m.B_1.ne("")]
    w = m.PONDERA
    e, s = [], []
    for c in BORD:
        a, b = m.B.eq(c), m.B_1.eq(c)
        e.append(r(100 * w[b & ~a].sum() / w[b].sum())); s.append(r(100 * w[a & ~b].sum() / w[a].sum()))
    af = m.B_1.eq("AFMCT") & m.B.ne("AFMCT")
    ai = m.B.isin(["AIC", "AINC"]) & ~m.B_1.isin(["AIC", "AINC"])
    return {"ent": e, "sal": s, "origen_AFMCT": [r(100 * w[af & m.B.eq(c)].sum() / w[af].sum()) for c in BORD],
            "destino_AI": [r(100 * w[ai & m.B_1.eq(c)].sum() / w[ai].sum()) for c in BORD]}


# ---------------------------------------------------------- foto trimestral
def division(d):
    c = d.PP04B_COD.where(d.PP04B_COD.astype(str).str.fullmatch(r"\d{1,5}"))
    c = c.astype("string")
    return pd.to_numeric(c.where(c.str.len() <= 2, c.str.zfill(4).str[:2]), errors="coerce")


SEC = [(1, 3, "Agro y pesca"), (5, 9, "Minería"), (10, 33, "Industria"), (35, 39, "Electricidad, gas y agua"), (40, 43, "Construcción"),
       (45, 48, "Comercio"), (49, 53, "Transporte y logística"), (55, 56, "Hoteles y restaurantes"), (58, 63, "Información y comunicación"),
       (64, 66, "Finanzas"), (68, 82, "Serv. inmobiliarios y empresariales"), (84, 84, "Administración pública"), (85, 85, "Enseñanza"),
       (86, 88, "Salud y serv. sociales"), (90, 96, "Otros servicios"), (97, 97, "Servicio doméstico")]


def prop(num, den, w):
    t = w[den].sum()
    return r(100 * w[num & den].sum() / t, 2) if t > 0 else None


# ------------------------------------------- masa marginal (Salvia, Vera y Poy, 2015)
PUB_S = {"Gran Buenos Aires": {1992: [3.8, 4.9, .4], 1994: [5.8, 5.1, .2], 1998: [11.2, 8.2, .9], 2001: [12.1, 8.8, .7], 2004: [10.1, 11.7, 4.1], 2007: [5.9, 11.2, 1.6], 2012: [3.8, 8.6, .8]},
         "Total de aglomerados": {2004: [10.0, 14.0, 4.7], 2007: [5.6, 12.9, 2.0], 2012: [3.9, 8.9, 1.0]}}


def canasta():
    """Canasta basica alimentaria por adulto equivalente: oficial hasta 2006 y desde abril de 2016; en el medio se
    actualiza con los precios de alimentos de San Luis (el INDEC estuvo intervenido)."""
    def s(i):
        j = requests.get("https://apis.datos.gob.ar/series/api/series/", params={"ids": i, "limit": 1000, "metadata": "none"}, timeout=60); j.raise_for_status()
        return {int(f[0][:4]) * 12 + int(f[0][5:7]) - 1: f[1] for f in j.json()["data"] if f[1] is not None}
    v, n, al = s("59.4_CSTA_BARIA_0_0_26"), s("150.1_CSTA_BARIA_0_D_26"), s("197.1_ALIMENTOS_DAS_2014_0_17")
    k = np.mean([v[m] / al[m] for m in range(2006 * 12 + 9, 2006 * 12 + 12)])
    c = {m: k * x for m, x in al.items() if m >= 2007 * 12}; c.update(v); emp = n[min(n)] / c[min(n)]; c.update(n)
    return c, emp


def masa(d, a, t, cba):
    # los ingresos son del mes anterior a la entrevista: canasta con un mes de rezago
    q = a * 12 + 3 * (t - 1); u = np.mean([cba[m] for m in range(q - 1, q + 2)]) * 3.09 / 160   # familia tipo / 160 horas
    oc, de, pub = d.ESTADO.eq(1), d.ESTADO.eq(2), d.PP04A.eq(1); plan = oc & d.PP07E.eq(1)
    w = d.PONDERA.astype(float); wi = d.PONDIIO.where(d.PONDIIO.notna(), d.PONDERA).astype(float)
    ind = oc & ~plan & d.CAT_OCUP.ne(4) & d.P21.gt(0) & (d.P21 / (4 * d.PP3E_TOT.where(d.PP3E_TOT.between(1, 140))) < u)
    est = de & (d.PP10A.eq(5) | d.NIVEL_ED.isin([1, 2, 7])) | d.ESTADO.eq(3) & d.PP02H.eq(1)   # + desalentados: no buscan ahora, si en el ultimo año
    pr = ind & ~pub & (d.CALIF.eq(4) | d.NIVEL_ED.isin([1, 2, 3, 7]))
    f = {"t": f"{a}T{t}", "umbral": r(u, 2), "plan": prop(plan, oc | de, w)}
    for n, z in (("Gran Buenos Aires", d.REGION.eq(1)), ("Total de aglomerados", w > 0)):
        pea = w[z & (oc | de)].sum()
        f[n] = [r(100 * x / pea, 2) for x in (w[z & est].sum(), wi[z & pr].sum(), wi[z & ind & pub].sum() + w[z & plan].sum())]
    return f


def foto(d, a, t):
    w = d.PONDERA.astype(float); T = pd.Series(True, index=d.index)
    oc, de = d.ESTADO.eq(1), d.ESTADO.eq(2); pea = oc | de
    asal = oc & d.CAT_OCUP.eq(3); reg = asal & d.PP07H.isin([1, 2]); nr = asal & d.PP07H.eq(2)
    pet = d.CH06.between(15, 64); jov = d.CH06.between(15, 24); v, m = d.CH04.eq(1), d.CH04.eq(2)
    # como la tasa oficial de no registro: excluye a los de 14 o menos solo por construccion de la EPH (10+)
    f = {"t": f"{a}T{t}", "act": prop(pea, T, w), "emp": prop(oc, T, w), "des": prop(de, pea, w), 
         "sub": prop(oc & d.INTENSI.eq(1), pea, w), "act_v": prop(pea, pet & v, w), "act_m": prop(pea, pet & m, w),
         "des_v": prop(de, pea & v, w), "des_m": prop(de, pea & m, w), "des_jov": prop(de, pea & jov, w),
         "nr": prop(nr, reg, w), "nr_v": prop(nr, reg & v, w), "nr_m": prop(nr, reg & m, w), "nr_jov": prop(nr, reg & jov, w),
         "nini": prop(~oc & d.CH10.ne(1), jov, w), "nini_v": prop(~oc & d.CH10.ne(1), jov & v, w), "nini_m": prop(~oc & d.CH10.ne(1), jov & m, w),
         "nini_des": prop(de & d.CH10.ne(1), jov, w), "nini_hog": prop(d.ESTADO.eq(3) & d.CH10.ne(1) & d.CAT_INAC.eq(4), jov, w) if d.CAT_INAC.notna().any() else None,
         "cp": prop(d.CAT_OCUP.eq(2), oc, w), "pub": prop(asal & d.PP04A.eq(1), oc, w),
         "nr_reg": {REG[k]: prop(nr, reg & d.REGION.eq(k), w) for k in REG}}
    if d.EMPLEO.isin([1, 2]).any():
        q = oc & d.EMPLEO.isin([1, 2]); i = d.EMPLEO.eq(2)
        f["inf"] = prop(i, q, w); f["inf_v"] = prop(i, q & v, w); f["inf_m"] = prop(i, q & m, w); f["inf_jov"] = prop(i, q & jov, w)
        f["inf_reg"] = {REG[k]: prop(i, q & d.REGION.eq(k), w) for k in REG}
        f["inf_cat"] = {n: prop(i, q & d.CAT_OCUP.eq(k), w) for k, n in ((1, "Patrones"), (2, "Cuenta propia"), (3, "Asalariados"))}
        f["inf_edu"] = {n: prop(i, q & d.EDUC.eq(k), w) for k, n in enumerate(("Hasta secundario incompleto", "Secundario completo", "Superior (completo o no)"))}
        tam = d.PP04C.where(d.PP04C.between(1, 12)); chico = tam.le(5) | d.PP04C99.eq(1); med = tam.between(6, 8) | d.PP04C99.eq(2); gr = tam.ge(9) | d.PP04C99.eq(3)
        f["inf_tam"] = {n: prop(i, q & x, w) for n, x in (("Hasta 5", chico), ("6 a 40", med), ("Más de 40", gr))}
    return f


def arbol(d, a, t):
    w = d.PONDERA.astype(float); s = lambda x: r(w[x].sum() / 1000, 0)
    oc, de = d.ESTADO.eq(1), d.ESTADO.eq(2); asal = oc & d.CAT_OCUP.eq(3); cp = oc & d.CAT_OCUP.eq(2)
    div = division(d); sec = []
    for x, y, n in SEC:
        q = oc & div.between(x, y); qa = q & asal & d.PP07H.isin([1, 2])
        sec.append({"n": n, "part": prop(q, oc, w), "reg": prop(d.PP07H.eq(1), qa, w), "inf": prop(d.EMPLEO.eq(2), q & d.EMPLEO.isin([1, 2]), w), "casos": int(q.sum())})
    return {"t": f"{a}T{t}", "pob": s(w > 0), "pea": s(oc | de), "ina": s(~(oc | de)), "ocu": s(oc), "des": s(de), "asal": s(asal), "pat": s(oc & d.CAT_OCUP.eq(1)),
            "cp": s(cp), "tfsr": s(oc & d.CAT_OCUP.eq(4)), "reg": s(asal & d.PP07H.eq(1)), "nreg": s(asal & d.PP07H.eq(2)),
            "cp_prof": s(cp & d.CALIF.eq(1)), "cp_noprof": s(cp & ~d.CALIF.eq(1)), "sectores": sec, "sector_cubierto": r(100 * w[oc & div.notna()].sum() / w[oc].sum()),
            "tipos": {c: prop(d.B.eq(c), oc, w) for c in BORD[2:]}}


def main():
    trims = sorted((int(f.stem[:4]), int(f.stem[5])) for f in ENT.glob("*.parquet"))
    print("Trimestres:", len(trims), trims[0], trims[-1])
    datos, fotos, bruta, enl = {}, [], {}, []
    for a, t in trims:
        d = leer(a, t); datos[(a, t)] = d; fotos.append(foto(d, a, t))
        wi = d.PONDIIO.where(d.PONDIIO.notna(), d.PONDERA).astype(float); ok = (d.P21 > 0) & (wi > 0)
        bruta.setdefault(a, []).append({g: (float((d.P21 * wi)[ok & d.B.isin(l)].sum()), float(wi[ok & d.B.isin(l)].sum())) for g, l in
                                        (("AFMCT", ["AFMCT"]), ("AFMCA", ["AFMCA"]), ("AI", ["AIC", "AINC"]), ("AIC", ["AIC"]), ("AINC", ["AINC"]), ("CPOyS", ["CPO", "CPS"]))})
    guardar("tasas.json", {"serie": fotos}); ult = trims[-1]
    cba, emp = canasta(); ms = [masa(datos[k], *k, cba) for k in trims]; print("\nSALVIA; empalme canasta oficial 2016 / estimada: %.3f" % emp)
    for z in PUB_S:
        for a, v in PUB_S[z].items():
            x = next((m[z] for m in ms if m["t"] == f"{a}T2"), None)
            if x: print(f"  {z} {a}: publicado {v} total {sum(v):.1f} | propio {x} total {sum(x):.1f}"); assert abs(sum(x) - sum(v)) < 5
    print(pd.DataFrame([{"t": m["t"], "umbral": m["umbral"], "plan": m["plan"], "gba": m["Gran Buenos Aires"], "total": m["Total de aglomerados"], "suma": round(sum(m["Total de aglomerados"]), 1)} for m in ms]).tail(24).to_string())
    print("PP07E", {k: datos[k].PP07E.value_counts().to_dict() for k in ((2023, 4), (2024, 1), ult) if k in datos})
    guardar("masa.json", {"serie": ms, "publicado": PUB_S, "empalme": r(emp, 3)})
    guardar("arbol.json", {"ultimo": arbol(datos[ult], *ult), "comparacion": [arbol(datos[k], *k) for k in ((2004, 1), (2016, 2), (2024, 1)) if k in datos]})
    # brecha bruta anual = promedio simple de las brechas trimestrales (evita mezclar precios de distintos trimestres)
    gb = [{"a": a, "trimestres": len(q), **{g: r(100 * np.mean([1 - (x[g][0] / x[g][1]) / (x["AFMCT"][0] / x["AFMCT"][1]) for x in q])) for g in ("AFMCA", "AI", "AIC", "AINC", "CPOyS")}} for a, q in sorted(bruta.items())]

    P = []
    for a, t in trims:
        if (a + 1, t) in datos:
            m, n0, ne, nc = par(datos[(a, t)], datos[(a + 1, t)])
            enl.append({"par": f"{t}T{a}-{t}T{a + 1}", "base": n0, "enlazados": ne, "coherentes": nc, "pct": r(100 * nc / n0)})
            if nc < .25 * n0:   # muestra renovada o identificadores que no enlazan
                enl[-1]["excluido"] = True
                continue
            P.append(m)
    P10 = pd.concat(P, ignore_index=True); P = P10[P10.CH06.between(15, 64)].reset_index(drop=True)
    print(pd.DataFrame(enl).to_string())
    P["VENT"] = P.ORD.map({o: ventana(o) for o in P.ORD.unique()})

    dc = P[(P.ORD >= 2003 * 4 + 2) & (P.ORD <= 2012 * 4 + 3) & P.ORD.mod(4).isin([1, 3])]
    rep = matriz(dc); A, B = np.array(rep["p"], float), np.array(PUB_DC)
    print("\nDI CAPUA 2T y 4T 2003-2013, pares:", dc.ORD.nunique(), "\n", pd.DataFrame(A, CAT).round(1).to_string(header=False))
    assert abs(A - B).max() < 2, "la replica de Di Capua se aparta mas de 2 pp"
    print("dif. absoluta media %.2f, maxima %.2f" % (abs(A - B).mean(), abs(A - B).max()))
    grupos = {"Total": lambda x: x.CH04 > 0, "Varones": lambda x: x.CH04 == 1, "Mujeres": lambda x: x.CH04 == 2, "15 a 29 años": lambda x: x.CH06 <= 29,
              "30 a 49 años": lambda x: x.CH06.between(30, 49), "50 a 64 años": lambda x: x.CH06 >= 50, "Hasta secundario incompleto": lambda x: x.EDUC == 0,
              "Secundario completo": lambda x: x.EDUC == 1, "Superior (completo o no)": lambda x: x.EDUC == 2}
    grupos.update({n: (lambda x, k=k: x.REGION == k) for k, n in REG.items()})
    vs = [v for v in dict.fromkeys(P.sort_values("ORD").VENT) if v]
    vs = [v for v in vs if not v.startswith("Pand")]; vs.insert(vs.index("2021-2024"), next(v for v in P.VENT.dropna().unique() if v.startswith("Pand")))
    mats = {v: {g: matriz(P[(P.VENT == v) & f(P)]) for g, f in grupos.items()} for v in vs}
    # sensibilidad: calibrar enlazados a la base inicial por categoria, sexo, edad y region
    u = P[P.VENT == "2024-2026"].copy(); base = pd.concat([datos[k] for k in datos if (k[0] + 1, k[1]) in datos and ventana(k[0] * 4 + k[1] - 1) == "2024-2026"])
    base = base[base.CH06.between(15, 64)]
    for z in (u, base):
        z["CEL"] = z.C7.astype(int).astype(str) + "_" + z.CH04.astype(int).astype(str) + "_" + pd.cut(z.CH06, [14, 24, 34, 49, 64]).astype(str) + "_" + z.REGION.astype(int).astype(str)
    u["WC"] = u.PONDERA * u.CEL.map(base.groupby("CEL").PONDERA.sum() / u.groupby("CEL").PONDERA.sum())
    cal = matriz(u, peso="WC"); dif = np.nanmax(abs(np.array(cal["p"], float) - np.array(mats["2024-2026"]["Total"]["p"], float)))
    print("Calibrando por desgranamiento, cambio maximo 2024-26: %.2f pp" % dif)
    ti = [f"{o % 4 + 1}T{o // 4}" for o in sorted(P.ORD.unique())]
    guardar("transiciones.json", {"categorias": CAT, "publicado": PUB_DC, "replica": rep, "ventanas": vs, "matrices": mats, "enlace": enl,
                                  "calibrada_2024_2026": cal, "dif_max_calibracion": r(dif, 2), "replica_pares": int(dc.ORD.nunique()), "dif_media": r(abs(A - B).mean(), 2), "dif_max": r(abs(A - B).max(), 2), "ultimo_par": enl[-1]["par"], "inicios": ti})

    br, rot = {}, {}
    for a in range(2004, trims[-1][0]):
        s = P[P.ORD // 4 == a]
        if s.ORD.nunique() < 1 or a == 2015:
            continue
        k = f"{a}-{a + 1}"; br[k] = {"pares": int(s.ORD.nunique()), **brechas(s)}; rot[k] = rotacion(P10[P10.ORD // 4 == a])
    for k in PUB_B:
        print("\nBERTRANOU", k)
        for c, v in PUB_B[k].items():
            print(f"  {c:15s} publicado sin {v[0]} ({v[1]}) con {v[2]} ({v[3]}) | propio sin {br[k][c]['sin']} con {br[k][c]['con']} n={br[k][c]['n']}")
        print(pd.DataFrame({"cat": BORD, "ent_pub": PUB_ROT[k]["ent"], "ent": rot[k]["ent"], "sal_pub": PUB_ROT[k]["sal"], "sal": rot[k]["sal"]}).to_string())
    for k in br:
        print(k, br[k]["pares"], {c: br[k][c]["con"] for c in PUB_B["2005-2006"]})
    print(pd.DataFrame(gb).to_string())
    guardar("segmentacion.json", {"brutas": gb, "ef": br, "publicado_ef": PUB_B, "rotacion": rot, "publicado_rot": PUB_ROT, "orden": BORD})
    s = pd.DataFrame(fotos)
    print(s[["t", "act", "emp", "des", "sub", "nr", "nini", "pub"] + (["inf"] if "inf" in s else [])].tail(12).to_string()); print(json.dumps(arbol(datos[ult], *ult), ensure_ascii=False))



if __name__ == "__main__":
    main()
