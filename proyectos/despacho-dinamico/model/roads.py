"""
Red vial de la mina sintética: bancos, rampas, caminos de superficie y tiempos de acarreo.

El rajo se describe con contornos de banco irregulares alrededor de un centro común. Las rampas
siguen esos contornos por la pared del rajo y ganan cota de manera gradual. El tiempo de cada
segmento depende de su largo, de su pendiente y de si el camión circula cargado.
"""

import json
from heapq import heappop, heappush
from pathlib import Path

import numpy as np

# Definimos el centro del rajo, los semiejes de la cresta y las cotas extremas, en metros.
CENTER = np.array([950.0, 1100.0])
SEMI_AXES = np.array([850.0, 800.0])
CREST_Z, FLOOR_Z = 280.0, 80.0
FLOOR_FACTOR = 0.38
BENCH_HEIGHT = 15.0
MAX_GRADE = 0.10

# Definimos las velocidades en km/h según la pendiente en el sentido de la marcha.
GRADES = [-0.10, -0.05, 0.0, 0.05, 0.08, 0.10]
SPEED_KMH = {
    True: [20.0, 26.0, 32.0, 18.0, 12.5, 10.5],
    False: [25.0, 32.0, 40.0, 30.0, 22.0, 19.0],
}

# Cobramos un tiempo fijo de partida y llegada, y otro por cada viraje en una curva de retorno.
ENDPOINT_S = 30.0
SWITCHBACK_S = 15.0
SWITCHBACK = "Curva sur"


def wall_factor(z):
    """
    Calcula cuánto se contrae el contorno de la cresta a una cota dada.
    """
    return FLOOR_FACTOR + (1 - FLOOR_FACTOR) * (np.asarray(z) - FLOOR_Z) / (CREST_Z - FLOOR_Z)


def wall_point(angle_deg, z):
    """
    Ubica puntos sobre la pared del rajo.

    Parámetros:
    -----------
    angle_deg : Ángulo o arreglo de ángulos, en grados, medido desde el este hacia el norte.
    z : Cota o arreglo de cotas, en metros.

    Retorna:
    --------
    Arreglo de geometría (m, 3) con las coordenadas este, norte y cota.
    """
    angle = np.radians(np.atleast_1d(angle_deg).astype(float))
    z = np.broadcast_to(np.asarray(z, dtype=float), angle.shape)

    # Deformamos la elipse para representar las expansiones de cada fase.
    shape = 1 + 0.07 * np.cos(3 * angle + 0.6) + 0.04 * np.sin(5 * angle)
    scale = wall_factor(z) * shape
    xy = CENTER + scale[:, None] * SEMI_AXES * np.column_stack((np.cos(angle), np.sin(angle)))
    return np.column_stack((xy, z))


def wall_road(angle_start, angle_end, z_start, z_end, points=60):
    """
    Traza un camino que sigue la pared del rajo y cambia de cota en proporción a la distancia.
    """
    angle = np.linspace(angle_start, angle_end, points)

    # Iteramos porque la distancia recorrida depende de las cotas, y éstas de la distancia.
    fraction = np.linspace(0, 1, points)
    for _ in range(4):
        path = wall_point(angle, z_start + (z_end - z_start) * fraction)
        steps = np.hypot(*np.diff(path[:, :2], axis=0).T)
        fraction = np.r_[0, np.cumsum(steps)] / steps.sum()
    return wall_point(angle, z_start + (z_end - z_start) * fraction)


def surface_road(*waypoints):
    """
    Une puntos de superficie con tramos de pendiente uniforme.
    """
    parts = [
        np.linspace(start_i, end_i, 8)[:-1]
        for start_i, end_i in zip(waypoints[:-1], waypoints[1:])
    ]
    return np.vstack(parts + [np.asarray(waypoints[-1], dtype=float)[None, :]])


# Ubicamos las palas sobre bancos de la pared y las descargas fuera del rajo.
LOADERS = {
    "Ámbar": tuple(wall_point(128, 160)[0]),
    "Jade": tuple(wall_point(300, 95)[0]),
    "Ónix": tuple(wall_point(198, 130)[0]),
}
DUMPS = {"Planta": (2900, 1600, 280), "Acopio": (2050, 1950, 225), "Botadero": (2720, 280, 270)}

# Definimos los cruces de la red.
PORTAL = tuple(wall_point(0, CREST_Z)[0])
JUNCTION = (2150.0, 1150.0, 280.0)
RETURN_CURVE = tuple(wall_point(220, 150)[0])
NODES = {
    **LOADERS,
    **DUMPS,
    "Salida": PORTAL,
    "Cruce": JUNCTION,
    SWITCHBACK: RETURN_CURVE,
}

# Cada arco guarda los vértices del camino entre sus dos extremos.
EDGES = {
    # La rampa norte baja por la pared desde la salida hasta el banco de Ámbar.
    ("Salida", "Ámbar"): wall_road(0, 128, CREST_Z, 160),
    # La rampa sur baja en sentido contrario hasta la curva de retorno y sigue hacia Ónix.
    ("Salida", SWITCHBACK): wall_road(360, 220, CREST_Z, 150),
    (SWITCHBACK, "Ónix"): wall_road(220, 198, 150, 130, points=12),
    # Desde la curva de retorno, una rampa interior desciende hasta el banco de Jade.
    (SWITCHBACK, "Jade"): wall_road(220, 300, 150, 95),
    # Un camino de banco conecta las paredes norte y sur sin salir del rajo.
    ("Ámbar", SWITCHBACK): wall_road(128, 220, 160, 150),
    # Fuera del rajo, los caminos de superficie llegan a las tres descargas.
    ("Salida", "Cruce"): surface_road(PORTAL, JUNCTION),
    ("Cruce", "Planta"): surface_road(JUNCTION, (2500, 1300, 280), DUMPS["Planta"]),
    ("Cruce", "Acopio"): surface_road(JUNCTION, (2230, 1550, 250), DUMPS["Acopio"]),
    ("Cruce", "Botadero"): surface_road(JUNCTION, (2450, 750, 275), DUMPS["Botadero"]),
}


def segments(path):
    """
    Calcula el largo horizontal y la pendiente de cada segmento de un camino.
    """
    delta = np.diff(path, axis=0)
    length = np.hypot(delta[:, 0], delta[:, 1])
    return length, delta[:, 2] / length


def segment_seconds(path, loaded):
    """
    Calcula los segundos que toma cada segmento en el sentido en que están sus vértices.
    """
    length, grade = segments(path)
    speed_ms = np.interp(grade, GRADES, SPEED_KMH[loaded]) / 3.6
    return length / speed_ms


# Verificamos que ningún tramo supere la pendiente máxima de diseño.
for name_i, path_i in EDGES.items():
    steepest_i = np.abs(segments(path_i)[1]).max()
    if steepest_i > MAX_GRADE + 1e-6:
        raise ValueError(f"El tramo {name_i} tiene una pendiente de {steepest_i:.1%}")


def neighbors(node):
    """
    Entrega los arcos que salen de un nodo, orientados desde él.
    """
    for (start_i, end_i), path_i in EDGES.items():
        if start_i == node:
            yield end_i, path_i
        if end_i == node:
            yield start_i, path_i[::-1]


def route(origin, destination, loaded):
    """
    Busca el camino de menor tiempo entre dos nodos con el algoritmo de Dijkstra.

    Parámetros:
    -----------
    origin : Nombre del nodo de partida.
    destination : Nombre del nodo de llegada.
    loaded : Indica si el camión circula cargado.

    Retorna:
    --------
    seconds : Tiempo total del viaje, sin ruido ni factor de turno.
    nodes : Lista de nodos recorridos.
    path : Arreglo de geometría (m, 3) con los vértices del recorrido.
    """
    queue = [(0.0, 0, origin, [origin], np.array([NODES[origin]], dtype=float))]
    visited, counter = set(), 0
    while queue:
        seconds, _, node, nodes, path = heappop(queue)
        if node == destination:
            return seconds + ENDPOINT_S, nodes, path
        if node in visited:
            continue
        visited.add(node)
        for next_i, edge_i in neighbors(node):
            turn_i = SWITCHBACK_S if node == SWITCHBACK and len(nodes) > 1 else 0.0
            counter += 1
            heappush(queue, (
                seconds + segment_seconds(edge_i, loaded).sum() + turn_i,
                counter,
                next_i,
                nodes + [next_i],
                np.vstack((path, edge_i[1:])),
            ))
    raise ValueError(f"No existe un camino entre {origin} y {destination}")


def travel_seconds(origin, destination, loaded):
    """
    Entrega el tiempo nominal de conducción entre dos nodos.
    """
    return float(route(origin, destination, loaded)[0])


def export_app(target):
    """
    Escribe la geometría y los tiempos por segmento que utiliza la maqueta del navegador.
    """
    rounded = lambda array: np.round(array, 1).tolist()
    edges = []
    for (start_i, end_i), path_i in EDGES.items():
        edges.append({
            "from": start_i,
            "to": end_i,
            "points": rounded(path_i),
            # Guardamos los segundos de cada segmento en ambos sentidos, con y sin carga.
            "empty": rounded(segment_seconds(path_i, False)),
            "loaded": rounded(segment_seconds(path_i, True)),
            "emptyBack": rounded(segment_seconds(path_i[::-1], False)[::-1]),
            "loadedBack": rounded(segment_seconds(path_i[::-1], True)[::-1]),
        })

    # Dibujamos un contorno cada dos bancos.
    angles = np.linspace(0, 360, 145)
    benches = [
        rounded(wall_point(angles, z_i)[:, :2])
        for z_i in np.arange(FLOOR_Z, CREST_Z + 1, 2 * BENCH_HEIGHT)
    ]
    benches.append(rounded(wall_point(angles, CREST_Z)[:, :2]))
    payload = {
        "endpointSeconds": ENDPOINT_S,
        "switchbackSeconds": SWITCHBACK_S,
        "switchback": SWITCHBACK,
        "nodes": {name_i: rounded(np.array(xyz_i)) for name_i, xyz_i in NODES.items()},
        "edges": edges,
        "benches": benches,
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    target.write_text(
        "// Archivo generado por model/roads.py. No editar a mano.\n"
        f"const NETWORK={body};\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    export_app(Path(__file__).resolve().parent.parent / "app" / "network.js")
    for origin_i in [*LOADERS, *DUMPS]:
        for destination_j in [*LOADERS, *DUMPS]:
            if (origin_i in LOADERS) != (destination_j in LOADERS):
                loaded_i = origin_i in LOADERS
                seconds_i, nodes_i, path_i = route(origin_i, destination_j, loaded_i)
                length_i = segments(path_i)[0].sum()
                print(
                    f"{origin_i:>8} -> {destination_j:<8} {seconds_i:6.0f} s "
                    f"{length_i / 1000:5.2f} km {' > '.join(nodes_i)}"
                )
    for origin_i in LOADERS:
        for destination_j in LOADERS:
            if origin_i != destination_j:
                seconds_i, nodes_i, _ = route(origin_i, destination_j, False)
                print(f"{origin_i} -> {destination_j}: {seconds_i:.0f} s {' > '.join(nodes_i)}")
