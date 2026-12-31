"""Prepara el explorador y el paquete reproducible del proyecto de despacho."""

from io import BytesIO
from pathlib import Path
from runpy import run_path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "proyectos" / "despacho-dinamico"
FILES = [
    ("Inicio", "README.md", "Cómo ejecutar el caso completo."),
    ("Inicio", "requirements.txt", "Versiones del entorno numérico y del orquestador."),
    ("Turno", "model/inputs.py", "Contrato de datos de un turno."),
    ("Turno", "model/timeline.py", "Unir ventanas, medir su intersección y avanzar el reloj."),
    ("Turno", "model/roads.py", "Bancos, rampas, velocidades según la pendiente y rutas más rápidas."),
    ("Plan", "model/lp_model.py", "Construir las restricciones y resolver un bloque."),
    ("Plan", "model/plan.py", "Integrar tasas por ruta y por frente."),
    ("Turno", "model/mine.py", "Crear los calendarios, los tiempos de viaje y las muestras de servicio."),
    ("Decisiones", "model/policies.py", "Repetir tareas, cubrir déficits y anticipar esperas."),
    ("Simulación", "model/engine.py", "Seguir un viaje de evento en evento."),
    ("Experimento", "model/experiment.py", "Formar la referencia, calibrar y comparar políticas."),
    ("Experimento", "model/sensitivity.py", "Repetir cada turno con cinco semillas."),
    ("Experimento", "model/figures.py", "Reconstruir las figuras de los capítulos."),
    ("Pruebas", "model/test_model.py", "Verificar el reloj, la red, las colas y la reproducibilidad."),
    ("Laboratorio", "app/index.html", "Estructurar el plano y la mesa de despacho."),
    ("Laboratorio", "app/lab.css", "Jerarquía de la vista y adaptación móvil."),
    ("Laboratorio", "app/network.js", "Geometría de la red que genera roads.py."),
    ("Laboratorio", "app/simulation.js", "Proponer una pala y ejecutar decisiones."),
    ("Laboratorio", "app/lab.js", "Dibujar la flota y registrar las instrucciones."),
    ("Orquestación", "definitions.py", "Activos, controles bloqueantes y trabajo de Dagster."),
    ("Orquestación", "diagram.py", "Diagrama de dependencias a partir de los activos."),
]


def write(path, payload):
    """
    Conserva la versión en disco cuando la salida es idéntica.
    """
    if not path.exists() or path.read_bytes() != payload:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)


def build():
    """
    Empaqueta únicamente los archivos públicos que se enumeran en el recorrido.
    """
    template = run_path(str(ROOT / "scripts" / "build-bayesian-source-explorer.py"))
    steps = []
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for i, (section, name, description) in enumerate(FILES, start=1):
            content = (PROJECT / name).read_bytes()
            steps.append(dict(
                id=f"paso-{i:02d}", section=section, path=name, description=description,
                language=Path(name).suffix[1:], source=content.decode("utf-8"),
            ))
            archive.writestr(ZipInfo("relevo/" + name), content, compress_type=ZIP_DEFLATED)
        for name in ("dag/index.html", "dag/relevo.svg"):
            archive.writestr(
                ZipInfo("relevo/" + name),
                (PROJECT / name).read_bytes(),
                compress_type=ZIP_DEFLATED,
            )
    html = template["build_explorer_html"](steps)
    html = html.replace("../07-codigo-fuente.html", "../05-codigo.html")
    html = html.replace("Proyecto Kedro", "Despacho dinámico").replace("Volver al artículo", "Volver al capítulo")
    html = html.replace("De la configuración a las pruebas, en orden de lectura.", "De la red de transporte a la mesa de despacho.")
    write(PROJECT / "source/index.html", html.encode("utf-8"))
    write(PROJECT / "relevo.zip", buffer.getvalue())


if __name__ == "__main__":
    build()
