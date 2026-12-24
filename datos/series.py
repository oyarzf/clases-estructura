# -*- coding: utf-8 -*-
"""Series largas oficiales: datos.gob.ar (EPH anual, empleo registrado) y Banco Mundial (PIB, poblacion)."""
import csv
import io
import json
from pathlib import Path
import requests

SAL = Path("web/empleo/datos"); SAL.mkdir(parents=True, exist_ok=True)


def gob(**ids):
    j = requests.get("https://apis.datos.gob.ar/series/api/series/", params={"ids": ",".join(ids.values()), "limit": 1000, "metadata": "none"}, timeout=60)
    j.raise_for_status()
    return [dict(zip(["t", *ids], f)) for f in j.json()["data"]]


def bm(ind):
    j = requests.get(f"https://api.worldbank.org/v2/country/ARG/indicator/{ind}", params={"format": "json", "per_page": 100}, timeout=60)
    j.raise_for_status()
    return {int(x["date"]): x["value"] for x in j.json()[1] if x["value"] is not None}


eph = gob(des="42.1_EPDT_0_A_30", act="42.1_EPAT_0_A_27", emp="42.1_EPET_0_A_24", sub="42.1_EPST_0_A_30")
pib, pob = bm("NY.GDP.MKTP.KD.ZG"), bm("SP.POP.TOTL")
priv = gob(total="155.2_TLTAL_S_0_0_5")
sipa = gob(priv="151.1_AARIADOTAC_2012_M_26", pub="151.1_AARIADOTAC_2012_M_25")
anual = [{"a": int(x["t"][:4]), **{k: round(100 * x[k], 2) for k in ("des", "act", "emp", "sub")}, "pib": round(pib[int(x["t"][:4])], 2) if int(x["t"][:4]) in pib else None} for x in eph]
por = {}
for x in priv:
    por.setdefault(int(x["t"][:4]), []).append(x["total"])
formales = [{"a": a, "miles": round(sum(v) / 4000, 1), "cada100": round(100 * sum(v) / 4 / pob[a], 2)} for a, v in por.items() if len(v) == 4 and a in pob]


def tabla(url):
    j = requests.get(url, timeout=60); j.raise_for_status(); j.encoding = "utf-8"
    return list(csv.DictReader(io.StringIO(j.text)))


def media(filas, completo=0):
    d = {}
    for t_, v in filas:
        if v not in (None, ""):
            d.setdefault(int(t_[:4]), []).append(float(v))
    return {a: sum(v) / len(v) for a, v in d.items() if len(v) >= completo}


INFRA, ARGEN = "https://infra.datos.gob.ar/catalog/sspm/dataset/", "https://raw.githubusercontent.com/argendatafundar/data/main/"
# --- desempleo del Gran Buenos Aires. 1963-1973: Encuesta de Empleo y Desempleo, ondas de abril y octubre (CEPAL, Precios,
#     salarios y empleo en la Argentina, cuadro 20 y anexo); 1974-2002: EPH puntual; desde 2003: EPH continua (datos.gob.ar)
EED = {1963: [8.8], 1964: [7.5, 5.7], 1965: [5.5, 4.4], 1966: [6.4, 5.0], 1967: [6.2, 6.2], 1968: [5.4, 4.7], 1969: [4.0, 4.0], 1970: [4.8, 5.0], 1971: [5.7, 6.3], 1972: [7.4, 5.8], 1973: [6.1, 5.5]}
des = {a: sum(v) / len(v) for a, v in EED.items()}
des |= {a: 100 * v for a, v in media([(x["indice_tiempo"], x["gran_buenos_aires"]) for x in tabla(INFRA + "343/distribution/343.1/download/tasa-de-desocupacion-por-aglomerado-1974-2003.csv")]).items() if a <= 2002}
des |= {int(x["t"][:4]): 100 * x["v"] for x in gob(v="42.1_EPDG_0_A_28") if int(x["t"][:4]) >= 2003 and x["v"] is not None}
# --- salario real (CEPED, base 1970 = 100) y asalariados sin descuento jubilatorio, publicados por Argendata (Fundar)
sal = {int(x["anio"]): float(x["salario_real_base1970"]) for x in tabla(ARGEN + "SALING/salario_real_base1970.csv")}
nr = {int(x["anio"]): float(x["valor"]) for x in tabla(ARGEN + "INFDES/tasa_informalidad_argentina_tipo_anio.csv") if x["tipo_informalidad"] == "Definición legal" and x["valor"]}
# --- inflacion promedio anual: IPC-GBA hasta 2006; San Luis desde 2007 (INDEC intervenido)
var = lambda m: {a: 100 * (m[a] / m[a - 1] - 1) for a in m if a - 1 in m}
of, sl = (var(media([(x["t"], x["v"]) for x in gob(v=i)], 12)) for i in ("178.1_NL_GENERAL_0_0_13", "197.1_NIVEL_GENERAL_2014_0_13"))
inf = {a: v for a, v in of.items() if 1960 <= a <= 2006} | {a: v for a, v in sl.items() if a >= 2007}
red = lambda d, n=2: {a: round(v, n) for a, v in sorted(d.items())}
largo = {"des": red(des), "sal": red({a: v for a, v in sal.items() if a >= 1950}), "inf": red(inf), "nr": red(nr)}
# --- puestos de trabajo por sector, segundo trimestre de 2019 y de 2020 (INDEC, cuenta de generacion del ingreso)
C = {x["indice_tiempo"][:7]: x for x in tabla(INFRA + "324/distribution/324.1/download/insumo-de-mano-de-obra-por-sector-de-actividad-economica-datos-trimestrales.csv")}
NOM = dict(a="Agro", b="Pesca", c="Minería", d="Industria", e="Electricidad, gas y agua", f="Construcción", g="Comercio", h="Hoteles y restaurantes", i="Transporte", j="Finanzas", k="Inmobiliarias y empresariales", m="Enseñanza", n="Salud y serv. sociales", o="Serv. comunitarios", p="Servicio doméstico")
puestos = []
for l, n in NOM.items():
    k = [c for c in C["2019-04"] if c.startswith(l + "_")]
    tot = next(c for c in k if c.endswith("puestos_trabajo")); reg = next(c for c in k if "asalariado_reg" in c or "asal_reg" in c)
    a, b, g = float(C["2019-04"][tot]), float(C["2020-04"][tot]), float(C["2019-04"][reg])
    puestos.append({"n": n, "reg": round(100 * g / a, 1), "var": round(100 * (b / a - 1), 1)})
json.dump({"anual": anual, "formales": formales, "sipa": [x for x in sipa if x["priv"] is not None], "largo": largo, "puestos": puestos}, open(SAL / "series.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(anual[0], anual[-1]); print(formales[0], formales[-1]); print(sipa[-1])
assert len(anual) >= 44 and len(formales) >= 29
print("desempleo GBA", largo["des"]); print("inflacion", largo["inf"]); print("puestos", puestos)
# controles contra lo leido en los graficos originales
assert all(a in largo["des"] and a in largo["sal"] for a in range(1963, 2025)) and len(puestos) == 15
assert abs(largo["inf"][2002] - 26) < .5 and abs(largo["inf"][1969] - 7.8) < .5
assert all(abs(next(p for p in puestos if p["n"] == n)["var"] - v) < .6 for n, v in (("Industria", -11.9), ("Construcción", -33.3), ("Servicio doméstico", -36.2), ("Enseñanza", -2.7)))
