"""Project settings. There is no need to edit this file unless you want to change values
from the Kedro defaults. For further information, including these default values, see
https://docs.kedro.org/en/stable/configure/configuration_basics/#configuration"""

# Hooks del proyecto. Kedro los ejecuta en orden inverso al de registro (el último
# registrado se ejecuta primero). Registramos al final el hook de tiempos para que su
# after_node_run se ejecute antes que los demás: Así, la duración de cada nodo no
# incluye el trabajo de los otros hooks, como registrar una corrida en MLflow.
from pillar_collapse.hooks import (
    LifecycleTraceHooks,
    MLflowTrackingHooks,
    NodeTimingHooks,
)

HOOKS = (
    LifecycleTraceHooks(),
    MLflowTrackingHooks(),
    NodeTimingHooks(),
)

# Installed plugins for which to disable hook auto-registration.
# DISABLE_HOOKS_FOR_PLUGINS = ("kedro-viz",)

# Class that manages the KedroSession.
# from kedro.framework.session import KedroSession
# SESSION_CLASS = KedroSession

# Class that manages storing KedroSession data.
# from kedro.framework.session.store import BaseSessionStore
# SESSION_STORE_CLASS = BaseSessionStore
# Keyword arguments to pass to the `SESSION_STORE_CLASS` constructor.
# SESSION_STORE_ARGS = {
#     "path": "./sessions"
# }

# Directory that holds configuration.
# CONF_SOURCE = "conf"

# Class that manages how configuration is loaded.
# from kedro.config import OmegaConfigLoader

# CONFIG_LOADER_CLASS = OmegaConfigLoader

# Keyword arguments to pass to the `CONFIG_LOADER_CLASS` constructor.
CONFIG_LOADER_ARGS = {
    "base_env": "base",
    "default_run_env": "local",
    # Con la fusión "soft", un entorno sólo reemplaza las claves que declara. Con la
    # fusión por defecto, reemplazaría el bloque de primer nivel completo.
    "merge_strategy": {"parameters": "soft"},
    # Patrón propio para la configuración de MLflow: Así, config_loader["mlflow"] lee
    # conf/base/mlflow.yml y su versión del ambiente activo, si existe.
    "config_patterns": {
        "mlflow": ["mlflow*", "mlflow*/**", "**/mlflow*"],
    },
}

# Class that manages Kedro's library components.
# from kedro.framework.context import KedroContext
# CONTEXT_CLASS = KedroContext

# Class that manages the Data Catalog.
# from kedro.io import DataCatalog
# DATA_CATALOG_CLASS = DataCatalog
