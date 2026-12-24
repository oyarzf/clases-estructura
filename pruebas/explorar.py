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
print("### 1. MATRIZ DEL ANEXO 3 SEGUN UNIVERSO DE EDAD")
MM = {(a, v): unir(a, v) for a in (2005, 2010) for v in ("base", "35 y quiere", "32 y quiere", "solo plazo")}
for a in (2005, 2010):
    print(a, "publicado  total", TOT[a], "diag", [round(MAT[a][i][i], 1) for i in range(9)])
    for v in ("base", "32 y quiere", "solo plazo"):
        for n, q in {"todos": (0, 120), "14+": (14, 120), "15-64": (15, 64), "18-65": (18, 65)}.items():
            m = MM[a, v]; m = m[m.CH06.between(*q)].copy()
            for s in ("", "_1"): m.loc[m["ESTADO" + s].eq(4), "B" + s] = "INA"
            m = m[m.B.ne("") & m.B_1.ne("")]; w = m.PONDERA
            T = pd.crosstab(m.B, m.B_1, w, aggfunc="sum", normalize="index").reindex(index=BORD, columns=BORD).fillna(0).to_numpy() * 100
            f = (w.groupby(m.B_1).sum() / w.sum() * 100).reindex(BORD)
            print("  %-11s %-6s dif.media %.2f max %.1f total %s diag %s" % (v, n, abs(T - np.array(MAT[a])).mean(), abs(T - np.array(MAT[a])).max(), f.round(1).tolist(), np.diag(T).round(1).tolist()))
print("\n### 2. BRECHAS: PARES vs MODELO CONJUNTO")
print("publicado sin: 2005 AFMCT-AFMCA 5.0 AIC-AINC 22.5 AFMCT-AI 29.5 AFMCA-AI 24.6 AFMCT-AIC 22.0 AFMCT-AINC 44.8 | con 1.8 18.1 19.3 17.5 15.5 33.5")
print("publicado sin: 2010 AFMCT-AFMCA 18.1 AIC-AINC 15.6 AFMCT-AI 34.6 AFMCA-AI 16.6 AFMCT-AIC 28.6 AFMCT-AINC 45.6 | con 7.5 10.9 25.1 17.7 21.9 32.6")
def reg(m, grupos, w, ctrl, contr):
    g = {c: k for k, l in grupos.items() for c in l}; s = m[m.B.isin(g) & m.B_1.isin(g)].copy()
    ks = list(grupos)[1:]; D = np.column_stack([s.B_1.map(g).eq(k).astype(float) - s.B.map(g).eq(k) for k in ks])
    T = pd.get_dummies(s.ORD).to_numpy(float); X = [D, T]
    if ctrl: X.append(s[[c for c in s if c.startswith("d_")] + ["dh"]].to_numpy(float))
    X = np.hstack(X); ok = np.isfinite(X).all(1)
    b, se = ols_cl(s.dy.to_numpy()[ok], X[ok], (s.PONDERA.to_numpy(float) if w else np.ones(len(s)))[ok], s.CODUSU.to_numpy()[ok])
    r_ = {}
    for x, y in contr:
        e = np.zeros(len(b))
        if x in ks: e[ks.index(x)] += 1
        if y in ks: e[ks.index(y)] -= 1
        r_[f"{x}-{y}"] = round(100 * float(e @ b), 1)
    return r_, int(ok.sum())
def prep(m):
    m = m[(m.P21 > 0) & (m.P21_1 > 0)].copy(); m["dy"] = np.log(m.P21_1) - np.log(m.P21)
    h = [m["PP3E_TOT" + s].where(m["PP3E_TOT" + s].between(1, 120)) for s in ("", "_1")]; m["dh"] = np.log(h[1]) - np.log(h[0])
    for k in (1, 2, 3): m[f"d_C{k}"] = m.CALIF_1.eq(k).astype(float) - m.CALIF.eq(k)
    m["d_pub"] = m.PP04A_1.eq(1).astype(float) - m.PP04A.eq(1)
    for n, a, b in (("ch", 1, 5), ("me", 6, 9)): m["d_" + n] = m.PP04C_1.between(a, b).astype(float) - m.PP04C.between(a, b)
    for k in range(1, 6): m[f"d_A{k}"] = m.PP07A_1.eq(k).astype(float) - m.PP07A.eq(k)
    return m
for a in (2005, 2010):
    for v in ("base", "35 y quiere", "32 y quiere", "solo plazo"):
        for n, q in {"15-64": (15, 64), "18-65": (18, 65)}.items():
            for w in (True, False):
                m = prep(MM[a, v]); m = m[m.CH06.between(*q)]; s = []
                for c in (False, True):
                    p, n1 = reg(m, {"AFMCT": ["AFMCT"], "AFMCA": ["AFMCA"]}, w, c, [("AFMCT", "AFMCA")]); p2, _ = reg(m, {"AIC": ["AIC"], "AINC": ["AINC"]}, w, c, [("AIC", "AINC")])
                    j, n2 = reg(m, {"AFMCT": ["AFMCT"], "AFMCA": ["AFMCA"], "AI": ["AIC", "AINC"]}, w, c, [("AFMCT", "AFMCA"), ("AFMCT", "AI"), ("AFMCA", "AI")])
                    k, n3 = reg(m, {x: [x] for x in CL[:4]}, w, c, [("AFMCT", "AFMCA"), ("AIC", "AINC"), ("AFMCT", "AIC"), ("AFMCT", "AINC")])
                    s.append(f"{'con' if c else 'sin'} | pares {p['AFMCT-AFMCA']}/{p2['AIC-AINC']} | conj3 {list(j.values())} | conj4 {list(k.values())} n={n1},{n2}")
                print(a, v, n, "pond" if w else "s/pond", *s, sep="  ")
print("\n### 3. SALVIA")
def serie(i): return {d[0][:7]: d[1] for d in requests.get("https://apis.datos.gob.ar/series/api/series/", params={"ids": i, "limit": 1000, "metadata": "none"}, timeout=60).json()["data"]}
cba, nue, ali = serie("59.4_CSTA_BARIA_0_0_26"), serie("150.1_CSTA_BARIA_0_D_26"), serie("197.1_ALIMENTOS_DAS_2014_0_17")
tri = lambda s, a, t: np.mean([s[f"{a}-{m:02d}"] for m in range(3 * t - 2, 3 * t + 1)])
base06 = tri(cba, 2006, 4) / tri(ali, 2006, 4)
PUBS = {("pais", 2004): [10.0, 14.0, 4.7], ("pais", 2007): [5.6, 12.9, 2.0], ("pais", 2012): [3.9, 8.9, 1.0], ("GBA", 2004): [10.1, 11.7, 4.1], ("GBA", 2007): [5.9, 11.2, 1.6], ("GBA", 2012): [3.8, 8.6, .8]}
for a in (2004, 2007, 2012):
    d = leer(a, 2); viejo = tri(cba, a, 2) if a < 2007 else base06 * tri(ali, a, 2)
    print(a, "CBA adulto eq.", round(viejo, 1), "umbral hora", round(viejo * 3.09 / 160, 2), "P21<=0 entre ocupados pagos", prop(d.P21.le(0), d.ESTADO.eq(1) & d.CAT_OCUP.ne(4), d.PONDERA))
    oc, de = d.ESTADO.eq(1), d.ESTADO.eq(2); pub = d.PP04A.eq(1); h = d.PP3E_TOT.where(d.PP3E_TOT.between(1, 140))
    plan = oc & (d.PP07E.eq(1)); prim = d.NIVEL_ED.isin([1, 2, 7]); seci = d.NIVEL_ED.isin([1, 2, 3, 7]); des5 = d.PP10A.eq(5)
    print("  plan en ocupacion % PEA", prop(plan, oc | de, d.PONDERA), "| PP10A", d[de].groupby("PP10A").PONDERA.sum().div(d[de].PONDERA.sum()).round(3).to_dict(), "| desal", prop(d.ESTADO.eq(3) & d.PP02E.eq(3), oc | de, d.PONDERA))
    for zona, z in (("pais", d.CH06 >= 0), ("GBA", d.REGION.eq(1))):
        print("  ", zona, "publicado", PUBS[zona, a])
        for fac, sem in itertools.product((1.0, 1.1, 1.25), (4.0, 4.33)):
            u = viejo * fac * 3.09 / 160; ind = oc & d.CAT_OCUP.ne(4) & d.P21.gt(0) & (d.P21 / (h * sem) < u)
            pea = z & (oc | de); w = d.PONDERA
            e = (de & (des5 | prim)); priv = ind & ~pub & ~plan & (d.CALIF.eq(4) | seci); pb = plan | ind & pub
            print("     canasta x%.2f sem %.2f: estructural %s  privado %s  publico %s" % (fac, sem, prop(e, pea, w), prop(priv, pea, w), prop(pb, pea, w)))
