# -*- coding: utf-8 -*-
"""Descarga las bases individuales de la EPH continua (INDEC) y guarda solo las
columnas que usa la clase, un parquet por trimestre, en _cache/eph/.
Los trimestres sin base (3T2007, 3T2015-1T2016, etc.) se informan y se saltean."""
import io, subprocess, sys, tempfile, time, zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path
import pandas as pd
import requests

BASE = "https://www.indec.gob.ar/ftp/cuadros/menusuperior/eph/"
SALIDA = Path("_cache/eph")
COLS = """CODUSU NRO_HOGAR COMPONENTE AGLOMERADO REGION CH03 CH04 CH06 CH07 CH10 NIVEL_ED CH12 CH13 CH14
ESTADO CAT_OCUP CAT_INAC PP02E PP02H PP02I PP3E_TOT PP3F_TOT PP03G PP03I PP03J INTENSI PP04A PP04B_COD PP04B_CAES
PP04B1 PP04C PP04C99 PP04D_COD PP05H PP07A PP07C PP07E PP07H PP07I PP08D1 P21 PONDERA PONDIIO EMPLEO SECTOR
PP10A PP10D""".split()
TEXTO = {"CODUSU", "PP04B_COD", "PP04B_CAES", "PP04D_COD"}


def urls(a, t):
    o = {1: "1er", 2: "2do", 3: "3er", 4: "4to"}[t]
    if a >= 2016:
        n = [f"EPH_usu_{t}_Trim_{a}_txt.zip", f"EPH_usu_{o}Trim_{a}_txt.zip", f"EPH_usu_{o}_Trim_{a}_txt.zip"]
    else:
        n = [f"t{t}{a % 100:02d}_dta.zip", f"t{t}{a % 100:02d}_dta.rar"]
    return [BASE + x for x in n]


def bajar(a, t):
    for u in urls(a, t):
        for intento in range(3):
            try:
                r = requests.get(u, timeout=60, headers={"User-Agent": "Mozilla/5.0 (material docente)"})
                break
            except requests.RequestException as e:
                time.sleep(3 * (intento + 1))
        else:
            print("sin respuesta", u, flush=True)
            continue
        # INDEC contesta 200 con una pagina HTML cuando el archivo no existe
        if r.ok and r.content[:2] == b"PK":
            return "zip", r.content
        if r.ok and r.content[:4] == b"Rar!":
            return "rar", r.content
    return None, None


def elegir(nombres):
    """Archivo de personas: por nombre o, si no, el de datos que no es de hogares."""
    dat = [x for x in nombres if x.lower().endswith((".dta", ".txt", ".csv"))]
    for prueba in (lambda x: "ndiv" in x, lambda x: "pers" in x, lambda x: x.endswith(".dta") and "hog" not in x):
        ok = [x for x in dat if prueba(x.lower().split("/")[-1])]
        if ok:
            return ok[0]
    raise ValueError(f"no reconozco el archivo de personas en {nombres}")


def individual(tipo, crudo):
    if tipo == "zip":
        z = zipfile.ZipFile(io.BytesIO(crudo))
        n = elegir(z.namelist())
        return n, z.read(n)
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "b.rar"
        p.write_bytes(crudo)
        subprocess.run(["unrar", "e", "-y", "-inul", str(p), d + "/"], check=True)
        f = Path(d) / elegir([x.name for x in Path(d).iterdir()])
        return f.name, f.read_bytes()


def procesar(at):
    try:
        return _procesar(at)
    except Exception as e:   # un trimestre con problemas no frena al resto, pero se informa
        return at[0], at[1], f"ERROR {type(e).__name__}: {str(e)[:300]}"


def _procesar(at):
    a, t = at
    f = SALIDA / f"{a}T{t}.parquet"
    if f.exists():
        return a, t, "en cache"
    tipo, crudo = bajar(a, t)
    if tipo is None:
        return a, t, "NO DISPONIBLE"
    nombre, b = individual(tipo, crudo)
    if nombre.lower().endswith(".dta"):
        d = pd.read_stata(io.BytesIO(b), convert_categoricals=False)
    else:
        d = pd.read_csv(io.BytesIO(b), sep=";", dtype=str, encoding="latin-1")
    d.columns = [c.upper().strip() for c in d.columns]
    d = d[[c for c in COLS if c in d.columns]].copy()
    for c in d.columns:
        if c in TEXTO:
            d[c] = d[c].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
        else:
            d[c] = pd.to_numeric(d[c].astype(str).str.replace(",", "."), errors="coerce")
    d["ANO"], d["TRIM"] = a, t
    d.to_parquet(f)
    return a, t, f"{len(d)} filas, faltan {sorted(set(COLS) - set(d.columns))}"


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    hoy = date.today()
    lista = [(a, t) for a in range(2003, hoy.year + 1) for t in (1, 2, 3, 4)
             if (a, t) >= (2003, 3) and (a, t) <= (hoy.year, (hoy.month - 1) // 3 + 1)]
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(procesar, lista))
    for r in res:
        print("%dT%d: %s" % r)
    mal = [r for r in res if r[2].startswith("ERROR")]
    ok = sum(r[2] != "NO DISPONIBLE" for r in res) - len(mal)
    print("Trimestres con base:", ok, "de", len(res))
    if mal:
        sys.exit(f"Con error: {mal}")
    if ok < 80:
        sys.exit("Menos de 80 trimestres: revisar la descarga")
