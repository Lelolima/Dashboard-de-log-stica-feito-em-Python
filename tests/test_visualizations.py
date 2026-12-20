"""
Testes do módulo de Visualizações.
"""

import pandas as pd
import plotly.graph_objects as go
import pytest

from src.visualizations import (
    _create_empty_chart,
    create_bar_chart,
    create_heatmap,
    create_map_chart,
    create_pie_chart,
)


class TestCreateMapChart:
    """Testes para create_map_chart."""

    @pytest.fixture
    def sample_df(self):
        """Fixture com dados de exemplo."""
        return pd.DataFrame(
            {
                "id": ["ENT-001", "ENT-002"],
                "latitude": [-23.5505, -22.9068],
                "longitude": [-46.6333, -43.1729],
                "city": ["São Paulo", "Rio de Janeiro"],
                "state": ["SP", "RJ"],
                "status": ["delivered", "pending"],
            }
        )

    def test_create_map_with_data(self, sample_df):
        """Testa criação de mapa com dados."""
        fig = create_map_chart(sample_df)

        assert isinstance(fig, go.Figure)
        assert len(fig.data) > 0

    def test_create_map_empty(self):
        """Testa criação de mapa vazio."""
        empty_df = pd.DataFrame()
        fig = create_map_chart(empty_df)

        assert isinstance(fig, go.Figure)
        # Deve ter annotation de "nenhum dado"

    def test_create_map_missing_columns(self):
        """Testa mapa sem colunas necessárias."""
        df = pd.DataFrame({"city": ["SP"], "status": ["delivered"]})
        fig = create_map_chart(df)

        assert isinstance(fig, go.Figure)
        # Deve retornar mapa vazio


class TestCreateBarChart:
    """Testes para create_bar_chart."""

    @pytest.fixture
    def sample_df(self):
        """Fixture com dados."""
        return pd.DataFrame(
            {
                "city": ["SP", "SP", "RJ", "BH", "SP"],
                "status": ["delivered", "pending", "delivered", "pending", "delivered"],
                "weight": [10, 5, 8, 12, 7],
            }
        )

    def test_bar_chart_by_city(self, sample_df):
        """Testa gráfico de barras por cidade."""
        fig = create_bar_chart(sample_df, group_by="city")

        assert isinstance(fig, go.Figure)

    def test_bar_chart_by_status(self, sample_df):
        """Testa gráfico de barras por status."""
        fig = create_bar_chart(sample_df, group_by="status")

        assert isinstance(fig, go.Figure)

    def test_bar_chart_empty(self):
        """Testa gráfico vazio."""
        fig = create_bar_chart(pd.DataFrame(), group_by="city")
        assert isinstance(fig, go.Figure)


class TestCreatePieChart:
    """Testes para create_pie_chart."""

    @pytest.fixture
    def sample_df(self):
        return pd.DataFrame(
            {
                "status": ["delivered", "pending", "delivered", "cancelled"],
            }
        )

    def test_pie_chart_with_data(self, sample_df):
        """Testa gráfico de pizza com dados."""
        fig = create_pie_chart(sample_df, group_by="status")

        assert isinstance(fig, go.Figure)
        assert len(fig.data) > 0


class TestCreateHeatmap:
    """Testes para create_heatmap."""

    @pytest.fixture
    def sample_df(self):
        return pd.DataFrame(
            {
                "latitude": [-23.5505, -23.5600, -23.5700],
                "longitude": [-46.6333, -46.6400, -46.6500],
            }
        )

    def test_heatmap_with_data(self, sample_df):
        """Testa heatmap com dados."""
        fig = create_heatmap(sample_df)
        assert isinstance(fig, go.Figure)


class TestEmptyChart:
    """Testes para gráfico vazio."""

    def test_create_empty_chart(self):
        """Testa criação de chart vazio."""
        fig = _create_empty_chart("Teste", height=300)

        assert isinstance(fig, go.Figure)
        assert fig.layout.height == 300


class TestBarChartHover:
    """Regressão: hover template quebrado (f-string com nome indefinido `text`)."""

    @pytest.fixture
    def sample_df(self):
        return pd.DataFrame({"city": ["São Paulo", "Rio", "São Paulo"]})

    def test_bar_chart_horizontal(self, sample_df):
        fig = create_bar_chart(sample_df, group_by="city", orientation="h")
        assert isinstance(fig, go.Figure)
        assert "Quantidade: %{x:,}" in fig.data[0].hovertemplate

    def test_bar_chart_vertical_hover_tem_valor(self, sample_df):
        fig = create_bar_chart(sample_df, group_by="city")
        assert "Quantidade: %{y:,}" in fig.data[0].hovertemplate


def test_devolvida_tem_legenda_e_cor_proprias():
    from src.components.sidebar import render_sidebar
    from src.styles_bi import STATUS_COLORS

    row = pd.DataFrame(
        {
            "latitude": [0.0],
            "longitude": [0.0],
            "id": ["001"],
            "city": ["Joinville"],
            "state": ["SC"],
            "status": ["returned"],
        }
    )
    mapa = create_map_chart(row)
    assert "Devolvida" in mapa.data[0].name
    assert mapa.data[0].customdata[0][2] == "Devolvida"
    assert mapa.data[0].marker.color == STATUS_COLORS["returned"]["bg"]
    mapa_alternativo = create_map_chart(row, use_tiles=True)
    assert mapa_alternativo.data[0].name == "Devolvida"
    assert mapa_alternativo.data[0].marker.color == STATUS_COLORS["returned"]["bg"]
    pizza = create_pie_chart(row)
    assert "Devolvida" in pizza.data[0].labels[0]
    assert pizza.data[0].marker.colors[0] == STATUS_COLORS["returned"]["bg"]
    checklist = render_sidebar(statuses=["returned"]).children[1].children[7]
    assert checklist.value == ["returned"]
    assert checklist.options[0]["value"] == "returned"
