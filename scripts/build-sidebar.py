"""Genera _sidebar.yml, la barra lateral del sitio (propuesta 2b).

La barra lateral automática de Quarto (`contents: clases/**`) ordena las
entradas por nombre de archivo y muestra los títulos con su marcado de color.
Este script construye el mismo árbol con dos diferencias:

- Orden: Cada nivel sigue el orden en que su índice padre enlaza a sus hijos
  (el orden editorial de las tarjetas). Los hijos que el índice no enlaza van
  después, por `number-offset`, luego por fecha descendente y luego por título.
- Títulos: Se quitan las etiquetas HTML y el marcado de Markdown, porque la
  navegación no usa la convención de colores de la prosa.

Se ejecuta en `pre-render` y su salida se versiona, porque Quarto lee la
configuración del proyecto antes de los scripts de `pre-render`: Un cambio en
el árbol aparece en el render siguiente.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "_sidebar.yml"
SECTIONS = [("Clases", "clases"), ("Apuntes", "apuntes"), ("Artículos", "articulos"), ("Proyectos", "proyectos")]
# Los índices de recursos son páginas auxiliares, incluso si tienen título propio.
EXCLUDED_DIRS = {"presentacion", "datasets", "images", "media"}



def write_if_changed(path, text):
    """Escribe sólo si el contenido cambió: Quarto preview recarga al ver un archivo reescrito."""
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8")
    return True

def front_matter(path: Path) -> dict[str, str]:
    """Lee los campos simples (una línea) del front matter YAML."""
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---", text, flags=re.S)
    meta: dict[str, str] = {}
    if not match:
        return meta
    for line in match.group(1).splitlines():
        field = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if field:
            meta[field.group(1)] = field.group(2).strip().strip("\"'")
    return meta


def plain(title: str) -> str:
    """Quita etiquetas HTML y marcado de Markdown de un título."""
    title = re.sub(r"<[^>]+>", "", title)
    title = re.sub(r"[*_`]", "", title)
    return re.sub(r"\s+", " ", title).strip()


def title_of(path: Path) -> str:
    meta = front_matter(path)
    title = meta.get("title") or meta.get("pagetitle") or path.parent.name.replace("-", " ").capitalize()
    return plain(title)


def url_of(path: Path) -> str:
    rel = path.relative_to(ROOT).as_posix()
    return "/" + (rel[: -len("index.qmd")] if rel.endswith("index.qmd") else rel[: -len(".qmd")] + ".html")


def children_of(directory: Path) -> list[Path]:
    """Hijos de un directorio: Subdirectorios con índice y páginas sueltas."""
    # Cada proyecto enlaza sus capítulos desde su propia portada.
    projects = ROOT / "proyectos"
    if directory.parent == projects:
        return []
    found = []
    for child in sorted(directory.iterdir()):
        if child.is_dir() and child.name.casefold() not in EXCLUDED_DIRS and (child / "index.qmd").exists():
            found.append(child / "index.qmd")
        elif directory != projects and child.suffix == ".qmd" and child.name != "index.qmd":
            found.append(child)
    return found


def sort_key(parent_text: str, path: Path) -> tuple:
    url = url_of(path)
    position = parent_text.find(url)
    if position < 0:
        # Los índices también enlazan de forma relativa: "slug/" o "pagina.html".
        relative = url.rsplit("/", 2)[-2] + "/" if url.endswith("/") else url.rsplit("/", 1)[-1]
        position = parent_text.find(f"]({relative}") if relative else -1
        if position < 0:
            position = parent_text.find(f'href="{relative}')
    meta = front_matter(path)
    offset = re.match(r"\d+", meta.get("number-offset", ""))
    date = meta.get("date", "")
    return (
        position if position >= 0 else 10**9,
        int(offset.group()) if offset else 10**6,
        "".join(chr(0x10FFFF - ord(c)) for c in date),
        natural_key(title_of(path)),
    )


def natural_key(text: str) -> list:
    """Clave de orden natural: "2. Algo" va antes que "10. Algo"."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text.lower())]


def node(path: Path, depth: int) -> list[str]:
    """Entrada YAML de una página o de una sección con hijos."""
    pad = "  " * depth
    rel = path.relative_to(ROOT).as_posix()
    title = title_of(path).replace('"', '\\"')
    kids = children_of(path.parent) if path.name == "index.qmd" else []
    if not kids:
        return [f'{pad}- text: "{title}"', f"{pad}  href: {rel}"]
    parent_text = path.read_text(encoding="utf-8")
    kids.sort(key=lambda kid: sort_key(parent_text, kid))
    lines = [f'{pad}- section: "{title}"', f"{pad}  href: {rel}", f"{pad}  contents:"]
    for kid in kids:
        lines.extend(node(kid, depth + 2))
    return lines


def main() -> None:
    lines = [
        "# Archivo generado por scripts/build-sidebar.py. No editar a mano.",
        "website:",
        "  sidebar:",
        "    - id: principal",
        "      style: docked",
        "      logo: images/nerdyminer-icon.svg",
        '      logo-alt: "NerdyMiner"',
        '      title: "NerdyMiner"',
        "      search: true",
        "      collapse-level: 1",
        "      tools:",
        "        - icon: translate",
        "          href: en/articles/index.qmd",
        '          text: "English"',
        "      contents:",
        "        - text: Inicio",
        "          href: index.qmd",
        "        - text: Rutas de aprendizaje",
        "          href: rutas/index.qmd",
        "        - text: Mapa de lecturas",
        "          href: rutas/mapa/index.qmd",
        "        - text: Sobre mí",
        "          href: sobre-mi.qmd",
    ]
    for label, folder in SECTIONS:
        index = ROOT / folder / "index.qmd"
        section = node(index, 4)
        section[0] = f'        - section: "{label}"'
        lines.extend(section)
    lines += [
        "    - id: english",
        "      style: docked",
        "      logo: images/nerdyminer-icon.svg",
        '      logo-alt: "NerdyMiner"',
        '      title: "NerdyMiner"',
        "      search: true",
        "      tools:",
        "        - icon: translate",
        "          href: articulos/index.qmd",
        '          text: "Versión en español"',
        "      contents:",
    ]
    english = node(ROOT / "en" / "articles" / "index.qmd", 4)
    english[0] = '        - section: "Articles"'
    lines.extend(english)
    write_if_changed(OUTPUT, "\n".join(lines) + "\n")
    print(f"sidebar: {sum(1 for line in lines if 'href:' in line)} enlaces en {OUTPUT.name}")


if __name__ == "__main__":
    main()
