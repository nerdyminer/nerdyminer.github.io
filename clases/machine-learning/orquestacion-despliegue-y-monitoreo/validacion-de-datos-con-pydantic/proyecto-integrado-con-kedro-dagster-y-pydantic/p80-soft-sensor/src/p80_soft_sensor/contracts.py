"""
Contratos de datos del sensor virtual de P80, escritos con Pydantic.

El proyecto valida en tres bordes: Lo que entra (lecturas del historizador y ensayos del
laboratorio), lo que configura cada corrida (los parámetros de Kedro) y lo que sale (las
estimaciones y la ficha del modelo). Todos los contratos viven en este módulo, para que haya
un solo lugar donde leer qué acepta el proyecto.
"""

import math
from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    computed_field,
    model_validator,
)
from pydantic_core import PydanticCustomError

# Desplazamiento máximo del cero de los instrumentos, en las unidades de cada señal.
INSTRUMENT_ZERO = -5.0

# Umbrales de las reglas de consistencia entre la alimentación y la potencia del SAG: Con
# más de 500 t/h el molino debería consumir más de 1000 kW, y con menos de 100 t/h no
# debería consumir más de 3000 kW.
FEED_RUNNING_TPH = 500
POWER_RUNNING_KW = 1000
FEED_STOPPED_TPH = 100
POWER_STOPPED_KW = 3000

# Variables que el modelo puede usar.
FeatureName = Literal[
    "feed_tph",
    "sag_kwh_t",
    "ball_mill_kwh_t",
    "sag_solids_pct",
    "cyclone_pressure_bar",
    "pebbles_ratio",
    "water_m3_t",
    "ore_bwi_kwh_t",
    "ore_axb",
]

# Rango físico de un P80 en la alimentación a flotación, en micrones.
P80Microns = Annotated[float, Field(gt=50, le=1000)]


# Validadores reutilizables ----------------------------------------------------------------


def reject_missing(value):
    """Convierte un NaN de una señal obligatoria en un error con nombre propio."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        raise PydanticCustomError("missing_reading", "Reading is missing")
    return value


def snap_instrument_zero(value):
    """Lleva a cero las lecturas negativas dentro del cero del instrumento."""
    if INSTRUMENT_ZERO <= value < 0:
        return 0.0
    return value


def nan_to_none(value):
    """Convierte un NaN de una señal opcional en None."""
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def signal(upper):
    """
    Construye el tipo de una señal obligatoria del circuito.

    Parámetros:
        upper: Límite físico superior de la señal.

    Retorna:
        Un tipo anotado que rechaza los NaN, revisa los límites físicos y lleva a cero el
        desplazamiento del instrumento.
    """
    return Annotated[
        float,
        BeforeValidator(reject_missing),
        Field(ge=INSTRUMENT_ZERO, le=upper),
        AfterValidator(snap_instrument_zero),
    ]


def optional_signal(lower, upper):
    """
    Construye el tipo de una señal opcional del modelo de bloques.

    Parámetros:
        lower: Límite físico inferior de la señal.
        upper: Límite físico superior de la señal.

    Retorna:
        Un tipo anotado que acepta None y revisa los límites físicos.
    """
    return Annotated[
        Annotated[float, Field(ge=lower, le=upper)] | None,
        BeforeValidator(nan_to_none),
    ]


# Contratos de entrada ---------------------------------------------------------------------


class HourlyReading(BaseModel):
    """Una lectura horaria del circuito de molienda, con reglas de proceso."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    timestamp: datetime
    feed_tph: signal(3500)
    sag_power_kw: signal(12000)
    ball_mill_power_kw: signal(12000)
    sag_solids_pct: signal(100)
    cyclone_pressure_bar: signal(3)
    pebbles_tph: signal(1500)
    sag_water_m3h: signal(1500)
    ore_bwi_kwh_t: optional_signal(5, 30) = None
    ore_axb: optional_signal(10, 200) = None

    @model_validator(mode="after")
    def check_feed_and_power(self) -> Self:
        """Revisa que la alimentación y la potencia cuenten la misma historia."""
        if self.feed_tph > FEED_RUNNING_TPH and self.sag_power_kw < POWER_RUNNING_KW:
            raise PydanticCustomError(
                "feed_without_power",
                "Feed {feed} t/h with SAG power {power} kW",
                {"feed": self.feed_tph, "power": self.sag_power_kw},
            )
        if self.feed_tph < FEED_STOPPED_TPH and self.sag_power_kw > POWER_STOPPED_KW:
            raise PydanticCustomError(
                "power_without_feed",
                "SAG power {power} kW with feed {feed} t/h",
                {"feed": self.feed_tph, "power": self.sag_power_kw},
            )
        return self


class LabAssay(BaseModel):
    """Un ensayo diario de P80 entregado por el laboratorio."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    sample_time: datetime
    p80_um: Annotated[P80Microns, BeforeValidator(reject_missing)]


# Contratos de configuración ---------------------------------------------------------------


class FeatureParams(BaseModel):
    """Parámetros del cálculo de variables por bloque y de la tabla diaria."""

    model_config = ConfigDict(extra="forbid")

    running_min_tph: float = Field(gt=0, le=3500)
    block_h: Literal[1, 2, 3, 4, 6, 8, 12]
    min_running_h: int = Field(ge=1)
    day_end_h: int = Field(ge=0, le=23)
    min_blocks: int = Field(ge=1)

    @model_validator(mode="after")
    def check_block_hours(self) -> Self:
        """Un bloque no puede exigir más horas de operación que las que contiene."""
        if self.min_running_h > self.block_h:
            raise PydanticCustomError(
                "running_hours_exceed_block",
                "min_running_h = {hours} exceeds block_h = {block}",
                {"hours": self.min_running_h, "block": self.block_h},
            )
        return self


class LabelParams(BaseModel):
    """Parámetros de la limpieza de la etiqueta diaria."""

    model_config = ConfigDict(extra="forbid")

    valid_range_um: tuple[P80Microns, P80Microns]
    artefact_days: list[Annotated[int, Field(ge=1, le=31)]]
    artefact_min_um: P80Microns


class TrainingParams(BaseModel):
    """Parámetros del ajuste y de la evaluación del modelo."""

    model_config = ConfigDict(extra="forbid")

    test_start: date
    cv_splits: int = Field(ge=2, le=10)
    l1_ratio: list[Annotated[float, Field(gt=0, le=1)]] = Field(min_length=1)
    features: list[FeatureName] = Field(min_length=1)


# Contratos de salida ----------------------------------------------------------------------


class P80Estimate(BaseModel):
    """Una estimación del P80 para un bloque de operación."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    block_end: datetime
    p80_hat_um: P80Microns


class ModelCard(BaseModel):
    """Ficha de un modelo ajustado: Qué datos usó, qué aprendió y cómo le fue."""

    model_config = ConfigDict(extra="forbid")

    model_type: Literal["ElasticNetCV"]
    trained_at: datetime
    train_start: date
    train_end: date
    test_start: date
    train_days: int = Field(gt=0)
    test_days: int = Field(gt=0)
    features: list[FeatureName] = Field(min_length=1)
    alpha: float = Field(gt=0)
    l1_ratio: float = Field(gt=0, le=1)
    coefficients: dict[str, float]
    rmse_model_um: float = Field(ge=0)
    rmse_persistence_um: float = Field(gt=0)

    @computed_field
    @property
    def skill_vs_persistence(self) -> float:
        """Fracción del error de la persistencia que el modelo elimina."""
        return round(1 - self.rmse_model_um / self.rmse_persistence_um, 3)

    @model_validator(mode="after")
    def check_consistency(self) -> Self:
        """El entrenamiento termina antes de la prueba y hay un coeficiente por variable."""
        if self.train_end >= self.test_start:
            raise PydanticCustomError(
                "train_overlaps_test",
                "Training ends on {end}, after the test start {start}",
                {"end": str(self.train_end), "start": str(self.test_start)},
            )
        if list(self.coefficients) != list(self.features):
            raise PydanticCustomError(
                "coefficients_mismatch",
                "Coefficients do not match the model features",
            )
        return self
