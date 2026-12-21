"""Componente que crea chequeos de rango para las señales del historizador."""

import inspect

import dagster as dg
import pandas as pd

from p80_soft_sensor.defs.partitions import plant_days


class SignalRange(dg.Model):
    """Rango físicamente plausible de una señal."""

    signal: str
    min: float
    max: float
    max_out_share: float = 0.05


class SignalRangeChecks(dg.Component, dg.Resolvable, dg.Model):
    """
    Crea un chequeo por señal sobre un asset particionado de señales horarias.

    Cada chequeo calcula, en las particiones de la corrida, la fracción de valores que cae
    fuera del rango de la señal, y avisa si supera `max_out_share`. Los rangos se escriben en
    el archivo `defs.yaml` del componente, sin tocar código Python.
    """

    asset: str
    ranges: list[SignalRange]

    def build_defs(self, context: dg.ComponentLoadContext) -> dg.Definitions:
        checks = [self._build_check(range_i) for range_i in self.ranges]
        return dg.Definitions(asset_checks=checks)

    def _build_check(self, signal_range: SignalRange) -> dg.AssetChecksDefinition:
        def _check(**inputs) -> dg.AssetCheckResult:
            # Reunimos los valores de la señal en las particiones de la corrida.
            frames = inputs[self.asset]
            values = pd.concat(
                [frame_i[signal_range.signal] for frame_i in frames.values()]
            ).dropna()

            # Calculamos la fracción de valores fuera del rango.
            out = ~values.between(signal_range.min, signal_range.max)
            share = float(out.mean()) if len(values) else 0.0
            return dg.AssetCheckResult(
                passed=share <= signal_range.max_out_share,
                severity=dg.AssetCheckSeverity.WARN,
                metadata={
                    "values": len(values),
                    "out_of_range_share": round(share, 4),
                },
            )

        # Dagster entrega el asset revisado al parámetro que lleva su nombre. Como el nombre
        # viene del YAML, declaramos ese parámetro en la firma de la función.
        _check.__signature__ = inspect.Signature(
            [inspect.Parameter(self.asset, inspect.Parameter.POSITIONAL_OR_KEYWORD)]
        )
        return dg.asset_check(
            asset=self.asset,
            name=f"{signal_range.signal}_in_range",
            description=(
                f"Fracción de valores de {signal_range.signal} fuera de "
                f"[{signal_range.min}, {signal_range.max}]."
            ),
            partitions_def=plant_days,
        )(_check)
