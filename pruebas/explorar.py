# -*- coding: utf-8 -*-
"""Diagnostico Bertranou, ronda 3: repetidos, nulos, valores extremos, ponderacion, rama y varios anios.
Se elige la especificacion con 2005-06 y se la prueba en 2010-11 (y al reves), para no sobreajustar."""
import itertools
exec(open("datos/calcular.py", encoding="utf-8").read().replace("\nmain()\n", "\n"))
CC = ["CH04", "CH06", "B", "CALIF", "P21", "PP3E_TOT", "PP04A", "PP04C", "PP07A", "PP07C", "PP07H", "PP07E", "INTENSI", "PONDIIO", "RAMA", "CAT_OCUP", "PP04B1", "CH03", "ORD"]
C = {}
def cargar(a, t):
    if (a, t) not in C:
        d = leer(a, t)
        if d is not None:
            x = pd.Series(division(d).to_numpy(float, na_value=np.nan), index=d.index); d["RAMA"] = np.select([x.between(i, j) for i, j, _ in SEC], range(len(SEC)), -1)
            d = d[CLAVE + CC + ["PONDERA"]].copy()
        C[(a, t)] = d
    return C[(a, t)]
def anio(a):
    P = []
    for t in (1, 2, 3, 4):
        x, y = cargar(a, t), cargar(a + 1, t)
        if x is None or y is None: continue
        m = x.merge(y[CLAVE + CC], on=CLAVE, suffixes=("", "_1")); P.append(m[m.CH04.eq(m.CH04_1) & (m.CH06_1 - m.CH06).between(-1, 2)])
    m = pd.concat(P, ignore_index=True); m["PID"] = m.CODUSU + "_" + m.NRO_HOGAR.astype(str) + "_" + m.COMPONENTE.astype(str) + "_" + m.AGLOMERADO.astype(str)
    return m
BASE = dict(rep="todos", plazo="nulo=tipico", ext="no", ing="mensual", peso="pondera", ctrl="base", edad=(15, 64), excl="nada", nulos="dummy", horas="log")
def est(m, **o):
    o = {**BASE, **o}; m = m[m.CH06.between(*o["edad"])]
    if o["rep"] == "primero": m = m.sort_values("ORD").drop_duplicates("PID")
    if o["rep"] == "ultimo": m = m.sort_values("ORD").drop_duplicates("PID", keep="last")
    m = m[(m.P21 > 0) & (m.P21_1 > 0)].copy()
    if o["excl"] == "domestico": m = m[~(m.PP04B1.eq(1) | m.PP04B1_1.eq(1))]
    if o["excl"] == "planes": m = m[~(m.PP07E.eq(1) | m.PP07E_1.eq(1))]
    h = [m["PP3E_TOT" + s].where(m["PP3E_TOT" + s].between(1, 120)) for s in ("", "_1")]
    m["dh"] = np.log(h[1]) - np.log(h[0]) if o["horas"] == "log" else (h[1] - h[0]) / 40
    m["dy"] = np.log(m.P21_1) - np.log(m.P21)
    if o["ing"] == "horario": m["dy"] -= np.log(h[1]) - np.log(h[0]); m = m[m.dy.notna()]
    if o["ext"].startswith("dy"): c = m.groupby("ORD").dy.transform("median"); m = m[(m.dy - c).abs() <= float(o["ext"][2:])]
    if o["ext"].startswith("p"):
        q = float(o["ext"][1:]) / 100
        for s in ("", "_1"):
            g = m.groupby("ORD")["P21" + s]; m = m[m["P21" + s].between(g.transform(lambda x: x.quantile(q)), g.transform(lambda x: x.quantile(1 - q)))]
    if o["plazo"] == "exige respuesta":
        for s in ("", "_1"): m = m[~(m["B" + s].isin(["AFMCT", "AFMCA"]) & ~m["PP07C" + s].isin([1, 2]))]
    if o["plazo"] == "exige a todos":
        for s in ("", "_1"): m = m[~(m["B" + s].isin(["AFMCT", "AFMCA", "AIC", "AINC"]) & ~m["PP07C" + s].isin([1, 2]))]
    if o["nulos"] == "elimina":
        for s in ("", "_1"): m["m" + s] = m["CALIF" + s].isna() | ~m["PP04C" + s].between(1, 12) | ~m["PP04A" + s].isin([1, 2, 3])
        m["falta"] = m.m | m.m_1
    cs = ["dh"] if o["ing"] == "mensual" else []
    for k in (1, 2, 3): m[f"c_{k}"] = m.CALIF_1.eq(k).astype(float) - m.CALIF.eq(k)
    m["x_pub"] = m.PP04A_1.eq(1).astype(float) - m.PP04A.eq(1); m["x_ch"] = m.PP04C_1.between(1, 5).astype(float) - m.PP04C.between(1, 5); m["x_me"] = m.PP04C_1.between(6, 9).astype(float) - m.PP04C.between(6, 9)
    if "sinant" not in o["ctrl"]:
        for k in (1, 2, 3, 4, 5): m[f"x_a{k}"] = m.PP07A_1.eq(k).astype(float) - m.PP07A.eq(k)
    if "rama" in o["ctrl"]:
        for k in range(len(SEC)): m[f"x_r{k}"] = m.RAMA_1.eq(k).astype(float) - m.RAMA.eq(k)
    res = {}
    for grupos, contr, calif in MOD:
        g = {c: k for k, l in grupos.items() for c in l}; ks = list(grupos)[1:]
        s = m[m.B.isin(g) & m.B_1.isin(g)]; g0, g1 = s.B.map(g), s.B_1.map(g)
        D = np.column_stack([g1.eq(k).astype(float) - g0.eq(k) for k in ks]); T = pd.get_dummies(s.ORD).to_numpy(float)
        X = s[cs + [c for c in s if c.startswith("x_") or c.startswith("c_") and calif]].to_numpy(float); ok = ~np.isnan(X).any(1)
        if o["nulos"] == "elimina": ok &= ~s.falta.to_numpy()
        w = s.PONDERA.to_numpy(float) if o["peso"] == "pondera" else np.ones(len(s)); v = (s.CODUSU + "_" + s.AGLOMERADO.astype(str)).to_numpy(); y = s.dy.to_numpy()
        e2 = [ols_cl(y, np.hstack([D, T]), w, v), ols_cl(y[ok], np.hstack([D, T, X])[ok], w[ok], v[ok])]
        for a, b in contr:
            f = []
            for co, V in e2:
                e = np.zeros(len(co))
                for c, sg in ((a, 1), (b, -1)):
                    if c in ks: e[ks.index(c)] += sg
                f += [100 * e @ co, 100 * np.sqrt(e @ V @ e)]
            res[f"{a} / {b}"] = f + [len(s), int(ok.sum())]
    return res
def nota(r, k):   # desvios en errores estandar publicados
    z = np.array([[(r[c][0] - p[0]) / p[1], (r[c][2] - p[2]) / p[3]] for c, p in PUB_B[k].items()])
    a = np.array([[r[c][0] - p[0], r[c][2] - p[2]] for c, p in PUB_B[k].items()])
    return [round(float(x), 2) for x in (np.sqrt((z ** 2).mean()), np.sqrt((z[:, 0] ** 2).mean()), np.sqrt((z[:, 1] ** 2).mean()), abs(a[:, 0]).mean(), abs(a[:, 1]).mean())]
M = {a: anio(a) for a in (2005, 2010)}; KEY = {2005: "2005-2006", 2010: "2010-2011"}
print("N publicado (observaciones) 05-06: AF/AI 26749/21928, modalidad 18762/15404, AIC/AINC 20155/15563, AF/CPOyS 18172/15855 | 10-11: 33657/27591, 23688/19673, 25626/19806, 25315/21981")
for a in M:
    m = M[a]; print(a, "pares", len(m), "personas", m.PID.nunique(), "PP07C formales", m[m.B.isin(["AFMCT", "AFMCA"])].PP07C.value_counts(dropna=False).to_dict(), "informales", m[m.B.isin(["AIC", "AINC"])].PP07C.value_counts(dropna=False).to_dict())
    d = pd.concat([cargar(a, t) for t in (1, 2, 3, 4) if cargar(a, t) is not None]); o = d[d.CAT_OCUP.isin([1, 2, 3])]
    print("   P21 ocupados: -9 %.1f%%, 0 %.1f%%" % (100 * o.P21.eq(-9).mean(), 100 * o.P21.eq(0).mean()), "CALIF nula %.1f%%" % (100 * o.CALIF.isna().mean()), "tamano sin dato %.1f%%" % (100 * (~o.PP04C.between(1, 12)).mean()), "horas invalidas %.1f%%" % (100 * (~o.PP3E_TOT.between(1, 120)).mean()))
    x = m[(m.P21 > 0) & (m.P21_1 > 0)]; dy = np.log(x.P21_1 / x.P21); print("   d ln ingreso cuantiles", dy.quantile([.001, .01, .05, .25, .5, .75, .95, .99, .999]).round(2).tolist())
OP = dict(rep=["primero", "ultimo"], plazo=["exige respuesta", "exige a todos"], ext=["dy1", "dy1.5", "dy2", "p1", "p2.5"], ing=["horario"], peso=["ninguno"], ctrl=["base+rama", "sinant", "sinant+rama"], edad=[(18, 65), (16, 60), (10, 99)], excl=["domestico", "planes"], nulos=["elimina"], horas=["nivel"])
def linea(n, R): print(f"{n:28s}", {a: nota(R[a], KEY[a]) for a in R}, "|", {a: {c: [round(v[0], 1), round(v[2], 1), v[4]] for c, v in R[a].items()} for a in R}, flush=True)
print("\n### UNO POR VEZ (rmse en EE: total, sin, con; dif abs media sin, con)")
linea("base", {a: est(M[a]) for a in M})
for k, vs in OP.items():
    for v in vs: linea(f"{k}={v}", {a: est(M[a], **{k: v}) for a in M})
print("\n### COMBINACIONES")
G = dict(rep=["todos", "primero"], plazo=["nulo=tipico", "exige respuesta"], ext=["no", "dy1.5", "p1"], peso=["pondera", "ninguno"], ctrl=["base", "base+rama", "sinant+rama"], nulos=["dummy", "elimina"], excl=["nada", "domestico"])
F = []
for v in itertools.product(*G.values()):
    o = dict(zip(G, v)); R = {a: est(M[a], **o) for a in M}; F.append({**o, **{f"r{a}": nota(R[a], KEY[a])[0] for a in M}, "o": o})
F = pd.DataFrame(F); F["suma"] = np.sqrt((F.r2005 ** 2 + F.r2010 ** 2) / 2); pd.set_option("display.width", 250)
print("combinaciones", len(F), "rango", F.suma.min(), F.suma.median(), F.suma.max(), "correlacion entre ventanas", round(F.r2005.corr(F.r2010), 2))
for c in ("suma", "r2005", "r2010"): print("\nmejores por", c); print(F.sort_values(c).drop(columns="o").head(8).round(2).to_string())
print("\npromedio por opcion"); [print(k, F.groupby(k)[["r2005", "r2010", "suma"]].mean().round(3).to_dict("index")) for k in G]
mejor = F.sort_values("suma").o.iloc[0]; print("\n### MEJOR", mejor); linea("mejor", {a: est(M[a], **mejor) for a in M})
print("\n### ESTABILIDAD por anio (sin/con): base y mejor")
for a in range(2004, 2015):
    try: m = anio(a)
    except ValueError: continue
    if len(m) < 5000: print(a, "pocos", len(m)); continue
    b, x = est(m), est(m, **mejor); print(a, len(m), {c: [round(b[c][0], 1), round(b[c][2], 1), round(b[c][3], 1), "|", round(x[c][0], 1), round(x[c][2], 1)] for c in b}, flush=True)
