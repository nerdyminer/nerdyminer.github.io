"""Construye el mapa de lecturas a partir de las relaciones editoriales.

Lee `rutas/mapa/datos/entradas.tsv` y `rutas/mapa/datos/relaciones.tsv`, cruza
cada entrada con `learning-content.json` y con su QMD, y escribe en `rutas/mapa/`:

- `reading-graph.json`: Nodos, relaciones y capas del grafo.
- `reading-graph.graphml`: El mismo grafo para Gephi o yEd.
- `visor.html`: El visor interactivo, con los datos incrustados.

Una flecha A -> B indica que A ayuda a estudiar B. Las relaciones de tipo
`base` determinan las capas; las de tipo `apoyo` sólo se dibujan.
"""

from __future__ import annotations

import csv
import json
import posixpath
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "rutas" / "mapa" / "datos"
OUT = ROOT / "rutas" / "mapa"
TEMPLATES = Path(__file__).resolve().parent / "reading-graph"
SITE = "https://nerdyminer.github.io"

SKIPPED_SECTIONS = re.compile(
    r"^Idea central|^Sobre las fuentes|^Introducción$|^Comentarios finales"
    r"|^Preparación del entorno|^Guía de lectura|en (construcción|desarrollo)",
    re.IGNORECASE,
)
STATUS = re.compile(r"^## (Apunte en construcción|Entrada en desarrollo)", re.IGNORECASE | re.MULTILINE)
NAVIGATION = re.compile(r"←|→|siguiente|anterior|volver al proyecto", re.IGNORECASE)
MD_LINK = re.compile(r"\[([^\]\n]+)\]\(([^\s)#]+)")



def write_if_changed(path, text):
    """Escribe sólo si el contenido cambió: Quarto preview recarga al ver un archivo reescrito."""
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8")
    return True

def read_table(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def clean_document(text: str) -> str:
    """Quita bloques de código y comentarios, que no cuentan como prosa."""
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def section_titles(document: str) -> list[str]:
    """Títulos de nivel 2 de la entrada, sin los que encabezan un callout."""
    titles: list[str] = []
    # Cada bloque ::: abierto se apila; True marca un callout.
    stack: list[bool] = []
    for line_i in document.splitlines():
        fence_i = re.match(r"^\s*(:{3,})\s*(.*)$", line_i)
        if fence_i:
            if fence_i.group(2):
                stack.append("callout" in fence_i.group(2))
            elif stack:
                stack.pop()
            continue
        heading_i = re.match(r"^## (.+)$", line_i)
        if heading_i and not any(stack):
            title_i = re.sub(r"\s*\{[^}]*\}\s*$", "", heading_i.group(1))
            titles.append(re.sub(r"<[^>]+>", "", title_i).strip())
    return titles


def build_nodes(catalog: dict[str, dict]) -> tuple[list[dict], dict[int, str]]:
    nodes: list[dict] = []
    documents: dict[int, str] = {}
    for row_i in read_table(DATA / "entradas.tsv"):
        node_id = int(row_i["id"])
        source = row_i["fuente"]
        item = catalog.get(source)
        if item is None:
            print(f"reading-graph: aviso, {source} no está en el catálogo; se omite", file=sys.stderr)
            continue
        qmd = ROOT / source
        document = clean_document(qmd.read_text(encoding="utf-8")) if qmd.exists() else ""
        documents[node_id] = document
        sections = section_titles(document)
        status = STATUS.search(document)
        nodes.append(
            {
                "id": node_id,
                "name": row_i["nombre"],
                "title": item["title"],
                "source": source,
                "kind": item["kind"],
                "url": item["url"],
                "local": item["url"],
                "summary": item.get("summary", ""),
                "status": status.group(1) if status else "",
                "sections": [s for s in sections if not SKIPPED_SECTIONS.search(s)],
            }
        )
    return nodes, documents


def find_citation(target: dict, source: dict, document: str) -> str:
    """Etiqueta de un enlace del QMD de `source` hacia `target`, si existe."""
    for label, url in MD_LINK.findall(document):
        if NAVIGATION.search(label):
            continue
        path = re.sub(r"^https?://nerdyminer\.github\.io", "", url)
        if not path.startswith("/"):
            path = "/" + posixpath.normpath(posixpath.join(posixpath.dirname(source["source"]), path))
            if url.endswith("/"):
                path += "/"
        if path in (target["url"], "/" + target["source"]) or re.sub(r"index\.html$", "", path) == target["url"]:
            return label
    return ""


def layers(nodes: list[dict], edges: list[dict]) -> list[list[int]]:
    """Capas por el camino más largo desde una raíz; falla si hay un ciclo."""
    depth: dict[int, int] = {}
    result: list[list[int]] = []
    while len(depth) < len(nodes):
        batch = [
            n["id"]
            for n in nodes
            if n["id"] not in depth and all(e["to"] != n["id"] or e["from"] in depth for e in edges)
        ]
        if not batch:
            pending = [n["name"] for n in nodes if n["id"] not in depth]
            raise SystemExit("reading-graph: hay un ciclo entre " + ", ".join(pending))
        for node_id in batch:
            depth[node_id] = len(result)
        result.append(batch)
    return result


def reach(node_id: int, edges: list[dict], reverse: bool = False) -> list[int]:
    known = [node_id]
    seen = {node_id}
    for current in known:
        for e in edges:
            start, end = (e["to"], e["from"]) if reverse else (e["from"], e["to"])
            if start == current and end not in seen:
                seen.add(end)
                known.append(end)
    return known[1:]


def write_graphml(nodes: list[dict], edges: list[dict]) -> None:
    def keys(kind: str, names: list[str]) -> list[str]:
        return [f'<key id="{k}" for="{kind}" attr.name="{k}" attr.type="string"/>' for k in names]

    def attrs(values: dict) -> str:
        return "".join(f'<data key="{k}">{escape(str(v))}</data>' for k, v in values.items())

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">',
        *keys("node", ["label", "title", "source", "kind", "url", "status"]),
        *keys("edge", ["type", "reason", "citation"]),
        '<graph id="progresion" edgedefault="directed">',
    ]
    for n in nodes:
        values = {k: n[k] for k in ("title", "source", "kind", "url", "status")}
        lines.append(f'<node id="n{n["id"]}">' + attrs({"label": n["name"], **values}) + "</node>")
    for e in edges:
        values = {k: e[k] for k in ("type", "reason", "citation")}
        lines.append(f'<edge source="n{e["from"]}" target="n{e["to"]}">' + attrs(values) + "</edge>")
    lines += ["</graph></graphml>"]
    write_if_changed(OUT / "reading-graph.graphml", "\n".join(lines))


def main() -> None:
    # Quarto exige UTF-8 en la salida de los scripts de pre-render; en una consola de
    # Windows, Python escribiría por defecto en cp1252 y los acentos romperían el render.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    catalog_items = json.loads((ROOT / "learning-content.json").read_text(encoding="utf-8"))["items"]
    catalog = {item["source"]: item for item in catalog_items}
    nodes, documents = build_nodes(catalog)
    by_id = {n["id"]: n for n in nodes}
    if len(by_id) != len(nodes) or len({n["source"] for n in nodes}) != len(nodes):
        raise SystemExit("reading-graph: hay identificadores o fuentes repetidos en entradas.tsv")

    # Las lecturas nuevas del catálogo deben clasificarse a mano en entradas.tsv.
    missing = [
        source
        for source in catalog
        if "/presentacion/" not in source and source not in {n["source"] for n in nodes}
    ]
    for source in missing:
        print(f"reading-graph: aviso, {source} aún no está en el mapa", file=sys.stderr)

    edges: list[dict] = []
    seen: set[tuple[int, int]] = set()
    for row_i in read_table(DATA / "relaciones.tsv"):
        start, end = int(row_i["desde"]), int(row_i["hasta"])
        if start not in by_id or end not in by_id:
            print(f"reading-graph: aviso, relación {start}-{end} omitida", file=sys.stderr)
            continue
        valid = start != end and row_i["motivo"] and row_i["tipo"] in ("base", "apoyo")
        if not valid or (start, end) in seen:
            raise SystemExit(f"reading-graph: relación inválida o repetida {start}-{end}")
        seen.add((start, end))
        edges.append(
            {
                "from": start,
                "to": end,
                "type": row_i["tipo"],
                "reason": row_i["motivo"],
                "citation": find_citation(by_id[start], by_id[end], documents[end]),
            }
        )

    layers(nodes, edges)
    base = [e for e in edges if e["type"] == "base"]
    stages = layers(nodes, base)
    for n in nodes:
        n["ancestors"] = reach(n["id"], base, reverse=True)
        n["descendants"] = reach(n["id"], base)
        n["stage"] = next(i for i, layer_i in enumerate(stages) if n["id"] in layer_i)

    data = {"nodes": nodes, "edges": edges, "stages": stages}
    write_if_changed(OUT / "reading-graph.json", json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    write_graphml(nodes, edges)

    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    core = (TEMPLATES / "nucleo.js").read_text(encoding="utf-8").replace("/*DATOS*/", payload, 1)
    page = (TEMPLATES / "visor.html.in").read_text(encoding="utf-8").replace("/*NUCLEO*/", core, 1)
    write_if_changed(OUT / "visor.html", page)

    print(
        f"reading-graph: {len(nodes)} entradas, {len(base)} bases, {len(edges) - len(base)} apoyos, "
        f"{len(stages)} capas, {sum(1 for e in edges if e['citation'])} enlaces citados"
    )


if __name__ == "__main__":
    main()
