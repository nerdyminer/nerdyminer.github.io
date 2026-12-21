"""Recurso que conecta Dagster con el proyecto de Kedro."""

from pathlib import Path
from typing import Any

import dagster as dg
from kedro.framework.session import KedroSession
from kedro.framework.startup import bootstrap_project


class KedroProjectResource(dg.ConfigurableResource):
    """
    Acceso al proyecto de Kedro que vive en la misma carpeta.

    Dagster decide qué etapa se ejecuta y cuándo. Kedro sabe cómo se ejecuta cada etapa y
    dónde quedan sus datos. Este recurso es la única costura entre ambos: Abre una sesión de
    Kedro para correr un pipeline o para leer un dataset del catálogo.
    """

    project_dir: str = "."
    env: str | None = None

    def _session(self, runtime_params: dict[str, Any] | None = None) -> KedroSession:
        # Preparamos el proyecto y abrimos una sesión nueva con el entorno configurado.
        project_path = Path(self.project_dir).resolve()
        bootstrap_project(project_path)
        return KedroSession.create(
            project_path=project_path,
            env=self.env,
            runtime_params=runtime_params,
        )

    def run(self, pipeline_name: str, runtime_params: dict[str, Any] | None = None) -> None:
        """Ejecuta un pipeline registrado del proyecto."""
        with self._session(runtime_params) as session:
            session.run(pipeline_names=[pipeline_name])

    def load(self, dataset_name: str) -> Any:
        """Lee un dataset del catálogo del proyecto."""
        with self._session() as session:
            return session.load_context().catalog.load(dataset_name)


@dg.definitions
def resources() -> dg.Definitions:
    """Registra el recurso con la clave que usan los assets y los chequeos."""
    return dg.Definitions(resources={"kedro": KedroProjectResource()})
