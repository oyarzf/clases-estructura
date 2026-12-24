# -*- coding: utf-8 -*-
"""EPH puntual (INDEC, 1974-2003): empleo no registrado del Gran Buenos Aires y brechas
de Bertranou et al. para 1995-96 y 2000-01. Salida: web/empleo/datos/puntual.json."""
import io, re, struct, subprocess, tempfile, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd
import requests
from calcular import CLAVE, brechas, guardar, r

INDEC, CACHE = "https://www.indec.gob.ar", Path("_cache/puntual")
FALTAN = set()
CACHE.mkdir(parents=True, exist_ok=True)
# GBA: archivo con el detalle de beneficios (P23). 1981, 1982 y 1984 no lo traen completo; 1975-79 y 1983 no tienen base publicada
ANTES = {1974: ["BT32374", "BT33374"], 1980: ["DEM01380"], 1985: ["DEM01385"], 1986: ["DEM01386"], 1987: ["DEM01387"], 1988: ["DEM01388"],
         1989: ["BU01389"], 1990: ["DEM01390"], 1991: ["PBT01391"], 1992: ["PBT01392"], 1993: ["PBT01393"], 1994: ["PBT01394"]}


def bajar(url):
    f = CACHE / re.sub(r"\W+", "_", url.split("dbindec/")[-1])
    if f.exists():
        return f.read_bytes()
    for i in range(4):
        try:
            b = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0 (material docente)"}).content
            if b[:2] == b"PK":
                f.write_bytes(b)
                return b
            if b.lstrip()[:1] == b"<":   # pagina de error
                break
        except requests.RequestException:
            pass
        time.sleep(2 * (i + 1))
    FALTAN.add(url)   # algunos enlaces de INDEC no llevan a ningun archivo: se informan
    return None


def dbf(b):
    n, h, l = struct.unpack("<IHH", b[4:12]); campos, p, o = [], 32, 1
    while b[p] != 0x0D:
        campos.append((b[p:p + 11].split(b"\0")[0].decode("latin-1").upper(), b[p + 16], o)); o += b[p + 16]; p += 32
    m = np.frombuffer(b[h:h + n * l], dtype=np.uint8).reshape(n, l)
    d = pd.DataFrame({c: pd.Series(m[:, i:i + w].copy().view(f"S{w}")[:, 0]).str.decode("latin-1").str.strip() for c, w, i in campos})
    return d[m[:, 0] != 42].reset_index(drop=True)


def personas(url):
    b = bajar(url); z = zipfile.ZipFile(io.BytesIO(b))
    n = [x for x in z.namelist() if x.lower().endswith(".dbf") and "per" in x.lower().split("/")[-1]]
    try:
        d = dbf(z.read(n[0]))
    except NotImplementedError:   # compresion antigua (implode), que Python no lee
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "b.zip"; f.write_bytes(b)
            d = dbf(subprocess.run(["unzip", "-p", str(f), n[0]], check=True, capture_output=True).stdout)
    for c in d.columns:
        if c not in ("CODUSU", "COD", "CODIGO", "P20"):
            d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


def no_registro(d):
    """Asalariados sin descuento jubilatorio: P23 suma los beneficios y la jubilacion vale 2 (64 = ninguno)."""
    s = d[d.ESTADO.eq(1) & (d.P17 if "P17" in d else d.CATEGORIA).eq(3)]; v = s[s.P23.between(1, 64)]
    return 100 * v.PONDERA[(v.P23.astype(int) & 2) == 0].sum() / v.PONDERA.sum(), 100 * (1 - len(v) / len(s)), len(v)


def armonizar(d, orden):
    """Lleva la base puntual a los nombres que usa brechas()."""
    d = d[d.CODUSU.ne("")].rename(columns={"H12": "CH06", "H13": "CH04"}).copy(); d["NRO_HOGAR"] = 1; d["ORD"] = orden
    oc, asal = d.ESTADO.eq(1), d.ESTADO.eq(1) & d.P17.eq(3); cp = oc & d.P17.eq(2)
    d["CALIF"] = pd.to_numeric(d.P20.str[-1], errors="coerce"); d.loc[~d.CALIF.isin([1, 2, 3, 4]) | d.P20.str.len().ne(3), "CALIF"] = np.nan
    ok = d.P23.between(1, 64); jub = (d.P23.fillna(0).astype(int) & 2) > 0; f, i = asal & ok & jub, asal & ok & ~jub
    d["PP3E_TOT"] = d.P15P; atip = d.P24.isin([2, 3]) | d.P15P.between(1, 32) & d.P16.eq(1)
    d["B"] = np.select([d.ESTADO.eq(3), d.ESTADO.eq(2), oc & d.P17.eq(1) | cp & d.CALIF.eq(1), cp & d.CALIF.isin([2, 3]), cp & d.CALIF.eq(4),
                        i & d.CALIF.isin([1, 2, 3]), i & d.CALIF.eq(4), f & ~atip, f & atip], ["INA", "DES", "CPPyP", "CPO", "CPS", "AIC", "AINC", "AFMCT", "AFMCA"], "")
    d["PP04A"] = d.P18B; d["PP04C"] = d.P19.map({1: 1, 2: 2, 3: 6, 4: 7, 5: 8, 6: 9, 7: 10, 8: 11}); d["PONDIIO"] = np.nan
    d["PP07A"] = np.select([d.P22.between(6, 90), d.P22.between(1, 5), d.P22M.between(6, 11), d.P22M.between(3, 5), d.P22M.between(1, 2)], [6, 5, 4, 3, 2], np.nan)
    return d


PUB = {"1995-1996": {"AF / AI": [10.2, 4.0, 10.9, 5.0], "AFMCT / AFMCA": [11.9, 2.8, 10.0, 3.6], "AFMCT / AI": [16.3, 4.8, 13.9, 6.1], "AFMCA / AI": [4.4, 5.2, 3.9, 6.7], "AF / CPOyS": [14.0, 7.3, 16.3, 8.9], "AIC / AINC": [8.0, 6.1, 13.2, 6.7]},
       "2000-2001": {"AF / AI": [20.7, 3.3, 18.6, 3.7], "AFMCT / AFMCA": [7.6, 3.0, 2.2, 3.4], "AFMCT / AI": [19.4, 3.5, 17.5, 4.0], "AFMCA / AI": [11.8, 4.2, 15.3, 4.9], "AF / CPOyS": [32.5, 8.6, 28.8, 8.4], "AIC / AINC": [9.7, 6.5, 2.8, 5.9]}}


def main():
    pag = requests.get(INDEC + "/Institucional/Indec/bases_de_datos_eph_amp", timeout=60).text; ondas = {}
    for x in set(re.findall(r'/dbindec/EPH/[^"]*?/Bua\d{5}\.zip', pag)):   # Bua + aglomerado (2) + onda (1) + anio (2)
        g, o, a = re.search(r"Bua(\d\d)(\d)(\d\d)", x).groups(); a = int(a); ondas.setdefault((a + (1900 if a > 50 else 2000), int(o)), {})[int(g)] = INDEC + x
    print({k: len(v) for k, v in sorted(ondas.items())})
    vent = [(a, o) for a in (1995, 1996, 2000, 2001) for o in (1, 3)]
    pedir = {k: [u for g, u in ondas[k].items() if (g < 45 if k in vent else g == 1)] for k in ondas if k[0] <= 2003 and k not in ((2003, 3),)}
    antes = {a: [f"{INDEC}/dbindec/eph/bases_usuarias/{f}.zip" for f in l] for a, l in ANTES.items()}
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(bajar, [u for l in (*pedir.values(), *antes.values()) for u in l]))
    print("Archivos que no estan:", sorted(FALTAN)); assert len(FALTAN) <= 8
    pedir = {k: [u for u in l if u not in FALTAN] for k, l in pedir.items()}
    nr = {}
    for a, l in antes.items():
        try:
            nr[a] = [no_registro(pd.concat([personas(u) for u in l]))]
        except (KeyError, IndexError, AttributeError) as e:
            print("sin dato", a, repr(e)[:120])
    for k in sorted(pedir):
        u = ondas[k].get(1)
        if u and u not in FALTAN:
            nr.setdefault(k[0], []).append(no_registro(personas(u)))
    for a, v in nr.items():
        print(a, [tuple(round(float(y), 1) for y in x) for x in v])
    ser = {a: r(np.mean([x[0] for x in v])) for a, v in sorted(nr.items()) if max(x[1] for x in v) < 5}   # menos de 5% sin respuesta
    assert abs(ser[1985] - 22) < 3 and abs(ser[1996] - 36) < 3 and abs(ser[2001] - 38) < 3, "se aparta de la OIT"
    D = {k: armonizar(pd.concat([personas(u) for u in pedir[k]], ignore_index=True), k[0] * 4 + k[1] - 1) for k in vent}
    print({k: (len(d), d.B.value_counts().to_dict(), "P21 max", d.P21.max()) for k, d in D.items()}); br = {}
    cols = CLAVE + ["CH04", "CH06", "B", "CALIF", "P21", "PP3E_TOT", "PP04A", "PP04C", "PP07A", "PONDIIO", "ORD"]
    for a in (1995, 2000):
        P = []
        for o in (1, 3):
            m = D[(a, o)].merge(D[(a + 1, o)][cols], on=CLAVE, suffixes=("", "_1")); ok = m.CH04.eq(m.CH04_1) & (m.CH06_1 - m.CH06).between(-1, 2)
            print(a, o, "enlazados", len(m), "coherentes", int(ok.sum())); P.append(m[ok & m.CH06.between(15, 64)])
        k = f"{a}-{a + 1}"; br[k] = {"pares": 2, **brechas(pd.concat(P, ignore_index=True))}
        for c, v in PUB[k].items():
            print(f"  {k} {c:15s} publicado sin {v[0]} ({v[1]}) con {v[2]} ({v[3]}) | propio sin {br[k][c]['sin']} con {br[k][c]['con']} n={br[k][c]['n']}")
    guardar("puntual.json", {"nr_gba": ser, "ef": br, "publicado_ef": PUB})


if __name__ == "__main__":
    main()
