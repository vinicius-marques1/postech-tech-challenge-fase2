"""Instâncias de benchmark do repositório base da FIAP e cenário de rotas médicas."""

from __future__ import annotations

from dataclasses import dataclass

from route_optimizer.fitness import calculate_route_distance
from route_optimizer.models import Coordinate, DeliveryPoint, RoutePoint

AVAILABLE_DATASETS = ("medical", "fiap5", "fiap10", "fiap12", "fiap15", "att48")


@dataclass(frozen=True)
class DatasetBundle:
    """Conjunto de dados pronto para otimização e visualização."""

    name: str
    points: list[RoutePoint]
    distance_metric: str
    fixed_start: bool
    reference_distance: float | None
    title: str

# Problemas padrão definidos em FIAP/genetic_algorithm_tsp (genetic_algorithm.py)
DEFAULT_PROBLEMS: dict[int, list[Coordinate]] = {
    5: [(733, 251), (706, 87), (546, 97), (562, 49), (576, 253)],
    10: [
        (470, 169),
        (602, 202),
        (754, 239),
        (476, 233),
        (468, 301),
        (522, 29),
        (597, 171),
        (487, 325),
        (746, 232),
        (558, 136),
    ],
    12: [
        (728, 67),
        (560, 160),
        (602, 312),
        (712, 148),
        (535, 340),
        (720, 354),
        (568, 300),
        (629, 260),
        (539, 46),
        (634, 343),
        (491, 135),
        (768, 161),
    ],
    15: [
        (512, 317),
        (741, 72),
        (552, 50),
        (772, 346),
        (637, 12),
        (589, 131),
        (732, 165),
        (605, 15),
        (730, 38),
        (576, 216),
        (589, 381),
        (711, 387),
        (563, 228),
        (494, 22),
        (787, 288),
    ],
}

# Benchmark clássico ATT48 (48 capitais dos EUA), fornecido em FIAP/genetic_algorithm_tsp
ATT48_LOCATIONS: list[Coordinate] = [
    (6734, 1453),
    (2233, 10),
    (5530, 1424),
    (401, 841),
    (3082, 1644),
    (7608, 4458),
    (7573, 3716),
    (7265, 1268),
    (6898, 1885),
    (1112, 2049),
    (5468, 2606),
    (5989, 2873),
    (4706, 2674),
    (4612, 2035),
    (6347, 2683),
    (6107, 669),
    (7611, 5184),
    (7462, 3590),
    (7732, 4723),
    (5900, 3561),
    (4483, 3369),
    (6101, 1110),
    (5199, 2182),
    (1633, 2809),
    (4307, 2322),
    (675, 1006),
    (7555, 4819),
    (7541, 3981),
    (3177, 756),
    (7352, 4506),
    (7545, 2801),
    (3245, 3305),
    (6426, 3173),
    (4608, 1198),
    (23, 2216),
    (7248, 3779),
    (7762, 4595),
    (7392, 2244),
    (3484, 2829),
    (6271, 2135),
    (4985, 140),
    (1916, 1569),
    (7280, 4899),
    (7509, 3239),
    (10, 2676),
    (6807, 2993),
    (5185, 3258),
    (3023, 1942),
]

# Ordem ótima conhecida para o ATT48 (índices 1-based, sem repetir o ponto inicial)
ATT48_OPTIMAL_ORDER: list[int] = [
    1,
    8,
    38,
    31,
    44,
    18,
    7,
    28,
    6,
    37,
    19,
    27,
    17,
    43,
    30,
    36,
    46,
    33,
    20,
    47,
    21,
    32,
    39,
    48,
    5,
    42,
    24,
    10,
    45,
    35,
    4,
    26,
    2,
    29,
    34,
    41,
    16,
    22,
    3,
    23,
    14,
    25,
    13,
    11,
    12,
    15,
    40,
    9,
]

# Amostra realista de pontos de entrega hospitalar na cidade de São Paulo (lat, lon)
# Índice 0 representa o depósito central (Hospital Universitário)
MEDICAL_ROUTES_SAMPLE: list[DeliveryPoint] = [
    DeliveryPoint("HU-00", "Hospital Universitário (Depósito Central)", -23.5665, -46.7406),
    DeliveryPoint("HCFM-01", "Hospital das Clínicas - Cerqueira César", -23.5576, -46.6694),
    DeliveryPoint("UBS-02", "UBS Butantã", -23.5718, -46.7082),
    DeliveryPoint("UPA-03", "UPA Lapa", -23.5226, -46.7042),
    DeliveryPoint("HSP-04", "Hospital São Paulo - Vila Clementino", -23.5979, -46.6435),
    DeliveryPoint("UBS-05", "UBS Sé - Centro", -23.5505, -46.6333),
    DeliveryPoint("UPA-06", "UPA Santana", -23.5015, -46.6251),
    DeliveryPoint("HMT-07", "Hospital Municipal Tatuapé", -23.5413, -46.5764),
    DeliveryPoint("UBS-08", "UBS Mooca", -23.5558, -46.5975),
    DeliveryPoint("UPA-09", "UPA Santo Amaro", -23.6528, -46.7077),
    DeliveryPoint("DOM-10", "Atendimento Domiciliar - Pinheiros", -23.5629, -46.6908),
    DeliveryPoint("DOM-11", "Atendimento Domiciliar - Moema", -23.6036, -46.6656),
]


def get_att48_optimal_route() -> list[Coordinate]:
    """Retorna a rota ótima conhecida do benchmark ATT48 como lista de coordenadas."""
    return [ATT48_LOCATIONS[idx - 1] for idx in ATT48_OPTIMAL_ORDER]


def load_dataset(name: str) -> DatasetBundle:
    """Carrega um dos datasets embutidos (``medical``, ``fiap5``..``fiap15``, ``att48``)."""
    if name == "medical":
        return DatasetBundle(
            name=name,
            points=list(MEDICAL_ROUTES_SAMPLE),
            distance_metric="haversine",
            fixed_start=True,
            reference_distance=None,
            title="Rotas Médicas (São Paulo) — Algoritmo Genético (TSP)",
        )
    if name == "att48":
        return DatasetBundle(
            name=name,
            points=list(ATT48_LOCATIONS),
            distance_metric="euclidean",
            fixed_start=False,
            reference_distance=calculate_route_distance(get_att48_optimal_route()),
            title="Benchmark ATT48 (FIAP) — Algoritmo Genético (TSP)",
        )
    if name.startswith("fiap"):
        suffix = name.removeprefix("fiap")
        if suffix.isdigit():
            size = int(suffix)
            if size in DEFAULT_PROBLEMS:
                return DatasetBundle(
                    name=name,
                    points=list(DEFAULT_PROBLEMS[size]),
                    distance_metric="euclidean",
                    fixed_start=False,
                    reference_distance=None,
                    title=f"Problema Padrão FIAP ({size} cidades) — Algoritmo Genético (TSP)",
                )
    raise ValueError(
        f"Dataset inválido: {name!r}. Opções válidas: {AVAILABLE_DATASETS}."
    )
