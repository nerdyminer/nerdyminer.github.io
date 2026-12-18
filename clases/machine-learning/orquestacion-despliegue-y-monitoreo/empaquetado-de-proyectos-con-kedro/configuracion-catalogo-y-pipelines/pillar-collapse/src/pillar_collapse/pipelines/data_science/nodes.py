"""Nodos del pipeline de ciencia de datos."""

import logging

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline as SklearnPipeline
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger(__name__)

# Estimadores disponibles, identificados por el nombre que usa la configuración.
ESTIMATORS = {
    "logistic_regression": LogisticRegression,
    "random_forest": RandomForestClassifier,
}


def split_data(
    model_input_table: pd.DataFrame,
    split_options: dict,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Separa la tabla en conjuntos de entrenamiento y prueba estratificados.

    Parámetros:
        model_input_table: Tabla de entrada de los modelos.
        split_options: Opciones de la partición definidas en parameters_data_science.yml.

    Retorna:
        Las matrices de diseño y los vectores de respuesta de entrenamiento y prueba.
    """
    table = model_input_table.set_index("pillar_id")
    X = table[split_options["features"]]
    y = table[split_options["target"]]

    return train_test_split(
        X,
        y,
        test_size=split_options["test_size"],
        random_state=split_options["random_state"],
        stratify=y,
    )


def train_model(X_train: pd.DataFrame, y_train: pd.Series, model_options: dict):
    """Entrena el estimador indicado en la configuración sobre características estandarizadas.

    Parámetros:
        X_train: Matriz de diseño de entrenamiento.
        y_train: Vector de respuestas de entrenamiento.
        model_options: Nombre del estimador y sus hiperparámetros.

    Retorna:
        El clasificador ajustado.
    """
    # Construimos el estimador a partir de su nombre y sus hiperparámetros.
    estimator_class = ESTIMATORS[model_options["estimator"]]
    estimator = estimator_class(**model_options["hyperparameters"])
    logger.info("Entrenando %s", estimator)

    classifier = SklearnPipeline(
        [
            ("scaler", StandardScaler()),
            ("model", estimator),
        ]
    )
    return classifier.fit(X_train, y_train)


def evaluate_model(classifier, X_test: pd.DataFrame, y_test: pd.Series) -> pd.DataFrame:
    """Calcula las métricas de clasificación sobre el conjunto de prueba.

    Parámetros:
        classifier: Clasificador ajustado.
        X_test: Matriz de diseño de prueba.
        y_test: Vector de respuestas de prueba.

    Retorna:
        Tabla con una fila por métrica.
    """
    y_pred = classifier.predict(X_test)
    y_proba = classifier.predict_proba(X_test)[:, 1]

    return pd.DataFrame(
        {
            "metric": ["accuracy", "f1", "roc_auc"],
            "value": [
                accuracy_score(y_test, y_pred),
                f1_score(y_test, y_pred),
                roc_auc_score(y_test, y_proba),
            ],
        }
    )


def predict_collapse(
    classifier,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    model_input_table: pd.DataFrame,
    location_columns: list[str],
) -> pd.DataFrame:
    """Estima la probabilidad de daño de los pilares de prueba y agrega su ubicación.

    Parámetros:
        classifier: Clasificador ajustado.
        X_test: Matriz de diseño de prueba.
        y_test: Vector de respuestas de prueba.
        model_input_table: Tabla de entrada de los modelos, con las coordenadas.
        location_columns: Columnas de ubicación que se agregan a la salida.

    Retorna:
        Tabla con la ubicación, la clase observada y la probabilidad estimada.
    """
    locations = model_input_table.set_index("pillar_id")[location_columns]

    return (
        locations
        .loc[X_test.index]
        .assign(
            collapse_flag=y_test,
            collapse_proba=classifier.predict_proba(X_test)[:, 1],
        )
        .reset_index()
    )
