# -*- coding: utf-8 -*-
"""Arma web/<clase>/index.html: un solo archivo con estilos, codigo y datos adentro (sirve tambien sin conexion)."""
import json
from pathlib import Path

R = Path(__file__).resolve().parents[1]
CLASES = {"empleo": ("La estructura ocupacional", "Mercado de trabajo, informalidad, trayectorias y segmentación. Con datos de la EPH.")}
lee = lambda p: (R / p).read_text(encoding="utf-8")
CAB = '<!DOCTYPE html><html lang="es-AR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{t}</title><style>{css}</style></head>'
for c, (titulo, _) in CLASES.items():
    datos = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((R / f"web/{c}/datos").glob("*.json"))}
    js = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = CAB.format(t=f"{titulo} · Estructura Económica Argentina", css=lee("fuente/comun/clase.css")) + f'''<body>
<header class="barra"><strong>{titulo}</strong><a class="btn solo-lectura opc" href="../">Todas las clases</a><a class="btn solo-lectura opc" href="index.html" download="clase-{c}.html">Descargar</a><button class="btn" id="tema">Claro / oscuro</button><span class="solo-pres" id="cont"></span><button class="btn solo-pres" id="ant" aria-label="Anterior">←</button><button class="btn solo-pres" id="sig" aria-label="Siguiente">→</button><button class="btn pri" id="modo">Presentar</button></header>
<div class="marco"><nav class="indice" aria-label="Bloques de la clase"></nav><main>{lee(f"fuente/{c}/cuerpo.html")}</main></div>
<script>window.DATOS={js}</script><script>{lee("fuente/comun/clase.js")}</script><script>{lee(f"fuente/{c}/{c}.js")}</script></body></html>'''
    (R / f"web/{c}/index.html").write_text(html, encoding="utf-8", newline="\n")
    print(c, len(html) // 1024, "KB")
items = "".join(f'<section class="lam"><h2><a href="{c}/">{t}</a></h2><p>{d}</p></section>' for c, (t, d) in CLASES.items())
(R / "web/index.html").write_text(CAB.format(t="Estructura Económica Argentina", css=lee("fuente/comun/clase.css")) + f'<body><main style="max-width:60rem;margin:auto"><h1 style="margin-top:2rem">Estructura Económica Argentina</h1><p>Clases interactivas de la materia. Fermín Oyarzabal.</p>{items}</main></body></html>', encoding="utf-8", newline="\n")
