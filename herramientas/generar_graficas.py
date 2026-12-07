#!/usr/bin/env python3
"""Genera las imágenes SVG del README en docs/img/ con datos medidos del repo.

Uso: python3 herramientas/generar_graficas.py
Los números salen de git y de los archivos del repo; nada va escrito a mano salvo
el orden y los textos de los diagramas. Paleta: azul de la paleta de referencia de
dataviz para las barras, naranja solo para la alarma. Cada imagen lleva su propio
fondo, así se lee igual con el tema claro y con el oscuro de GitHub.
"""
import re
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "docs" / "img"

FONDO, BORDE, REJILLA = "#ffffff", "#d0d7de", "#eaeef2"
TEXTO, TEXTO2 = "#1f2328", "#59636e"
AZUL, AZUL_SUAVE, NARANJA, VERDE = "#257de0", "#e6f0fc", "#f47230", "#008a17"
FUENTE = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"


def git(*args):
    return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True).stdout


def lineas(carpetas):
    total = 0
    for archivo in git("ls-files", *carpetas).split("\n"):
        ruta = RAIZ / archivo
        if archivo and ruta.is_file():
            try:
                total += len(ruta.read_text(encoding="utf-8").splitlines())
            except (UnicodeDecodeError, OSError):
                pass
    return total


def miles(n):
    return "{:,}".format(n).replace(",", " ")


def lienzo(ancho, alto, titulo, subtitulo, cuerpo):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
        'role="img" aria-label="%s" font-family="%s">\n'
        '<rect x=".5" y=".5" width="%d" height="%d" rx="12" fill="%s" stroke="%s"/>\n'
        '<text x="28" y="40" font-size="18" font-weight="600" fill="%s">%s</text>\n'
        '<text x="28" y="62" font-size="13" fill="%s">%s</text>\n%s</svg>\n'
        % (ancho, alto, ancho, alto, escape(titulo), FUENTE, ancho - 1, alto - 1, FONDO, BORDE,
           TEXTO, escape(titulo), TEXTO2, escape(subtitulo), cuerpo))


def barras_horizontales(titulo, subtitulo, datos, unidad=""):
    """datos: [(etiqueta, valor)], de mayor a menor. Una sola serie, una sola tinta."""
    ancho, fila, arriba, izq, der = 880, 38, 88, 250, 90
    alto = arriba + fila * len(datos) + 28
    maximo = max(v for _, v in datos)
    util = ancho - izq - der
    out = []
    for i in range(1, 5):
        x = izq + util * i / 4
        out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="%s"/>' % (
            x, arriba - 8, x, alto - 22, REJILLA))
    for i, (etiqueta, valor) in enumerate(datos):
        y = arriba + i * fila
        w = max(4, util * valor / maximo)
        out.append('<text x="%d" y="%d" font-size="14" fill="%s" text-anchor="end">%s</text>' % (
            izq - 14, y + 19, TEXTO, escape(etiqueta)))
        out.append('<rect x="%d" y="%d" width="%.1f" height="22" rx="4" fill="%s"/>' % (
            izq, y + 4, w, AZUL))
        out.append('<text x="%.1f" y="%d" font-size="13" font-weight="600" fill="%s">%s%s</text>' % (
            izq + w + 10, y + 20, TEXTO, miles(valor), unidad))
    return lienzo(ancho, alto, titulo, subtitulo, "\n".join(out))


def columnas(titulo, subtitulo, datos):
    ancho, alto, izq, base, tope = 880, 340, 70, 280, 100
    maximo = max(d[1] for d in datos)
    paso = (ancho - izq - 40) / len(datos)
    out = []
    for i in range(0, 5):
        y = base - (base - tope) * i / 4
        out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s"/>' % (
            izq, y, ancho - 28, y, REJILLA))
        out.append('<text x="%d" y="%.1f" font-size="12" fill="%s" text-anchor="end">%d</text>' % (
            izq - 10, y + 4, TEXTO2, round(maximo * i / 4)))
    for i, (etiqueta, valor, parcial) in enumerate(datos):
        ancho_col = 96
        x = izq + paso * i + (paso - ancho_col) / 2
        h = (base - tope) * valor / maximo
        relleno = AZUL_SUAVE if parcial else AZUL
        borde = ' stroke="%s" stroke-width="2" stroke-dasharray="5 4"' % AZUL if parcial else ""
        out.append('<rect x="%.1f" y="%.1f" width="%d" height="%.1f" rx="6" fill="%s"%s/>' % (
            x, base - h, ancho_col, h, relleno, borde))
        out.append('<text x="%.1f" y="%.1f" font-size="15" font-weight="600" fill="%s" '
                   'text-anchor="middle">%d</text>' % (x + ancho_col / 2, base - h - 10, TEXTO, valor))
        out.append('<text x="%.1f" y="%d" font-size="13" fill="%s" text-anchor="middle">%s</text>' % (
            x + ancho_col / 2, base + 24, TEXTO2, escape(etiqueta)))
    return lienzo(ancho, alto, titulo, subtitulo, "\n".join(out))


def caja(x, y, w, h, titulo, detalle="", color=AZUL, relleno=AZUL_SUAVE, numero=None):
    out = ['<rect x="%d" y="%d" width="%d" height="%d" rx="10" fill="%s" stroke="%s" '
           'stroke-width="1.5"/>' % (x, y, w, h, relleno, color)]
    tx = x + w / 2
    if numero is not None:
        out.append('<circle cx="%d" cy="%d" r="13" fill="%s"/>' % (x + 22, y + 22, color))
        out.append('<text x="%d" y="%d" font-size="13" font-weight="700" fill="#fff" '
                   'text-anchor="middle">%s</text>' % (x + 22, y + 27, numero))
    out.append('<text x="%.1f" y="%d" font-size="15" font-weight="600" fill="%s" '
               'text-anchor="middle">%s</text>' % (tx, y + (52 if numero is not None else 30),
                                                   TEXTO, escape(titulo)))
    for i, linea in enumerate(detalle.split("\n") if detalle else []):
        out.append('<text x="%.1f" y="%d" font-size="12" fill="%s" text-anchor="middle">%s</text>' % (
            tx, y + (72 if numero is not None else 50) + i * 16, TEXTO2, escape(linea)))
    return "\n".join(out)


def flecha(x1, y1, x2, y2, etiqueta="", color=TEXTO2):
    out = ['<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1.8" '
           'marker-end="url(#p)"/>' % (x1, y1, x2, y2, color)]
    if etiqueta:
        vertical = x1 == x2
        out.append('<text x="%d" y="%d" font-size="12" font-weight="600" fill="%s" '
                   'text-anchor="%s">%s</text>' % ((x1 + 10) if vertical else (x1 + x2) / 2,
                                                   (y1 + y2) / 2 + (4 if vertical else -8), color,
                                                   "start" if vertical else "middle", escape(etiqueta)))
    return "\n".join(out)


PUNTA = ('<defs><marker id="p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" '
         'markerHeight="8" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" '
         'fill="%s"/></marker></defs>' % TEXTO2)


def flujo_instalacion():
    pasos = [("Clonar", "git clone del repo"), ("Simular", "instalar --simular\nno cambia nada"),
             ("Instalar", "reglas, hooks, mods,\nskills y MCP"),
             ("Poner la clave", "CONTEXT7_API_KEY\nen tu entorno"),
             ("Reiniciar", "cierra y abre\nClaude Code")]
    ancho, w, sep, x0, y0 = 880, 140, 25, 28, 96
    out = [PUNTA]
    for i, (t, d) in enumerate(pasos):
        x = x0 + i * (w + sep)
        out.append(caja(x, y0, w, 112, t, d, numero=i + 1))
        if i:
            out.append(flecha(x - sep + 2, y0 + 56, x - 2, y0 + 56))
    out.append('<text x="28" y="248" font-size="13" fill="%s">Se puede repetir las veces que '
               'haga falta: lo que ya está instalado se salta.</text>' % TEXTO2)
    return lienzo(ancho, 270, "Instalación en cinco pasos",
                  "Igual en Mac, Linux y Windows; cambia solo el comando del paso 3.",
                  "\n".join(out))


def flujo_tope():
    out = [PUNTA]
    out.append(caja(28, 100, 190, 76, "Subagente o sesión", "Claude lanza un subagente\no abres/reanudas una sesión"))
    out.append(flecha(218, 138, 262, 138))
    out.append(caja(262, 100, 190, 76, "Lee el uso de la cuenta", "limites.json: semana\ny ventana de 5 h"))
    out.append(flecha(452, 138, 496, 138))
    # rombo de decisión
    out.append('<polygon points="610,92 724,138 610,184 496,138" fill="%s" stroke="%s" '
               'stroke-width="1.5"/>' % (AZUL_SUAVE, AZUL))
    out.append('<text x="610" y="134" font-size="13" font-weight="600" fill="%s" '
               'text-anchor="middle">¿Ritmo semanal</text><text x="610" y="152" font-size="13" '
               'font-weight="600" fill="%s" text-anchor="middle">por encima?</text>' % (TEXTO, TEXTO))
    out.append(flecha(724, 138, 772, 138, "no", VERDE))
    out.append(caja(772, 100, 80, 76, "Sigue", "como lo\npediste", VERDE, "#e8f5ea"))
    out.append(flecha(610, 184, 610, 232, "sí", NARANJA))
    out.append(caja(480, 232, 260, 76, "Baja el tope", "Sonnet medium o menos\ny aviso en el chat y el tablero",
                    NARANJA, "#fff0e8"))
    out.append(flecha(480, 270, 380, 270))
    out.append('<polygon points="270,232 380,270 270,308 160,270" fill="#fff0e8" stroke="%s" '
               'stroke-width="1.5"/>' % NARANJA)
    out.append('<text x="270" y="266" font-size="13" font-weight="600" fill="%s" '
               'text-anchor="middle">¿Esfuerzo</text><text x="270" y="284" font-size="13" '
               'font-weight="600" fill="%s" text-anchor="middle">xhigh o max?</text>' % (TEXTO, TEXTO))
    out.append(flecha(160, 270, 144, 270, "", NARANJA))
    out.append(caja(28, 232, 116, 76, "EXTRA HIGH", "alarma en cada\nmensaje", NARANJA, "#fff0e8"))
    out.append('<text x="28" y="336" font-size="13" fill="%s">Se salta a propósito con '
               'CLAUDE_SIN_TOPE=1.</text>' % TEXTO2)
    return lienzo(880, 356, "Cómo se controla el gasto",
                  "Cada subagente y cada sesión pasan por el mismo tope, medido en el momento.",
                  "\n".join(out))


def datos():
    carpetas = [("mods", ["mods"]), ("pruebas", ["pruebas"]), ("claude", ["claude"]),
                ("docs", ["docs"]), ("herramientas", ["herramientas"]),
                ("local-services-panel", ["local-services-panel"]),
                ("herdr, terminal y opencode", ["herdr", "terminal", "opencode"]),
                ("nvim", ["nvim"])]
    por_carpeta = sorted(((n, lineas(c)) for n, c in carpetas), key=lambda p: -p[1])
    meses = {}
    for fecha in git("log", "--format=%ad", "--date=format:%Y-%m").split():
        meses[fecha] = meses.get(fecha, 0) + 1
    nombres = ["", "ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
    ultimo = max(meses)
    commits = [("%s %s" % (nombres[int(m[5:])], m[:4]), n, m == ultimo)
               for m, n in sorted(meses.items())]
    pruebas = []
    for mod in sorted((RAIZ / "mods").iterdir()):
        n = 0
        for f in mod.rglob("*"):
            if f.is_file() and "node_modules" not in f.parts and f.suffix in (".ts", ".tsx", ".py"):
                n += len(re.findall(r"(?m)^\s*(?:test|it)\(|^\s*def test_", f.read_text(encoding="utf-8")))
        if n:
            pruebas.append((mod.name, n))
    return por_carpeta, commits, sorted(pruebas, key=lambda p: -p[1])


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    por_carpeta, commits, pruebas = datos()
    imagenes = {
        "instalacion.svg": flujo_instalacion(),
        "tope-de-gasto.svg": flujo_tope(),
        "lineas-por-carpeta.svg": barras_horizontales(
            "Dónde está el código", "Líneas por carpeta, en archivos versionados", por_carpeta),
        "commits-por-mes.svg": columnas(
            "Actividad del repo", "Commits por mes (el último mes, en trazo punteado, está en curso)",
            commits),
        "pruebas-por-mod.svg": barras_horizontales(
            "Pruebas de cada mod", "Casos de prueba por mod (conteo aproximado en sus archivos de prueba)",
            pruebas),
    }
    for nombre, svg in imagenes.items():
        (SALIDA / nombre).write_text(svg, encoding="utf-8")
        print("escrito docs/img/" + nombre)


if __name__ == "__main__":
    main()
