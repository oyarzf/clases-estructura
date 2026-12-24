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
<main tabindex="-1">{lee(f"fuente/{c}/cuerpo.html")}</main>
<footer class="pie"><div id="nav-avance"></div><nav class="indice" aria-label="Bloques de la clase" hidden></nav><button class="btn" id="nav-menu" aria-expanded="false">Índice</button><span class="esp">{titulo}</span><a class="btn opc" href="index.html" download="clase-{c}.html">Descargar</a><button class="btn opc" id="nav-tema">Claro / oscuro</button><button class="btn opc" id="nav-full">Pantalla completa</button><button class="btn" id="nav-ant" aria-label="Anterior">←</button><span id="nav-cont"></span><button class="btn" id="nav-sig" aria-label="Siguiente">→</button></footer>
<script>window.DATOS={js}</script><script>{lee("fuente/comun/clase.js")}</script><script>{lee(f"fuente/{c}/{c}.js")}</script></body></html>'''
    (R / f"web/{c}/index.html").write_text(html, encoding="utf-8", newline="\n")
    print(c, len(html) // 1024, "KB")
items = "".join(f'<section style="margin:1.5rem 0"><h2><a href="{c}/">{t}</a></h2><p>{d}</p></section>' for c, (t, d) in CLASES.items())
(R / "web/index.html").write_text(CAB.format(t="Estructura Económica Argentina", css=lee("fuente/comun/clase.css")) + f'<body style="overflow:auto;display:block"><main style="display:block;max-width:60rem;margin:auto;padding:1rem"><h1 style="margin-top:2rem">Estructura Económica Argentina</h1><p>Clases interactivas de la materia. Fermín Oyarzabal.</p>{items}</main></body></html>', encoding="utf-8", newline="\n")
