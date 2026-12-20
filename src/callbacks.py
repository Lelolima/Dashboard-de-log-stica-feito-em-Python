"""
Callbacks do Dashboard.

Todos os callbacks para interatividade do dashboard.
"""

from io import StringIO
from typing import Any

import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, State, callback, dcc, html

from src.components.metrics_cards import render_metrics_cards
from src.config import settings
from src.data.loader import DataLoader
from src.data.processor import DataProcessor
from src.utils.logger import get_logger
from src.visualizations import (
    create_bar_chart,
    create_map_chart,
    create_pie_chart,
)

logger = get_logger(__name__)


# ============================================
# Callbacks do Header
# ============================================


@callback(
    Output("body", "data-bs-theme"),
    Input("btn-toggle-theme", "n_clicks"),
    State("body", "data-bs-theme"),
    prevent_initial_call=True,
)
def toggle_theme(n_clicks: int | None, current_theme: str) -> str:
    """Alterna entre tema claro e escuro."""
    return "dark" if current_theme == "light" else "light"


@callback(
    Output("theme-icon", "className"),
    Input("btn-toggle-theme", "n_clicks"),
    State("body", "data-bs-theme"),
    prevent_initial_call=True,
)
def update_theme_icon(n_clicks: int | None, current_theme: str) -> str:
    """Atualiza o ícone do botão de tema."""
    # O tema ainda não mudou quando este callback é executado
    # Então mostramos o ícone oposto ao atual
    if current_theme == "dark":
        return "bi bi-sun-fill"  # Já está escuro, mostra sol
    return "bi bi-moon-stars-fill"  # Já está claro, mostra lua


@callback(
    Output("download-data", "data"),
    Input("btn-download", "n_clicks"),
    State("store-data", "data"),
    prevent_initial_call=True,
)
def download_data(
    n_clicks: int | None,
    store_data: dict[str, Any] | None,
):
    """Gera arquivo CSV para download."""
    if not store_data or "df_json" not in store_data:
        return None

    df = pd.read_json(StringIO(store_data["df_json"]), dtype={"id": "string", "hub_id": "string"})
    csv_bytes = df.to_csv(index=False).encode("utf-8")

    return dcc.send_bytes(csv_bytes, filename="dashboard_export.csv")


# ============================================
# Callbacks Principais de Atualização (em tempo real)
# ============================================


@callback(
    [
        Output("map-chart", "figure"),
        Output("bar-chart-city", "figure"),
        Output("bar-chart-status", "figure"),
        Output("pie-chart-status", "figure"),
        Output("hub-capacity-chart", "figure"),
        Output("metrics-container", "children"),
    ],
    [
        Input("filter-state", "value"),
        Input("filter-city", "value"),
        Input("filter-hub", "value"),
        Input("filter-status", "value"),
    ],
    State("store-data", "data"),
)
def update_dashboard(
    states: list[str] | None = None,
    cities: list[str] | None = None,
    hubs: list[str] | None = None,
    statuses: list[str] | None = None,
    store_data: dict[str, Any] | None = None,
) -> tuple[go.Figure, go.Figure, go.Figure, go.Figure, go.Figure, html.Div]:
    """
    Atualiza todos os gráficos e métricas do dashboard em tempo real.

    Executa automaticamente quando qualquer filtro é alterado.
    """
    # Carregar dados
    if store_data and "df_json" in store_data:
        df = pd.read_json(
            StringIO(store_data["df_json"]), dtype={"id": "string", "hub_id": "string"}
        )
    else:
        loader = DataLoader()
        df = loader.load_deliveries()

    # Aplicar filtros
    processor = DataProcessor(df)

    # Filtrar por estado/cidade: considera TODOS os valores marcados no checklist
    # (antes só o primeiro item era usado, escondendo os demais estados/cidades).
    if states and states != ["Todos"] and "state" in df.columns:
        processor = DataProcessor(processor.df[processor.df["state"].isin(states)])

    if cities and "city" in df.columns:
        processor = DataProcessor(processor.df[processor.df["city"].isin(cities)])

    # Filtrar por hub (se selecionado)
    if hubs and len(hubs) > 0:
        df_filtered = processor.filtrar_por_hub(hubs).df
        processor = DataProcessor(df_filtered)

    # Filtrar por status (se selecionado)
    if statuses and len(statuses) > 0:
        df_filtered = processor.filtrar_por_status(statuses).df
        processor = DataProcessor(df_filtered)

    df_filtered = processor.df

    # Calcular métricas
    metrics = processor.calcular_metricas()

    # Criar visualizações
    map_fig = create_map_chart(processor.get_dados_mapa(), use_tiles=settings.map_tiles)
    bar_city_fig = create_bar_chart(df_filtered, group_by="city", height=350)
    bar_status_fig = create_bar_chart(df_filtered, group_by="status", height=350)
    pie_status_fig = create_pie_chart(df_filtered, group_by="status", height=350)

    # Gráfico de hubs
    if len(df_filtered) > 0 and "hub_id" in df_filtered.columns:
        hub_capacity_fig = create_bar_chart(
            df_filtered, group_by="hub_id", metric="total", height=350
        )
    else:
        hub_capacity_fig = go.Figure()

    # Renderizar cards de métrica
    metrics_cards = render_metrics_cards(metrics)

    logger.info(
        "Dashboard atualizado",
        rows_before=len(df),
        rows_after=len(df_filtered),
        filters={"states": states, "cities": cities, "hubs": hubs, "statuses": statuses},
    )

    return map_fig, bar_city_fig, bar_status_fig, pie_status_fig, hub_capacity_fig, metrics_cards


# ============================================
# Callback para Resetar Filtros
# ============================================


@callback(
    [
        Output("filter-state", "value"),
        Output("filter-city", "value"),
        Output("filter-hub", "value"),
        Output("filter-status", "value"),
    ],
    Input("btn-clear-filters", "n_clicks"),
    State("store-options", "data"),
    prevent_initial_call=True,
)
def clear_filters(
    n_clicks: int | None,
    store_options: dict[str, Any] | None,
) -> tuple[list[str], list[str], list[str], list[str]]:
    """Reseta todos os filtros para valores padrão."""
    if not store_options:
        return [], [], [], []

    # Reseta para selecionar todos os valores
    return (
        store_options.get("states", []),
        store_options.get("cities", []),
        store_options.get("hubs", []),
        store_options.get("statuses", []),
    )


# ============================================
# Callback para Feedback Visual dos Botões
# ============================================


@callback(
    Output("btn-clear-filters", "color"),
    Input("btn-clear-filters", "n_clicks"),
    prevent_initial_call=True,
)
def clear_feedback(n_clicks: int | None) -> str:
    """Feedback visual ao limpar filtros."""
    return "success"
