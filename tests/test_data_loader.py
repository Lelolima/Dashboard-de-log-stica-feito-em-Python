"""
Testes do módulo DataLoader.
"""

import pandas as pd
import pytest

from src.data.loader import DataLoader, DeliveryDataError


class TestDataLoader:
    """Testes unitários para DataLoader."""

    @pytest.fixture
    def loader(self):
        """Fixture que cria DataLoader com dados locais."""
        return DataLoader(data_source="local", cache_enabled=False)

    def test_load_sample_data(self):
        """Testa carregamento de dados de exemplo."""
        loader = DataLoader(data_source="local", cache_enabled=False)
        df = loader.load_deliveries()

        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0
        assert "id" in df.columns
        assert "latitude" in df.columns
        assert "longitude" in df.columns
        assert "city" in df.columns
        assert "state" in df.columns
        assert "status" in df.columns

    def test_process_dataframe(self):
        """Testa processamento de DataFrame."""
        loader = DataLoader()

        # Criar dados brutos
        raw_data = pd.DataFrame(
            {
                "ID": ["ENT-001", "ENT-002", "ENT-001"],  # duplicata exata
                "Latitude": [-23.5505, None, -23.5505],
                "Longitude": [-46.6333, -43.1729, -46.6333],
                "Hub_ID": ["sp", "rj", "sp"],
                "City": ["São Paulo", "Rio de Janeiro", "São Paulo"],
                "State": ["SP", "RJ", "SP"],
                "Status": ["delivered", "pending", "delivered"],
            }
        )

        processed = loader._process_dataframe(raw_data)

        # Verificardeduplicação
        assert len(processed) == 2  # removal uma duplicata

        # Verificar tratamento de nulos
        assert processed["latitude"].isna().sum() == 1

        # Verificar colunas normalizadas
        assert "id" in processed.columns
        assert "latitude" in processed.columns

    def test_get_unique_values(self):
        """Testa obtenção de valores únicos."""
        loader = DataLoader()
        df = pd.DataFrame(
            {
                "city": ["SP", "RJ", "SP", "BH"],
                "state": ["SP", "RJ", "SP", "MG"],
            }
        )

        cities = loader.get_unique_values(df, "city")
        states = loader.get_unique_values(df, "state")

        assert cities == ["BH", "RJ", "SP"]
        assert states == ["MG", "RJ", "SP"]

    def test_get_unique_values_missing_column(self):
        """Testa coluna inexistente."""
        loader = DataLoader()
        df = pd.DataFrame({"city": ["SP", "RJ"]})

        result = loader.get_unique_values(df, "nonexistent")
        assert result == []

    def test_load_data_utility_function(self):
        """Testa função utilitária load_data()."""
        from src.data.loader import load_data

        df = load_data()

        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0


class TestDataLoaderIntegration:
    """Testes de integração para DataLoader."""

    def test_full_pipeline(self):
        """Testa pipeline completo: load → process → filter."""
        loader = DataLoader(data_source="local", cache_enabled=False)
        df = loader.load_deliveries()

        # Verificar estrutura
        assert len(df) >= 100  # dados de exemplo têm 500 entregas

        # Verificar statuses válidos
        valid_statuses = ["pending", "in_transit", "delivered", "cancelled"]
        assert all(s in valid_statuses for s in df["status"].unique())

        # Verificar coordenadas válidas
        assert df["latitude"].between(-90, 90).all()
        assert df["longitude"].between(-180, 180).all()


def test_flag_dados_de_exemplo():
    from src.data.loader import DataLoader

    loader = DataLoader(data_source="sample")
    assert loader.using_sample_data is False
    loader.load_deliveries()
    assert loader.using_sample_data is True


def _record(**kwargs):
    return {
        "id": "0007",
        "city": "Joinville",
        "state": "SC",
        "status": "DELIVERED",
        "hub_id": "sc",
        **kwargs,
    }


def test_preserva_zero_nao_confunde_com_ausencia_e_minimiza_colunas():
    loader = DataLoader()
    source = pd.DataFrame([_record(weight=0, email="fixture"), _record(id="0008", weight=None)])
    data = loader._process_dataframe(source)
    assert list(data["id"]) == ["0007", "0008"]
    assert list(data["status"]) == ["delivered", "delivered"]
    assert "email" not in data
    assert data["weight"].iloc[0] == 0
    assert pd.isna(data["weight"].iloc[1])
    assert data["latitude"].isna().all()


def test_contrato_invalido_nao_resolve_conflito_arbitrariamente():
    loader = DataLoader()
    with pytest.raises(DeliveryDataError, match="conflitantes"):
        loader._process_dataframe(pd.DataFrame([_record(weight=0), _record(weight=2)]))
    with pytest.raises(DeliveryDataError, match="city"):
        loader._process_dataframe(pd.DataFrame([{"id": "x"}]))
    with pytest.raises(DeliveryDataError, match="latitude"):
        loader._process_dataframe(pd.DataFrame([_record(latitude=91)]))
    with pytest.raises(DeliveryDataError, match="lista JSON"):
        loader._process_records({"errors": []})


def test_api_sem_url_e_falha_nao_usam_demo(monkeypatch):
    from src.config import settings

    monkeypatch.setattr(settings, "data_api_url", None)
    loader = DataLoader(data_source="api")
    with pytest.raises(DeliveryDataError, match="Configure"):
        loader.load_deliveries()
    assert not loader.using_sample_data


def test_fonte_vazia_e_valida_sem_trocar_por_amostra():
    empty = DataLoader()._process_records([])
    assert empty.empty
    assert {"id", "weight", "latitude"} <= set(empty.columns)
