"""Regenera las figuras de los tres capítulos técnicos a partir de las tablas del experimento."""

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns


from mine import MIX
from roads import (
    BENCH_HEIGHT, CREST_Z, DUMPS, EDGES, FLOOR_Z, LOADERS, route, segments, wall_point,
)

ROOT = Path(__file__).resolve().parent.parent
sns.set_theme()
plt.style.use("bmh")
plt.rcParams.update({
    "figure.dpi": 90, "figure.titlesize": 14, "axes.titlesize": 13,
    "axes.labelsize": 12, "figure.labelsize": 12, "legend.fontsize": 10,
    "legend.title_fontsize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left",
})
teal, clay, blue, ink = "#007263", "#BD4B19", "#306598", "#19363B"
palette = [clay, teal, blue]


def read(name):
    """
    Lee una tabla con el mismo nombre que la salida del experimento.
    """
    return pd.read_csv(ROOT / "data" / (name + ".csv"))


def save(fig, name):
    """
    Escribe un gráfico estático para el sitio sin incluir rutas del equipo local.
    """
    folder = ROOT / "assets"
    folder.mkdir(exist_ok=True)
    fig.savefig(folder / (name + ".png"), dpi=165, bbox_inches="tight")
    plt.close(fig)


def network():
    """
    Dibuja la red vial sobre los bancos del rajo y el perfil de las rutas cargadas.
    """
    fig, (plan, profile) = plt.subplots(
        2, 1, figsize=(9, 9.4), height_ratios=[2.1, 1], layout="constrained",
    )

    # Trazamos un contorno cada dos bancos para representar las paredes del rajo.
    angles = np.linspace(0, 360, 361)
    for z_i in np.arange(FLOOR_Z, CREST_Z + 1, 2 * BENCH_HEIGHT):
        ring_i = wall_point(angles, z_i)
        plan.plot(ring_i[:, 0], ring_i[:, 1], color="#a8a493", lw=.7, zorder=1)
    crest = wall_point(angles, CREST_Z)
    plan.plot(crest[:, 0], crest[:, 1], color="#6f6a58", lw=1.4, zorder=1)

    # Dibujamos todos los caminos de la red.
    for path_i in EDGES.values():
        plan.plot(path_i[:, 0], path_i[:, 1], color="#4b5652", lw=5, solid_capstyle="round", zorder=2)
        plan.plot(path_i[:, 0], path_i[:, 1], color="#f8f2d9", lw=2.6, zorder=3)

    # Superponemos las rutas cargadas admisibles de cada frente.
    for i, (name_i, mix_i) in enumerate(MIX.items()):
        for k, (dump_j, share_j) in enumerate(mix_i):
            path_j = route(name_i, dump_j, True)[2]
            plan.plot(path_j[:, 0], path_j[:, 1], color=palette[i], lw=.8 + 2 * share_j,
                      ls="-" if k == 0 else "--", zorder=4 + i)
            length_j = np.r_[0, np.cumsum(segments(path_j)[0])]
            profile.plot(length_j / 1000, path_j[:, 2], color=palette[i],
                         ls="-" if k == 0 else "--", label=f"{name_i} a {dump_j}")

    # Rotulamos las palas, las descargas y sus cotas.
    offsets = {"Ámbar": (-30, 10), "Jade": (30, -22), "Ónix": (-34, -18)}
    for name_i, (x_i, y_i, z_i) in LOADERS.items():
        plan.scatter(x_i, y_i, s=90, color=ink, zorder=8)
        plan.annotate(f"{name_i} ({z_i:.0f} m)", (x_i, y_i), xytext=offsets[name_i],
                      textcoords="offset points", ha="center", weight="bold", color=ink,
                      bbox=dict(facecolor="white", edgecolor="none", alpha=.85, pad=1.5), zorder=9)
    for name_i, (x_i, y_i, z_i) in DUMPS.items():
        plan.scatter(x_i, y_i, marker="s", s=90, color=ink, zorder=8)
        plan.annotate(f"{name_i} ({z_i} m)", (x_i, y_i), xytext=(0, 10),
                      textcoords="offset points", ha="center", weight="bold", color=ink, zorder=9)
    plan.set(xlabel="Este local (m)", ylabel="Norte local (m)", xlim=(20, 3150), ylim=(120, 2150))
    plan.set_aspect("equal", adjustable="datalim")
    plan.set_title("Bancos, rampas y caminos")
    profile.set(xlabel="Distancia recorrida (km)", ylabel="Cota (m)", ylim=(70, 345))
    profile.set_title("Perfil de las rutas cargadas")
    profile.legend(ncols=3, loc="upper left", fontsize=10)
    save(fig, "red")


def baseline():
    """
    Dibuja la red dirigida, el ciclo observado y el efecto de la latencia.
    """
    network()

    cycles = read("cycles").dropna(subset=["t_empty"])
    fig, axes = plt.subplots(2, 1, figsize=(9, 5.2), layout="constrained")
    grouped = cycles.assign(tip=cycles.t_empty-cycles.t_dump_start).groupby("loader")
    left = np.zeros(3)
    for col, label, color in zip(
        ["empty_s","queue_loader_s","spot_s","loading_s","haul_s","queue_dump_s","tip"],
        ["Vacío","Cola en pala","Aculatamiento","Carguío","Cargado","Cola en descarga","Volteo"],
        ["#306598","#b34122","#e99844","#6c4c8d","#087868","#cf6177","#414c56"],
    ):
        width = grouped[col].mean().reindex(LOADERS).values/60
        axes[0].barh(list(LOADERS),width,left=left,color=color,label=label)
        left += width
    axes[0].set_xlabel("Duración media del ciclo completo (min)")
    axes[0].legend(ncols=4,loc="lower center",bbox_to_anchor=(.5,1.01))
    for i, name in enumerate(LOADERS):
        a = cycles[cycles.loader==name]
        axes[1].scatter(a.t_arrive_loader/3600,a.queue_loader_s/60, s=13,
                        color=palette[i], label=name, alpha=.85)
    axes[1].set(xlabel="Hora transcurrida del turno",ylabel="Cola en pala (min)",xlim=(0,12))
    axes[1].legend(ncols=3,loc="upper right")
    save(fig,"ciclo")

    # Rastreamos la interrupción que deja dos camiones esperando en Jade.
    fig, ax = plt.subplots(figsize=(9,3.4), layout="constrained")
    from mine import make_shift
    a,b = make_shift(9).loader_ready["Jade"][0,1], make_shift(9).loader_ready["Jade"][1,0]
    ax.axvspan((a-18000)/60,(b-18000)/60,color=clay,alpha=.12,label="Pala detenida")
    sample=cycles.query("loader=='Jade' and 18000 < t_arrive_loader < 20300")
    for i,row in enumerate(sample.itertuples()):
        ax.barh(i, row.queue_loader_s/60, left=(row.t_arrive_loader-18000)/60,
                color=blue, label="Cola" if not i else None)
        ax.barh(i, row.spot_s/60, left=(row.t_load_start-row.spot_s-18000)/60,
                color="#cb8c32", label="Aculatamiento" if not i else None)
        ax.barh(i,row.loading_s/60,left=(row.t_load_start-18000)/60,
                color=teal,label="Carguío" if not i else None)
    ax.set(yticks=np.arange(len(sample)),yticklabels=sample.truck,xlabel="Minutos desde la quinta hora")
    ax.invert_yaxis()
    ax.legend(loc="lower center",bbox_to_anchor=(.5,1),ncols=4)
    save(fig,"episodio")

    tab = read("latency").pivot(index="shift", columns="latency", values="seconds")/3600
    fig, ax = plt.subplots(figsize=(9, 3.6), layout="constrained")
    x=tab.columns/60
    ax.plot(x,tab.T, color=blue,alpha=.16,lw=1)
    ax.plot(x,tab.mean(),"-o",color=clay,lw=2.6,label="Media de 32 turnos")
    ax.set(xlabel="Demora en decidir (min)",ylabel="Horas-camión candidatas",xticks=x)
    ax.legend()
    save(fig,"latencia")


def calibration():
    """
    Compara tasas de ruta, error de calibración y fidelidad fuera de muestra.
    """
    plan=read("plan").set_index("start")
    fig,ax=plt.subplots(figsize=(9,3.7),layout="constrained")
    ax.stackplot(np.r_[plan.index/3600,12],np.c_[plan.T,plan.iloc[-1]],step="post",
                 labels=plan.columns,colors=[clay,teal,blue,"#e0a465","#755586"])
    ax.set(xlabel="Hora transcurrida",ylabel="Flujo planificado (t/h)",xlim=(0,12))
    ax.legend(loc="lower center",bbox_to_anchor=(.5,1),ncols=3)
    save(fig,"tasas")

    grid=read("grid")
    fig,axes=plt.subplots(1,2,figsize=(9,3.8),layout="constrained")
    for (size, group),color in zip(grid.groupby("size"),[*palette,ink]):
        axes[0].semilogy(group.rate,group.error,"o-",color=color,label=f"{size} t")
    axes[0].set(xlabel="Tasa de vaciado (t/h)",ylabel="Error relativo cuadrático",xticks=grid.rate.unique())
    axes[0].legend(ncols=2)
    axes[0].set_title("Calibración")
    df=read("shifts").pivot(index="shift",columns="policy",values="movement")/1000
    axes[1].scatter(df.P0,df["Réplica"],s=21,color=blue)
    lim=[df[["P0","Réplica"]].min().min()-1,df[["P0","Réplica"]].max().max()+1]
    axes[1].plot(lim,lim,"--",color=ink)
    axes[1].set(xlabel="Referencia (kt)",ylabel="Réplica (kt)",xlim=lim,ylim=lim)
    axes[1].set_title("Validación por turno")
    save(fig,"calibracion")


def comparison():
    """
    Separa el contraste pareado, el cambio de mezcla y la recepción de mineral.
    """
    df=read("shifts")
    avg=df.groupby("policy").mean()
    names=["P1b","P2a","P2b","P3a","P3b","P3c"]
    pairs=read("paired").set_index("policy").loc[names]/1000
    fig,ax=plt.subplots(figsize=(9,4),layout="constrained")
    wide=df.pivot(index="shift",columns="policy",values="movement")
    for i,name in enumerate(names):
        values=(wide[name]-wide.P1)/1000
        ax.scatter(values,i+np.linspace(-.18,.18,len(values)),color=blue,s=13,alpha=.5)
    ax.errorbar(pairs["mean"],np.arange(len(names)),xerr=[pairs["mean"]-pairs.low,pairs.high-pairs["mean"]],
                fmt="o",lw=3,capsize=5,color=clay,label="Media e intervalo del 95%")
    ax.axvline(0,color=ink,lw=1)
    ax.set(yticks=range(len(names)),yticklabels=names,xlabel="Cambio de tonelaje cargado respecto de P1 (kt por turno)")
    ax.invert_yaxis()
    ax.legend(loc="lower right")
    save(fig,"pareadas")

    fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    ids=["P1","P2b","P3a","P3b","P3c"]
    left=np.zeros(len(ids))
    for name,color in zip(LOADERS,palette):
        v=avg.loc[ids,name]/1000
        axes[0].barh(ids,v,left=left,color=color,label=name)
        left+=v
    axes[0].legend(ncols=3,loc="lower center",bbox_to_anchor=(.5,1))
    axes[0].set_xlabel("Movimiento por turno (kt)")
    axes[0].invert_yaxis()
    for col,color,label in [("travel",blue,"Viajes"),("cycle",clay,"Ciclo completo")]:
        axes[1].plot(avg.loc[ids,col],ids,"o-",color=color,label=label)
    axes[1].legend(ncols=2,loc="lower center",bbox_to_anchor=(.5,1))
    axes[1].set_xlabel("Duración media (min)")
    axes[1].invert_yaxis()
    save(fig,"mezcla")

    f=read("frontier").groupby("weight").mean()
    fig,ax=plt.subplots(figsize=(9,3.7),layout="constrained")
    ax.plot(f.wait_crusher,f.feed/1000,"-",color=ink,zorder=1)
    points=ax.scatter(f.wait_crusher,f.feed/1000,c=f.movement/1000,cmap="viridis",
                      edgecolors=ink,s=95,zorder=2)
    for weight,row in f.iterrows():
        ax.annotate(f"w = {weight:g}",(row.wait_crusher,row.feed/1000),
                    xytext=(8,-13 if weight in (0,.1,.5) else 8),textcoords="offset points")
    ax.set(xlim=(3,18),ylim=(37.6,44.8),xlabel="Cola en planta (horas-camión por turno)",
           ylabel="Recepción en planta (kt)")
    fig.colorbar(points,ax=ax,label="Movimiento (kt)")
    save(fig,"frontera")


def robustness():
    """
    Descompone el cambio medio y muestra las repeticiones de los mismos turnos.
    """
    avg = read("shifts").groupby("policy").movement.mean() / 1000
    steps = ["P1", "P1b", "P2a", "P2b", "P3a", "P3b"]
    fig, axes = plt.subplots(2, 1, figsize=(9, 6.7), layout="constrained")
    heights = avg[steps].diff()[1:]
    bases = avg[steps].iloc[:-1].to_numpy()
    labels = [a+" → "+b for a,b in zip(steps, steps[1:])]
    axes[0].bar(labels, heights, bottom=bases, color=[teal if v>0 else clay for v in heights])
    for i,(level, size) in enumerate(zip(bases, heights)):
        axes[0].text(i, max(level,level+size)+.4, f"{size:+.2f}", ha="center")
        axes[0].hlines(level+size,i-.4,i+.6,colors=ink,lw=1)
    axes[0].set(ylim=(82,101),ylabel="Movimiento (kt)")
    axes[0].set_title("Cambio entre políticas consecutivas")
    seeds=read("seeds").pivot(index="shift",columns="seed",values="difference")/1000
    axes[1].vlines(seeds.index,seeds.min(axis=1),seeds.max(axis=1),color=ink)
    axes[1].scatter(seeds.index,seeds.mean(axis=1),color=clay,s=18)
    axes[1].set(xlabel="Turno",ylabel="Diferencia (kt)")
    axes[1].set_title("P3b respecto de P1 con cinco semillas")
    save(fig,"puente")


if __name__ == "__main__":
    baseline()
    calibration()
    comparison()
    robustness()
