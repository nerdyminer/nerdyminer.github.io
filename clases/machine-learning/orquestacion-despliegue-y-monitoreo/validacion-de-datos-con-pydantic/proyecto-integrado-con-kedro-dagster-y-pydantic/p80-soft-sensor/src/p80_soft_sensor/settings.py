"""Configuración del proyecto de Kedro. Sólo fijamos lo que cambia respecto de los valores
por defecto."""

# Leemos la configuración común de conf/base y, encima, la del entorno local.
CONFIG_LOADER_ARGS = {
    "base_env": "base",
    "default_run_env": "local",
    # Con la fusión "soft", un entorno o un parámetro de ejecución sólo reemplaza las claves
    # que declara, y conserva el resto del bloque.
    "merge_strategy": {"parameters": "soft"},
}
