# -*- coding: utf-8 -*-
"""Diagnostico: por que la replica de Bertranou difiere y como se reproduce la masa marginal de Salvia."""
import sys, itertools, requests
import numpy as np, pandas as pd
exec(open("datos/calcular.py", encoding="utf-8").read().replace("\nmain()\n", "\n"))
pd.set_option("display.width", 220)
CL = ["AFMCT", "AFMCA", "AIC", "AINC", "CPPyP", "CPO", "CPS"]
MAT = {2005: [[85.54,4.32,.23,2.25,.30,2.58,3.59,.92,.27],[27.38,25.90,.71,9.76,.82,11.78,14.35,7.68,1.62],[4.04,1.64,54.56,21.58,1.16,8.35,1.13,6.50,1.03],[13.33,5.63,5.62,55.09,2.76,9.12,5.24,2.44,.77],[8.22,3.15,1.83,25.72,38.25,3.25,14.08,4.79,.70],[10.50,3.85,2.13,9.48,1.06,43.92,11.09,15.83,2.13],[17.63,8.01,.33,6.09,1.68,11.06,47.60,5.83,1.78],[2.28,1.88,1.23,1.35,.06,4.56,1.07,84.56,3.01],[2.15,5.49,.86,1.79,.56,4.28,3.96,61.78,19.13]],
       2010: [[86.95,3.19,.26,2.24,.18,2.34,3.15,1.45,.25],[34.10,20.91,.88,8.74,.61,11.46,12.09,9.70,1.51],[6.81,1.34,58.29,18.92,.21,5.92,.57,7.85,.07],[15.29,3.94,7.89,53.75,1.25,7.80,4.97,4.41,.70],[14.58,.19,1.30,20.93,39.64,8.85,12.39,.97,1.15],[12.66,7.0,2.96,11.76,.09,37.66,8.82,16.44,2.61],[18.72,6.84,.95,5.74,.82,13.28,43.51,8.26,1.88],[3.61,1.56,1.10,1.53,.03,3.52,1.56,84.67,2.43],[6.62,3.09,1.07,1.79,.26,6.39,8.20,53.67,18.90]]}
TOT = {2005: [46.94,5.68,2.46,8.67,.97,8.38,8.21,17.29,1.40], 2010: [48.87,4.10,3.16,8.08,.49,6.68,6.32,21.01,1.29]}
def atip(d, v):
    h = d.PP3E_TOT.where(d.PP3E_TOT.between(1, 120)); t = d.PP07C.eq(1)
    return {"base": t | d.INTENSI.eq(1), "35 y quiere": t | (h < 35) & d.PP03G.eq(1), "32 y quiere": t | (h <= 32) & d.PP03G.eq(1), "solo plazo": t}[v]
def poner(d, v):
    d = d.copy(); f = d.B.isin(["AFMCT", "AFMCA"]); a = atip(d, v); d.loc[f, "B"] = np.where(a[f], "AFMCA", "AFMCT"); return d
def unir(a, v):
    P = []
    for t in (1, 2, 3, 4):
        x, y = poner(leer(a, t), v), poner(leer(a + 1, t), v)
        m = x.merge(y[CLAVE + ["CH04", "CH06", "B", "CALIF", "P21", "PP3E_TOT", "PP04A", "PP04C", "PP07A", "ORD", "ESTADO"]], on=CLAVE, suffixes=("", "_1"))
        P.append(m[m.CH04.eq(m.CH04_1) & (m.CH06_1 - m.CH06).between(-1, 2)])
    return pd.concat(P, ignore_index=True)
print("### A. MATRIZ con 10 o mas")
for a in (2005, 2010):
    m = unir(a, "32 y quiere"); m = m[m.CH06 >= 10]
    m = m[m.B.ne("") & m.B_1.ne("")]; w = m.PONDERA
    T = pd.crosstab(m.B, m.B_1, w, aggfunc="sum", normalize="index").reindex(index=BORD, columns=BORD).fillna(0).to_numpy() * 100
    f = (w.groupby(m.B_1).sum() / w.sum() * 100).reindex(BORD); d = abs(T - np.array(MAT[a])); n = m.B.value_counts().reindex(BORD)
    print(a, "dif.media %.2f max %.1f" % (d.mean(), d.max()), "total", f.round(1).tolist(), "pub", TOT[a], "diag", np.diag(T).round(1).tolist(), "pub", [round(MAT[a][i][i], 1) for i in range(9)], "casos", n.tolist(), "dif media sin CPS y CPPyP", d[[0,1,3,5,6,7,8]].mean().round(2))
print("### B. BRECHA BRUTA AFMCA (pub 2004-11: 36.8 32.0 28.0 31.1 30.4 30.3 32.4 27.4)")
for v in ("base", "32 y quiere"):
    o = []
    for a in range(2004, 2012):
        g = []
        for q in (1, 2, 3, 4):
            d = leer(a, q)
            if d is None: continue
            d = poner(d, v); d = d[d.P21 > 0]; mu = lambda c: np.average(d.P21[d.B == c], weights=d.PONDERA[d.B == c]); g.append(100 * (1 - mu("AFMCA") / mu("AFMCT")))
        o.append(round(np.mean(g), 1))
    print(v, o)
print("\n### 3. SALVIA")
def serie(i): return {d[0][:7]: d[1] for d in requests.get("https://apis.datos.gob.ar/series/api/series/", params={"ids": i, "limit": 1000, "metadata": "none"}, timeout=60).json()["data"]}
cba, nue, ali = serie("59.4_CSTA_BARIA_0_0_26"), serie("150.1_CSTA_BARIA_0_D_26"), serie("197.1_ALIMENTOS_DAS_2014_0_17")
tri = lambda s, a, t: np.mean([s[f"{a}-{m:02d}"] for m in range(3 * t - 2, 3 * t + 1)])
base06 = tri(cba, 2006, 4) / tri(ali, 2006, 4)
PUBS = {("pais", 2004): [10.0, 14.0, 4.7], ("pais", 2007): [5.6, 12.9, 2.0], ("pais", 2012): [3.9, 8.9, 1.0], ("GBA", 2004): [10.1, 11.7, 4.1], ("GBA", 2007): [5.9, 11.2, 1.6], ("GBA", 2012): [3.8, 8.6, .8]}

trs = sorted((int(f.stem[:4]), int(f.stem[5])) for f in ENT.glob("*.parquet"))
print("desempleo estructural publicado pais 10.0 5.6 3.9 | GBA 10.1 5.9 3.8")
for a in (2004, 2007, 2012):
    d = leer(a, 2); de, pea, ina = d.ESTADO.eq(2), d.ESTADO.isin([1, 2]), d.ESTADO.eq(3); w = d.PONDERA; pr, si = d.NIVEL_ED.isin([1, 2, 7]), d.NIVEL_ED.isin([1, 2, 3, 7])
    print(a, "PP02E ina", d[ina].PP02E.value_counts().to_dict(), "PP02H ina", d[ina].PP02H.value_counts().to_dict(), "PP02E des", d[de].PP02E.value_counts().to_dict())
    for zn, z in (("pais", d.CH06 >= 0), ("GBA", d.REGION.eq(1))):
        o = {"base": de & (d.PP10A.eq(5) | pr), "6m+": de & (d.PP10A.isin([4, 5]) | pr), "sec inc": de & (d.PP10A.eq(5) | si), "+PP02E34": de & (d.PP10A.eq(5) | pr) | ina & d.PP02E.isin([3, 4]), "+PP02H": de & (d.PP10A.eq(5) | pr) | ina & d.PP02H.eq(1), "+PP02H 18-65": de & (d.PP10A.eq(5) | pr) | ina & d.PP02H.eq(1) & d.CH06.between(18, 65)}
        print("  ", zn, {k: round(100 * w[z & x].sum() / w[z & pea].sum(), 2) for k, x in o.items()})
print("serie: canasta vieja (San Luis) y nueva")
for a, t in trs:
    if t != 2 and (a, t) < (2024, 1): continue
    d = leer(a, t); viejo = tri(cba, a, t) if a < 2007 else base06 * tri(ali, a, t) if (a, t) <= (2026, 1) else np.mean([base06 * ali[f"{a}-{m:02d}"] for m in range(3 * t - 2, 3 * t + 1) if f"{a}-{m:02d}" in ali])
    oc = d.ESTADO.eq(1); pub = d.PP04A.eq(1); h = d.PP3E_TOT.where(d.PP3E_TOT.between(1, 140)); plan = oc & d.PP07E.eq(1); seci = d.NIVEL_ED.isin([1, 2, 3, 7])
    w = d.PONDERA.astype(float); wi = d.PONDIIO.where(d.PONDIIO.notna(), d.PONDERA).astype(float); pea = w[d.ESTADO.isin([1, 2])].sum()
    o = [round(viejo, 1)]
    us = [viejo] + ([tri(nue, a, t)] if a >= 2016 else [])
    for u in us:
        ind = oc & d.CAT_OCUP.ne(4) & d.P21.gt(0) & (d.P21 / (h * 4) < u * 3.09 / 160)
        o += [round(100 * wi[ind & ~pub & ~plan & (d.CALIF.eq(4) | seci)].sum() / pea, 1), round(100 * (wi[ind & pub & ~plan].sum() + w[plan].sum()) / pea, 1)]
    print(a, t, o, "nueva", round(us[-1], 0), "resp", prop(d.P21.gt(0), oc & d.CAT_OCUP.ne(4), w), "plan", round(100 * w[plan].sum() / pea, 2), "wi/w", round(wi[oc & d.CAT_OCUP.ne(4)].sum() / w[oc & d.CAT_OCUP.ne(4)].sum(), 3))
