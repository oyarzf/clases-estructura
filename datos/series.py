# -*- coding: utf-8 -*-
"""Series largas oficiales: datos.gob.ar (EPH anual, empleo registrado) y Banco Mundial (PIB, poblacion)."""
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
json.dump({"anual": anual, "formales": formales, "sipa": [x for x in sipa if x["priv"] is not None]}, open(SAL / "series.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(anual[0], anual[-1]); print(formales[0], formales[-1]); print(sipa[-1])
assert len(anual) >= 44 and len(formales) >= 29
