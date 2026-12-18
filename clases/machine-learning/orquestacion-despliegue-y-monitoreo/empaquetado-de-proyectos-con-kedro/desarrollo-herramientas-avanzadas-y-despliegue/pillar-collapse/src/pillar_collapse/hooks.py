"""Hooks del proyecto.

Un hook es una función que Kedro llama por su cuenta en un momento preciso del ciclo
de vida de una corrida: Al crear el contexto, antes y después de cada nodo, al leer o
guardar un dataset, al terminar el pipeline o cuando algo falla. Los hooks permiten
agregar comportamiento a todos los nodos sin tocar ninguno de ellos.

Los tres grupos de este archivo se registran en la variable HOOKS de settings.py.
"""

import logging
import time

from kedro.framework.hooks import hook_impl

logger = logging.getLogger(__name__)
lifecycle_logger = logging.getLogger(f"{__name__}.lifecycle")


class NodeTimingHooks:
    """Mide y registra cuánto tarda cada nodo."""

    def __init__(self) -> None:
        self._start_times: dict[str, float] = {}

    @hook_impl
    def before_node_run(self, node) -> None:
        self._start_times[node.name] = time.perf_counter()

    @hook_impl
    def after_node_run(self, node) -> None:
        elapsed = time.perf_counter() - self._start_times.pop(node.name)
        logger.info("Nodo %s terminado en %.3f s", node.name, elapsed)


class LifecycleTraceHooks:
    """Registra, con nivel DEBUG, cada momento del ciclo de vida de una corrida.

    Con la configuración de logging por defecto estos mensajes no se muestran. Para
    verlos, basta con bajar a DEBUG el nivel del logger `pillar_collapse.hooks.lifecycle`.
    """

    @hook_impl
    def after_context_created(self, context) -> None:
        lifecycle_logger.debug("after_context_created: ambiente %s", context.env)

    @hook_impl
    def after_catalog_created(self, catalog) -> None:
        lifecycle_logger.debug(
            "after_catalog_created: %d entradas", len(catalog.keys())
        )

    @hook_impl
    def before_pipeline_run(self, pipeline) -> None:
        lifecycle_logger.debug("before_pipeline_run: %d nodos", len(pipeline.nodes))

    @hook_impl
    def before_node_run(self, node) -> None:
        lifecycle_logger.debug("before_node_run: %s", node.name)

    @hook_impl
    def before_dataset_loaded(self, dataset_name) -> None:
        lifecycle_logger.debug("before_dataset_loaded: %s", dataset_name)

    @hook_impl
    def after_dataset_loaded(self, dataset_name) -> None:
        lifecycle_logger.debug("after_dataset_loaded: %s", dataset_name)

    @hook_impl
    def before_dataset_saved(self, dataset_name) -> None:
        lifecycle_logger.debug("before_dataset_saved: %s", dataset_name)

    @hook_impl
    def after_dataset_saved(self, dataset_name) -> None:
        lifecycle_logger.debug("after_dataset_saved: %s", dataset_name)

    @hook_impl
    def after_node_run(self, node) -> None:
        lifecycle_logger.debug("after_node_run: %s", node.name)

    @hook_impl
    def after_pipeline_run(self, pipeline) -> None:
        lifecycle_logger.debug(
            "after_pipeline_run: %d nodos ejecutados", len(pipeline.nodes)
        )

    @hook_impl
    def on_node_error(self, error, node) -> None:
        lifecycle_logger.debug(
            "on_node_error: %s (%s)", node.name, type(error).__name__
        )

    @hook_impl
    def on_pipeline_error(self, error) -> None:
        lifecycle_logger.debug("on_pipeline_error: %s", type(error).__name__)


class MLflowTrackingHooks:
    """Registra en MLflow los hiperparámetros y las métricas de cada modelo.

    Cada vez que se evalúa un modelo, crea una corrida de MLflow con el nombre de su
    namespace, los hiperparámetros con que se entrenó y sus métricas de prueba. Los
    nodos no saben que MLflow existe: Toda la integración vive en este archivo.
    """

    def __init__(self) -> None:
        self._enabled = False
        self._env = None
        self._run_id = None
        self._model_options: dict[str, dict] = {}

    @hook_impl
    def after_context_created(self, context) -> None:
        # Leemos conf/base/mlflow.yml a través del cargador de configuración.
        config = context.config_loader["mlflow"]
        self._enabled = config["enabled"]
        # Sin --env, el contexto no informa el ambiente y usamos el ambiente por defecto.
        # En el modo servicio, el cargador de configuración no lo expone: Ahí es "local".
        self._env = (
            context.env
            or getattr(context.config_loader, "default_run_env", None)
            or "local"
        )
        if not self._enabled:
            return

        # Importamos MLflow sólo si lo vamos a usar: Su importación toma unos segundos,
        # y no queremos pagarlos en cada comando de Kedro.
        import mlflow  # noqa: PLC0415

        mlflow.set_tracking_uri(config["tracking_uri"])
        mlflow.set_experiment(config["experiment_name"])

    @hook_impl
    def before_pipeline_run(self, run_params) -> None:
        self._run_id = run_params["run_id"]

    @hook_impl
    def after_node_run(self, node, inputs, outputs) -> None:
        if not self._enabled:
            return

        # Al entrenar, guardamos los hiperparámetros del modelo de este namespace.
        if node.func.__name__ == "train_model":
            self._model_options[node.namespace] = inputs[
                f"params:{node.namespace}.model_options"
            ]

        # Al evaluar, registramos una corrida con los hiperparámetros y las métricas.
        elif node.func.__name__ == "evaluate_model":
            import mlflow  # noqa: PLC0415

            metrics = next(iter(outputs.values()))
            options = self._model_options.get(node.namespace)
            with mlflow.start_run(run_name=node.namespace):
                mlflow.set_tags(
                    {
                        "kedro.run_id": self._run_id,
                        "kedro.env": self._env,
                        "kedro.namespace": node.namespace,
                    }
                )
                # Si el modelo no se entrenó en esta corrida, sólo hay métricas.
                if options is not None:
                    mlflow.log_param("estimator", options["estimator"])
                    mlflow.log_params(options["hyperparameters"])
                mlflow.log_metrics(
                    dict(zip(metrics["metric"], metrics["value"], strict=True))
                )
