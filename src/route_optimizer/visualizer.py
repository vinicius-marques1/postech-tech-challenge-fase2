"""Visualizador interativo de rotas em Pygame (inspirado em FIAP/genetic_algorithm_tsp).

Oferece dois modos de visualização no mapa:
- ``mode="live"``: exibe em tempo real a evolução das gerações, as rotas candidatas
  sendo testadas e o gráfico de convergência atualizando ao vivo.
- ``mode="final"``: executa a otimização primeiro e abre a janela diretamente com
  a rota final otimizada, a curva completa de convergência e o comparativo com o
  baseline Vizinho Mais Próximo.
"""

from __future__ import annotations

import argparse
import math
from typing import Any, Sequence

from route_optimizer.benchmarks import (
    AVAILABLE_DATASETS,
    load_dataset,
)
from route_optimizer.fitness import (
    DistanceFn,
    calculate_route_distance,
    get_distance_function,
)
from route_optimizer.genetic_algorithm import (
    FitnessFn,
    GeneticAlgorithmTSP,
    RouteDecoder,
    RouteEvaluator,
    nearest_neighbor_route,
)
from route_optimizer.models import (
    DeliveryPoint,
    GAConfig,
    GAResult,
    GenerationSnapshot,
    RoutePoint,
    extract_coordinates,
)

VALID_VISUALIZER_MODES = ("live", "final")

# Paleta de cores (tema claro inspirado na interface do código-base da FIAP)
BG_COLOR = (244, 247, 251)
PANEL_BG = (255, 255, 255)
MAP_BG = (248, 250, 252)
BORDER_COLOR = (212, 221, 232)
GRID_COLOR = (232, 238, 245)
TEXT_PRIMARY = (24, 34, 48)
TEXT_SECONDARY = (94, 108, 128)
ACCENT_BLUE = (29, 78, 216)
CANDIDATE_GRAY = (160, 174, 192)
AVG_CURVE_COLOR = (148, 163, 184)
NODE_RED = (220, 38, 38)
DEPOT_GREEN = (16, 150, 92)
NN_ORANGE = (217, 119, 6)
OPTIMAL_GREEN = (22, 163, 74)
BADGE_LIVE_BG = (219, 234, 254)
BADGE_FINAL_BG = (220, 252, 231)
WHITE = (255, 255, 255)

# Paleta para múltiplos veículos quando ``route_decoder`` é fornecido
MULTI_ROUTE_COLORS = (
    ACCENT_BLUE,
    (147, 51, 234),   # roxo
    (13, 148, 136),   # teal
    (217, 119, 6),    # âmbar
    (219, 39, 119),   # rosa
    (79, 70, 229),    # índigo
)


def project_points_to_canvas(
    points: Sequence[RoutePoint],
    canvas_rect: tuple[int, int, int, int],
    *,
    metric: str = "euclidean",
    padding: int = 36,
) -> dict[RoutePoint, tuple[int, int]]:
    """Projeta coordenadas dos pontos para pixels dentro de ``canvas_rect``.

    Para ``metric="haversine"``, interpreta ``(lat, lon)`` com Norte para cima,
    Leste para a direita e correção de proporção por ``cos(lat_media)``.
    Para ``metric="euclidean"``, preserva a proporção ``(x, y)`` dentro da área útil.
    """
    if not points:
        return {}

    left, top, width, height = canvas_rect
    usable_w = max(1.0, float(width - 2 * padding))
    usable_h = max(1.0, float(height - 2 * padding))

    raw_coords = [extract_coordinates(point) for point in points]

    if metric == "haversine":
        mean_lat_rad = math.radians(
            sum(lat for lat, _ in raw_coords) / len(raw_coords)
        )
        lon_scale = max(0.1, math.cos(mean_lat_rad))
        # Eixo X = longitude (Oeste -> Leste); Eixo Y = -latitude (Norte para cima)
        planar = [(lon * lon_scale, -lat) for lat, lon in raw_coords]
    else:
        planar = [(x, y) for x, y in raw_coords]

    xs = [coord[0] for coord in planar]
    ys = [coord[1] for coord in planar]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    span_x = max_x - min_x
    span_y = max_y - min_y

    if span_x == 0.0 and span_y == 0.0:
        cx = int(round(left + width / 2.0))
        cy = int(round(top + height / 2.0))
        return {point: (cx, cy) for point in points}

    scale_x = usable_w / span_x if span_x > 0.0 else float("inf")
    scale_y = usable_h / span_y if span_y > 0.0 else float("inf")
    scale = min(scale_x, scale_y)

    projected_w = span_x * scale
    projected_h = span_y * scale
    offset_x = left + padding + (usable_w - projected_w) / 2.0
    offset_y = top + padding + (usable_h - projected_h) / 2.0

    mapping: dict[RoutePoint, tuple[int, int]] = {}
    for point, (px, py) in zip(points, planar):
        sx = int(round(offset_x + (px - min_x) * scale))
        sy = int(round(offset_y + (py - min_y) * scale))
        mapping[point] = (sx, sy)
    return mapping


def _format_distance(value: float, metric: str) -> str:
    unit = "km" if metric == "haversine" else "unid."
    if value >= 1000.0:
        return f"{value:,.1f} {unit}"
    return f"{value:.2f} {unit}"


def _point_label(point: RoutePoint, index: int) -> str:
    if isinstance(point, DeliveryPoint):
        return point.id
    return str(index + 1)


def _import_pygame() -> Any:
    try:
        import pygame
    except ImportError as exc:
        raise RuntimeError(
            "Pygame não está instalado. Execute 'uv sync' ou 'uv add pygame' para usar o visualizador."
        ) from exc
    return pygame


class RouteVisualizer:
    """Controlador da janela Pygame para visualização de rotas do Algoritmo Genético."""

    def __init__(
        self,
        points: Sequence[RoutePoint],
        config: GAConfig | None = None,
        *,
        mode: str = "live",
        title: str = "Otimizador de Rotas Médicas — Algoritmo Genético (TSP)",
        width: int = 1120,
        height: int = 640,
        fps: int = 20,
        distance_fn: DistanceFn | None = None,
        fitness_fn: FitnessFn[Any] | None = None,
        route_evaluator: RouteEvaluator[Any] | None = None,
        route_decoder: RouteDecoder[Any] | None = None,
        closed_loop: bool = True,
        reference_distance: float | None = None,
        reference_label: str = "Ótimo conhecido",
    ) -> None:
        if mode not in VALID_VISUALIZER_MODES:
            raise ValueError(
                f"mode inválido: {mode!r}. Opções válidas: {VALID_VISUALIZER_MODES}."
            )
        if fps < 1:
            raise ValueError("fps deve ser maior ou igual a 1.")

        self.points: list[RoutePoint] = list(points)
        self.config: GAConfig = config if config is not None else GAConfig()
        self.mode: str = mode
        self.title: str = title
        self.width: int = width
        self.height: int = height
        self.fps: int = fps
        self.distance_fn: DistanceFn = (
            distance_fn
            if distance_fn is not None
            else get_distance_function(self.config.distance_metric)
        )
        self.fitness_fn = fitness_fn
        self.route_evaluator = route_evaluator
        self.route_decoder = route_decoder
        self.closed_loop: bool = closed_loop
        self.reference_distance = reference_distance
        self.reference_label = reference_label

        # Layout da tela
        self.header_rect = (16, 12, self.width - 32, 48)
        self.chart_rect = (16, 72, 410, 274)
        self.stats_rect = (16, 358, 410, self.height - 406)
        self.map_rect = (442, 72, self.width - 458, self.height - 120)
        self.footer_rect = (16, self.height - 36, self.width - 32, 26)

        self.point_positions = project_points_to_canvas(
            self.points,
            self.map_rect,
            metric=self.config.distance_metric,
            padding=42,
        )
        self.point_indices = {point: idx for idx, point in enumerate(self.points)}
        self.nn_route = nearest_neighbor_route(
            self.points,
            distance_fn=self.distance_fn,
            start_index=0,
        )
        self.nn_distance = calculate_route_distance(
            self.nn_route,
            distance_fn=self.distance_fn,
            closed_loop=self.closed_loop,
        )

    def _create_solver(self) -> GeneticAlgorithmTSP[Any]:
        return GeneticAlgorithmTSP(
            self.points,
            config=self.config,
            distance_fn=self.distance_fn,
            fitness_fn=self.fitness_fn,
            route_evaluator=self.route_evaluator,
            route_decoder=self.route_decoder,
            closed_loop=self.closed_loop,
        )

    def run(self, *, max_frames: int | None = None) -> GAResult:
        """Abre a janela Pygame no modo escolhido e retorna o ``GAResult`` da execução."""
        pygame = _import_pygame()
        pygame.init()
        pygame.font.init()

        screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption(self.title)
        clock = pygame.time.Clock()

        fonts = {
            "title": pygame.font.SysFont("segoeui,arial", 20, bold=True),
            "subtitle": pygame.font.SysFont("segoeui,arial", 14, bold=True),
            "body": pygame.font.SysFont("segoeui,arial", 13),
            "small": pygame.font.SysFont("segoeui,arial", 11),
            "badge": pygame.font.SysFont("segoeui,arial", 12, bold=True),
        }

        solver = self._create_solver()
        evolution_iter = None
        current_snapshot: GenerationSnapshot
        paused = False
        show_nn = False

        if self.mode == "final":
            result = solver._run_headless()
            current_snapshot = GenerationSnapshot(
                generation=result.generations_run,
                best_route=result.best_route,
                candidate_route=result.best_route,
                best_distance=result.best_distance,
                avg_distance=result.avg_distance_history[-1],
                best_fitness=result.best_fitness,
                initial_best_distance=result.initial_best_distance,
                improvement_pct=result.improvement_pct,
                best_distance_history=result.best_distance_history,
                avg_distance_history=result.avg_distance_history,
                finished=True,
            )
        else:
            evolution_iter = solver.evolve()
            current_snapshot = next(evolution_iter)

        running = True
        frames_rendered = 0

        try:
            while running:
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        running = False
                    elif event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_q, pygame.K_ESCAPE):
                            running = False
                        elif event.key == pygame.K_n and self.route_evaluator is None:
                            show_nn = not show_nn
                        elif self.mode == "live":
                            if event.key == pygame.K_SPACE:
                                paused = not paused
                            elif event.key in (
                                pygame.K_PLUS,
                                pygame.K_EQUALS,
                                pygame.K_KP_PLUS,
                                pygame.K_UP,
                            ):
                                self.fps = min(120, self.fps + 5)
                            elif event.key in (
                                pygame.K_MINUS,
                                pygame.K_KP_MINUS,
                                pygame.K_DOWN,
                            ):
                                self.fps = max(1, self.fps - 5)
                            elif event.key == pygame.K_r:
                                solver = self._create_solver()
                                evolution_iter = solver.evolve()
                                current_snapshot = next(evolution_iter)
                                paused = False

                if not running:
                    break

                self.render_frame(
                    pygame,
                    screen,
                    fonts,
                    current_snapshot,
                    paused=paused,
                    show_nn=show_nn,
                )
                pygame.display.flip()
                frames_rendered += 1

                if max_frames is not None and frames_rendered >= max_frames:
                    running = False
                    break

                if (
                    self.mode == "live"
                    and not paused
                    and evolution_iter is not None
                    and not current_snapshot.finished
                ):
                    try:
                        current_snapshot = next(evolution_iter)
                    except StopIteration:
                        current_snapshot.finished = True

                clock.tick(self.fps if self.mode == "live" else 30)
        finally:
            pygame.quit()

        return GAResult(
            best_route=list(current_snapshot.best_route),
            best_distance=current_snapshot.best_distance,
            best_fitness=current_snapshot.best_fitness,
            initial_best_distance=current_snapshot.initial_best_distance,
            improvement_pct=current_snapshot.improvement_pct,
            generations_run=current_snapshot.generation,
            best_distance_history=list(current_snapshot.best_distance_history),
            avg_distance_history=list(current_snapshot.avg_distance_history),
        )

    def render_frame(
        self,
        pygame: Any,
        screen: Any,
        fonts: dict[str, Any],
        snapshot: GenerationSnapshot,
        *,
        paused: bool = False,
        show_nn: bool = False,
    ) -> None:
        """Desenha um quadro completo da interface (cabeçalho, gráfico, métricas e mapa)."""
        screen.fill(BG_COLOR)
        self._draw_header(pygame, screen, fonts, snapshot, paused=paused)
        self._draw_chart_panel(pygame, screen, fonts, snapshot)
        self._draw_stats_panel(pygame, screen, fonts, snapshot, show_nn=show_nn)
        self._draw_map_panel(pygame, screen, fonts, snapshot, show_nn=show_nn)
        self._draw_footer(pygame, screen, fonts, paused=paused, show_nn=show_nn)

    def _draw_panel_box(
        self, pygame: Any, screen: Any, rect: tuple[int, int, int, int], bg=PANEL_BG
    ) -> None:
        pygame.draw.rect(screen, bg, rect, border_radius=8)
        pygame.draw.rect(screen, BORDER_COLOR, rect, width=1, border_radius=8)

    def _draw_header(
        self,
        pygame: Any,
        screen: Any,
        fonts: dict[str, Any],
        snapshot: GenerationSnapshot,
        *,
        paused: bool,
    ) -> None:
        self._draw_panel_box(pygame, screen, self.header_rect)
        x, y, w, h = self.header_rect

        title_surf = fonts["title"].render(self.title, True, TEXT_PRIMARY)
        screen.blit(title_surf, (x + 16, y + (h - title_surf.get_height()) // 2))

        if self.mode == "final":
            badge_text = "MODO: RESULTADO FINAL"
            badge_bg = BADGE_FINAL_BG
            badge_fg = DEPOT_GREEN
        elif snapshot.finished:
            badge_text = "MODO: AO VIVO (CONCLUÍDO)"
            badge_bg = BADGE_FINAL_BG
            badge_fg = DEPOT_GREEN
        elif paused:
            badge_text = "MODO: AO VIVO (PAUSADO)"
            badge_bg = (254, 243, 199)
            badge_fg = NN_ORANGE
        else:
            badge_text = f"MODO: AO VIVO ({self.fps} FPS)"
            badge_bg = BADGE_LIVE_BG
            badge_fg = ACCENT_BLUE

        badge_surf = fonts["badge"].render(badge_text, True, badge_fg)
        badge_w = badge_surf.get_width() + 20
        badge_h = 26
        badge_rect = (x + w - badge_w - 14, y + (h - badge_h) // 2, badge_w, badge_h)
        pygame.draw.rect(screen, badge_bg, badge_rect, border_radius=13)
        screen.blit(
            badge_surf,
            (
                badge_rect[0] + 10,
                badge_rect[1] + (badge_h - badge_surf.get_height()) // 2,
            ),
        )

    def _draw_chart_panel(
        self,
        pygame: Any,
        screen: Any,
        fonts: dict[str, Any],
        snapshot: GenerationSnapshot,
    ) -> None:
        self._draw_panel_box(pygame, screen, self.chart_rect)
        x, y, w, h = self.chart_rect

        header = fonts["subtitle"].render("Curva de Convergência", True, TEXT_PRIMARY)
        screen.blit(header, (x + 14, y + 10))

        plot_left = x + 62
        plot_top = y + 38
        plot_w = w - 80
        plot_h = h - 76

        pygame.draw.rect(screen, MAP_BG, (plot_left, plot_top, plot_w, plot_h))
        pygame.draw.rect(
            screen, BORDER_COLOR, (plot_left, plot_top, plot_w, plot_h), width=1
        )

        best_hist = snapshot.best_distance_history
        avg_hist = snapshot.avg_distance_history
        if not best_hist:
            return

        all_values = [*best_hist, *avg_hist]
        if self.reference_distance is not None:
            all_values.append(self.reference_distance)

        min_val = min(all_values) * 0.96
        max_val = max(all_values) * 1.04
        if max_val <= min_val:
            max_val = min_val + 1.0

        # Grade horizontal e rótulos do eixo Y
        for step in range(5):
            ratio = step / 4.0
            gy = int(round(plot_top + ratio * plot_h))
            pygame.draw.line(
                screen, GRID_COLOR, (plot_left + 1, gy), (plot_left + plot_w - 1, gy), 1
            )
            val = max_val - ratio * (max_val - min_val)
            label_text = f"{val:,.0f}" if max_val >= 100 else f"{val:.1f}"
            lbl = fonts["small"].render(label_text, True, TEXT_SECONDARY)
            screen.blit(lbl, (plot_left - lbl.get_width() - 6, gy - 6))

        max_x_steps = max(1, len(best_hist) - 1, self.config.generations)

        def to_plot_xy(gen_idx: int, value: float) -> tuple[int, int]:
            px = plot_left + int(round((gen_idx / max_x_steps) * plot_w))
            py = plot_top + int(
                round((1.0 - (value - min_val) / (max_val - min_val)) * plot_h)
            )
            return (px, py)

        # Linha de referência opcional (ex.: ótimo do ATT48)
        if self.reference_distance is not None:
            _, ref_y = to_plot_xy(0, self.reference_distance)
            for seg_x in range(plot_left + 2, plot_left + plot_w - 6, 12):
                pygame.draw.line(
                    screen,
                    OPTIMAL_GREEN,
                    (seg_x, ref_y),
                    (min(seg_x + 6, plot_left + plot_w - 2), ref_y),
                    2,
                )

        # Curva média da população
        if len(avg_hist) >= 2:
            avg_pts = [to_plot_xy(i, v) for i, v in enumerate(avg_hist)]
            pygame.draw.lines(screen, AVG_CURVE_COLOR, False, avg_pts, 1)

        # Curva da melhor distância
        if len(best_hist) >= 2:
            best_pts = [to_plot_xy(i, v) for i, v in enumerate(best_hist)]
            pygame.draw.lines(screen, ACCENT_BLUE, False, best_pts, 2)
        else:
            pygame.draw.circle(screen, ACCENT_BLUE, to_plot_xy(0, best_hist[0]), 3)

        # Rótulo do eixo X e legenda
        x_lbl = fonts["small"].render(
            f"Geração (0 .. {max_x_steps})", True, TEXT_SECONDARY
        )
        screen.blit(
            x_lbl, (plot_left + (plot_w - x_lbl.get_width()) // 2, plot_top + plot_h + 6)
        )

        legend_y = y + h - 18
        pygame.draw.line(
            screen, ACCENT_BLUE, (plot_left, legend_y + 6), (plot_left + 16, legend_y + 6), 3
        )
        screen.blit(
            fonts["small"].render("Melhor", True, TEXT_PRIMARY),
            (plot_left + 20, legend_y),
        )
        pygame.draw.line(
            screen,
            AVG_CURVE_COLOR,
            (plot_left + 80, legend_y + 6),
            (plot_left + 96, legend_y + 6),
            2,
        )
        screen.blit(
            fonts["small"].render("Média pop.", True, TEXT_SECONDARY),
            (plot_left + 100, legend_y),
        )
        if self.reference_distance is not None:
            pygame.draw.line(
                screen,
                OPTIMAL_GREEN,
                (plot_left + 185, legend_y + 6),
                (plot_left + 201, legend_y + 6),
                2,
            )
            screen.blit(
                fonts["small"].render(self.reference_label, True, OPTIMAL_GREEN),
                (plot_left + 205, legend_y),
            )

    def _draw_stats_panel(
        self,
        pygame: Any,
        screen: Any,
        fonts: dict[str, Any],
        snapshot: GenerationSnapshot,
        *,
        show_nn: bool,
    ) -> None:
        self._draw_panel_box(pygame, screen, self.stats_rect)
        x, y, _, _ = self.stats_rect
        metric = self.config.distance_metric

        header = fonts["subtitle"].render("Métricas da Otimização", True, TEXT_PRIMARY)
        screen.blit(header, (x + 14, y + 10))

        rows = [
            ("Geração:", f"{snapshot.generation} / {self.config.generations}"),
            (
                "Melhor inicial (gen 0):",
                _format_distance(snapshot.initial_best_distance, metric),
            ),
            (
                "Melhor rota atual:",
                _format_distance(snapshot.best_distance, metric),
            ),
            (
                "Média da população:",
                _format_distance(snapshot.avg_distance, metric),
            ),
            ("Melhoria vs inicial:", f"{snapshot.improvement_pct:.1f}%"),
        ]
        if self.reference_distance is not None and self.reference_distance > 0.0:
            gap = (snapshot.best_distance / self.reference_distance - 1.0) * 100.0
            rows.append(
                (
                    f"{self.reference_label}:",
                    f"{_format_distance(self.reference_distance, metric)} (gap {gap:+.2f}%)",
                )
            )
        if self.route_evaluator is None:
            rows.append(
                (
                    "Baseline Vizinho +Próx.:",
                    _format_distance(self.nn_distance, metric)
                    + (" (visível)" if show_nn else ""),
                )
            )
        rows.extend(
            [
                (
                    "Operadores:",
                    f"{self.config.selection_method} | {self.config.crossover_method.upper()} | {self.config.mutation_method}",
                ),
                (
                    "População / Mutação:",
                    f"{self.config.population_size} ind. | {self.config.mutation_rate * 100:.0f}% | elitismo={self.config.elitism_size}",
                ),
            ]
        )

        cursor_y = y + 34
        for label, value in rows:
            lbl_surf = fonts["body"].render(label, True, TEXT_SECONDARY)
            val_color = (
                ACCENT_BLUE
                if "atual" in label
                else DEPOT_GREEN
                if "Melhoria" in label
                else TEXT_PRIMARY
            )
            val_surf = fonts["body"].render(value, True, val_color)
            screen.blit(lbl_surf, (x + 14, cursor_y))
            screen.blit(val_surf, (x + 178, cursor_y))
            cursor_y += 20

    def _draw_map_panel(
        self,
        pygame: Any,
        screen: Any,
        fonts: dict[str, Any],
        snapshot: GenerationSnapshot,
        *,
        show_nn: bool,
    ) -> None:
        self._draw_panel_box(pygame, screen, self.map_rect, bg=MAP_BG)
        x, y, w, h = self.map_rect

        # Grade suave de mapa
        for gx in range(x + 40, x + w, 50):
            pygame.draw.line(screen, GRID_COLOR, (gx, y + 34), (gx, y + h - 30), 1)
        for gy in range(y + 40, y + h - 30, 50):
            pygame.draw.line(screen, GRID_COLOR, (x + 8, gy), (x + w - 8, gy), 1)

        map_title = (
            "Mapa de Entregas Médicas (Norte ↑)"
            if self.config.distance_metric == "haversine"
            else f"Mapa de Rotas ({len(self.points)} pontos)"
        )
        screen.blit(
            fonts["subtitle"].render(map_title, True, TEXT_PRIMARY), (x + 14, y + 10)
        )

        # 1. Rota candidata sendo testada (modo live, como no tsp.py da FIAP)
        if (
            self.mode == "live"
            and not snapshot.finished
            and len(snapshot.candidate_route) >= 2
        ):
            candidate_subroutes = (
                self.route_decoder(snapshot.candidate_route)
                if self.route_decoder is not None
                else [list(snapshot.candidate_route)]
            )
            for cand_sub in candidate_subroutes:
                if len(cand_sub) >= 2:
                    cand_pts = [self.point_positions[p] for p in cand_sub]
                    pygame.draw.lines(
                        screen, CANDIDATE_GRAY, self.closed_loop, cand_pts, 1
                    )

        # 2. Comparação opcional com Vizinho Mais Próximo (tecla N)
        if show_nn and self.route_evaluator is None and len(self.nn_route) >= 2:
            nn_pts = [self.point_positions[p] for p in self.nn_route]
            pygame.draw.lines(screen, NN_ORANGE, self.closed_loop, nn_pts, 2)

        # 3. Melhor rota encontrada até o momento (1 rota ou múltiplas sub-rotas via route_decoder)
        decoded_routes: list[list[RoutePoint]] = (
            self.route_decoder(snapshot.best_route)
            if self.route_decoder is not None
            else [list(snapshot.best_route)]
        )
        for route_idx, sub_route in enumerate(decoded_routes):
            if len(sub_route) >= 2:
                route_color = MULTI_ROUTE_COLORS[route_idx % len(MULTI_ROUTE_COLORS)]
                pts = [self.point_positions[p] for p in sub_route]
                pygame.draw.lines(screen, route_color, self.closed_loop, pts, 3)

        # 4. Nós (depósito central em verde + demais paradas em vermelho)
        depot_point = self.points[0] if self.config.fixed_start and self.points else None
        show_labels = len(self.points) <= 20
        node_radius = 7 if len(self.points) <= 20 else 5

        for point in self.points:
            px, py = self.point_positions[point]
            is_depot = point == depot_point
            color = DEPOT_GREEN if is_depot else NODE_RED
            radius = node_radius + 3 if is_depot else node_radius

            pygame.draw.circle(screen, WHITE, (px, py), radius + 2)
            pygame.draw.circle(screen, color, (px, py), radius)

            if is_depot:
                # Cruz branca simbolizando hospital/depósito central
                pygame.draw.line(screen, WHITE, (px - 4, py), (px + 4, py), 2)
                pygame.draw.line(screen, WHITE, (px, py - 4), (px, py + 4), 2)

            if show_labels:
                label = _point_label(point, self.point_indices[point])
                lbl_surf = fonts["small"].render(label, True, TEXT_PRIMARY)
                screen.blit(lbl_surf, (px + radius + 4, py - 7))

        # Legenda no rodapé do mapa (com limite lateral para não vazar do painel)
        leg_y = y + h - 22
        cursor_x = x + 14
        max_legend_x = x + w - 12
        if len(decoded_routes) > 1:
            legend_items = [
                (
                    MULTI_ROUTE_COLORS[i % len(MULTI_ROUTE_COLORS)],
                    f"Veículo {i + 1}",
                )
                for i in range(min(len(decoded_routes), 3))
            ]
            if len(decoded_routes) > 3:
                legend_items.append(
                    (TEXT_SECONDARY, f"+{len(decoded_routes) - 3} veíc.")
                )
        else:
            legend_items = [(ACCENT_BLUE, "Melhor rota (GA)")]
        if self.mode == "live":
            legend_items.append((CANDIDATE_GRAY, "Candidata"))
        if show_nn and self.route_evaluator is None:
            legend_items.append((NN_ORANGE, "Vizinho +Próx."))
        if depot_point is not None:
            legend_items.append((DEPOT_GREEN, "Depósito"))
        legend_items.append((NODE_RED, "Paradas"))

        for color, text in legend_items:
            surf = fonts["small"].render(text, True, TEXT_SECONDARY)
            item_width = 18 + surf.get_width()
            if cursor_x + item_width > max_legend_x:
                break
            pygame.draw.circle(screen, color, (cursor_x + 5, leg_y + 6), 5)
            screen.blit(surf, (cursor_x + 14, leg_y))
            cursor_x += item_width + 10

    def _draw_footer(
        self,
        pygame: Any,
        screen: Any,
        fonts: dict[str, Any],
        *,
        paused: bool,
        show_nn: bool,
    ) -> None:
        x, y, _, _ = self.footer_rect
        nn_hint = ""
        if self.route_evaluator is None:
            nn_state = "ocultar" if show_nn else "mostrar"
            nn_hint = f"[N] {nn_state} Vizinho +Próximo   |   "
        if self.mode == "live":
            pause_label = "Continuar" if paused else "Pausar"
            controls = (
                f"Controles:  [ESPAÇO] {pause_label}   |   [+/- ou ↑/↓] Velocidade   |   "
                f"[R] Reiniciar   |   {nn_hint}[Q/ESC] Sair"
            )
        else:
            controls = f"Controles:  {nn_hint}[Q/ESC] Sair"
        screen.blit(fonts["small"].render(controls, True, TEXT_SECONDARY), (x + 4, y + 4))


def visualize_route_evolution(
    points: Sequence[RoutePoint],
    config: GAConfig | None = None,
    *,
    mode: str = "live",
    title: str = "Otimizador de Rotas Médicas — Algoritmo Genético (TSP)",
    width: int = 1120,
    height: int = 640,
    fps: int = 20,
    distance_fn: DistanceFn | None = None,
    fitness_fn: FitnessFn[Any] | None = None,
    route_evaluator: RouteEvaluator[Any] | None = None,
    route_decoder: RouteDecoder[Any] | None = None,
    closed_loop: bool = True,
    reference_distance: float | None = None,
    reference_label: str = "Ótimo conhecido",
    max_frames: int | None = None,
) -> GAResult:
    """Abre a visualização Pygame no modo ``"live"`` (ao vivo) ou ``"final"`` (resultado final)."""
    visualizer = RouteVisualizer(
        points,
        config=config,
        mode=mode,
        title=title,
        width=width,
        height=height,
        fps=fps,
        distance_fn=distance_fn,
        fitness_fn=fitness_fn,
        route_evaluator=route_evaluator,
        route_decoder=route_decoder,
        closed_loop=closed_loop,
        reference_distance=reference_distance,
        reference_label=reference_label,
    )
    return visualizer.run(max_frames=max_frames)


def visualize_live(
    points: Sequence[RoutePoint],
    config: GAConfig | None = None,
    **kwargs: Any,
) -> GAResult:
    """Atalho para abrir a visualização em tempo real enquanto o GA testa rotas."""
    return visualize_route_evolution(points, config=config, mode="live", **kwargs)


def visualize_final(
    points: Sequence[RoutePoint],
    config: GAConfig | None = None,
    **kwargs: Any,
) -> GAResult:
    """Atalho para executar a otimização e abrir a visualização do resultado final."""
    return visualize_route_evolution(points, config=config, mode="final", **kwargs)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Visualizador Pygame do Algoritmo Genético para Rotas Médicas (TSP)."
    )
    parser.add_argument(
        "--mode",
        choices=VALID_VISUALIZER_MODES,
        default="live",
        help="Modo de visualização: 'live' (acompanha geração a geração) ou 'final' (mostra resultado final).",
    )
    parser.add_argument(
        "--dataset",
        choices=AVAILABLE_DATASETS,
        default="medical",
        help="Conjunto de pontos para otimizar (padrão: medical).",
    )
    parser.add_argument("--population", type=int, default=120, help="Tamanho da população.")
    parser.add_argument("--generations", type=int, default=250, help="Número de gerações.")
    parser.add_argument("--mutation-rate", type=float, default=0.25, help="Taxa de mutação (0 a 1).")
    parser.add_argument(
        "--selection",
        choices=("tournament", "roulette", "top_k"),
        default="tournament",
        help="Método de seleção.",
    )
    parser.add_argument(
        "--crossover",
        choices=("ox", "pmx"),
        default="ox",
        help="Método de crossover.",
    )
    parser.add_argument(
        "--mutation",
        choices=("inversion", "swap", "adjacent_swap"),
        default="inversion",
        help="Método de mutação.",
    )
    parser.add_argument("--fps", type=int, default=20, help="Taxa de quadros por segundo no modo live.")
    parser.add_argument("--seed", type=int, default=42, help="Semente aleatória para reprodutibilidade.")
    return parser


def main(argv: Sequence[str] | None = None) -> GAResult:
    args = build_arg_parser().parse_args(argv)
    bundle = load_dataset(args.dataset)
    config = GAConfig(
        population_size=args.population,
        generations=args.generations,
        mutation_rate=args.mutation_rate,
        selection_method=args.selection,
        crossover_method=args.crossover,
        mutation_method=args.mutation,
        distance_metric=bundle.distance_metric,
        fixed_start=bundle.fixed_start,
        seed=args.seed,
    )
    return visualize_route_evolution(
        bundle.points,
        config=config,
        mode=args.mode,
        title=bundle.title,
        fps=args.fps,
        reference_distance=bundle.reference_distance,
    )


if __name__ == "__main__":
    main()
