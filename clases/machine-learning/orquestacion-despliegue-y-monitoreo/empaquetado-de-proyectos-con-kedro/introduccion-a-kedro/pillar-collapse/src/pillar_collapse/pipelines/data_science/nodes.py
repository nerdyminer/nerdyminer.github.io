"""Nodos del pipeline de ciencia de datos."""

import logging

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline as SklearnPipeline
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger(__name__)


def split_data(
    model_input_table: pd.DataFrame,
    parameters: dict,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Separa la tabla en conjuntos de entrenamiento y prueba estratificados.

    Parámetros:
        model_input_table: Tabla de entrada del modelo.
        parameters: Opciones del modelo definidas en parameters_data_science.yml.

    Retorna:
        Las matrices de diseño y los vectores de respuesta de entrenamiento y prueba.
    """
    # Indexamos por pilar para conservar su identidad en ambos conjuntos.
    table = model_input_table.set_index("pillar_id")
    X = table[parameters["features"]]
    y = table[parameters["target"]]

    return train_test_split(
        X,
        y,
        test_size=parameters["test_size"],
        random_state=parameters["random_state"],
        stratify=y,
    )


def train_model(X_train: pd.DataFrame, y_train: pd.Series, parameters: dict):
    """Entrena una regresión logística sobre características estandarizadas.

    Parámetros:
        X_train: Matriz de diseño de entrenamiento.
        y_train: Vector de respuestas de entrenamiento.
        parameters: Opciones del modelo definidas en parameters_data_science.yml.

    Retorna:
        El clasificador ajustado.
    """
    # Encadenamos la estandarización y el clasificador en un mismo objeto.
    classifier = SklearnPipeline(
        [
            ("scaler", StandardScaler()),
            ("model", LogisticRegression(**parameters["classifier"])),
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
    # Obtenemos las clases y probabilidades estimadas.
    y_pred = classifier.predict(X_test)
    y_proba = classifier.predict_proba(X_test)[:, 1]

    metrics = pd.DataFrame(
        {
            "metric": ["accuracy", "f1", "roc_auc"],
            "value": [
                accuracy_score(y_test, y_pred),
                f1_score(y_test, y_pred),
                roc_auc_score(y_test, y_proba),
            ],
        }
    )
    logger.info("Métricas en prueba:\n%s", metrics.round(3).to_string(index=False))
    return metrics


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
        model_input_table: Tabla de entrada del modelo, con las coordenadas.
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
