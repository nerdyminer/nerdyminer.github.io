"""Contraste directo, sensibilidad al azar y composición del tonelaje."""

import numpy as np
import pandas as pd

from experiment import OUT, history, optimum, run
from policies import GreedyPolicy, PlanPolicy


def replicate(evaluation, params):
    """
    Repite dos políticas bajo varias semillas sin cambiar el calendario del turno.
    """
    rows = []
    for data, _, _ in evaluation:
        shift = data.shift_id
        for seed in [42, 43, 44, 45, 46]:
            base = PlanPolicy(data, data.hist_plan, 600)
            alternative = GreedyPolicy(data, 600, .2, None, True)
            _, before = run(data, base, params, seed)
            _, after = run(data, alternative, params, seed)
            before_mix = np.array([before[i] / before["movement"] for i in data.loaders])
            after_mix = np.array([after[i] / after["movement"] for i in data.loaders])
            rows.append(dict(
                shift=shift, seed=seed,
                difference=after["movement"] - before["movement"],
                composition=np.abs(after_mix - before_mix).sum() / 2,
            ))
    return pd.DataFrame(rows)


def main():
    """
    Recupera el ajuste del disco para la ejecución manual.
    """
    grid = pd.read_csv(OUT / "grid.csv")
    evaluation = [history(i) for i in range(9, 41)]
    replicate(evaluation, optimum(grid)).to_csv(OUT / "seeds.csv", index=False)


if __name__ == "__main__":
    main()
