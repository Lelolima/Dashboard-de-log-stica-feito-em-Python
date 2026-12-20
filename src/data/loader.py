"""
Módulo de carregamento de dados.

Responsável por carregar dados de múltiplas fontes:
- API externa
- Arquivos locais (JSON, CSV)
- Banco de dados
"""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

from src.config import settings
from src.styles_bi import STATUS_COLORS
from src.utils.cache_manager import cache
from src.utils.logger import get_logger

logger = get_logger(__name__)

REQUIRED_FIELDS = ("id", "city", "state", "hub_id", "status")
NUMERIC_FIELDS = ("latitude", "longitude", "weight", "value")
OPTIONAL_FIELDS = ("hub_name", *NUMERIC_FIELDS)
VALID_STATUSES = frozenset(STATUS_COLORS)


class DeliveryDataError(ValueError):
    """Dados de entrega inválidos; a mensagem não inclui valores de origem."""


class DataLoader:
    """
    Carregador de dados para o dashboard.

    Suporta múltiplas fontes e cache automático.

    Attributes:
        data_source: Fonte de dados (local, api, database)
        cache_enabled: Se cache está habilitado
    """

    def __init__(
        self,
        data_source: str | None = None,
        cache_enabled: bool = True,
    ):
        """
        Inicializa o DataLoader.

        Args:
            data_source: Fonte de dados (default: do settings)
            cache_enabled: Habilitar cache
        """
        self.data_source = data_source or settings.data_source
        self.cache_enabled = cache_enabled
        self._cache = cache  # Usa instância global diretamente
        self.using_sample_data = False

        logger.info(
            "DataLoader inicializado",
            data_source=self.data_source,
            cache_enabled=cache_enabled,
        )

    def load_deliveries(self) -> pd.DataFrame:
        """
        Carrega dados de entregas.

        Returns:
            DataFrame com dados de entregas

        Raises:
            FileNotFoundError: Se arquivo local não encontrado
            requests.RequestException: Se falha na API
        """
        self.using_sample_data = False
        logger.info("Carregando dados de entregas", source=self.data_source)

        if self.data_source == "local":
            return self._load_from_local()
        elif self.data_source == "api":
            return self._load_from_api()
        elif self.data_source == "sample":
            return self._load_sample_data()
        raise DeliveryDataError("Fonte não suportada; escolha local, api ou sample.")

    def _load_from_local(self) -> pd.DataFrame:
        """Carrega de arquivo JSON local."""
        data_dir = Path(__file__).parent / "data"
        files = [
            data_dir / "deliveries.json",
            data_dir / "entregas.json",
            Path.cwd() / "data" / "deliveries.json",
        ]

        for file_path in files:
            if file_path.exists():
                logger.info(f"Carregando arquivo local: {file_path}")
                try:
                    with open(file_path, encoding="utf-8") as f:
                        data = json.load(f)

                    return self._process_records(data)
                except (OSError, UnicodeError, json.JSONDecodeError):
                    raise DeliveryDataError(
                        "Não foi possível ler o JSON local de entregas."
                    ) from None

        logger.warning("Nenhum arquivo local encontrado, usando dados de exemplo")
        return self._load_sample_data()

    def _load_from_api(self) -> pd.DataFrame:
        """Carrega dados de API externa."""
        api_url = settings.data_api_url

        if not api_url:
            raise DeliveryDataError("Configure a URL da API de entregas.")

        try:
            response = requests.get(api_url, timeout=30)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException:
            # Não propagar URL, parâmetros, detalhes da resposta ou credenciais.
            raise DeliveryDataError("Não foi possível obter entregas da API.") from None
        return self._process_records(data)

    def _process_records(self, data: Any) -> pd.DataFrame:
        if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
            raise DeliveryDataError("A fonte deve retornar uma lista JSON de objetos.")
        frame = pd.DataFrame(data) if data else pd.DataFrame(columns=REQUIRED_FIELDS)
        return self._process_dataframe(frame)

    def _load_sample_data(self) -> pd.DataFrame:
        """
        Gera dados de exemplo para demonstração.

        Dícnica de logística urbana com hubs e entregas simuladas.
        """
        logger.info("Gerando dados de exemplo para demonstração")
        self.using_sample_data = True

        # Hubs de distribuição (baseado em cidades reais do Brasil)
        hubs = [
            {
                "id": "hub_sp_centro",
                "name": "São Paulo - Centro",
                "city": "São Paulo",
                "state": "SP",
                "lat": -23.5505,
                "lng": -46.6333,
            },
            {
                "id": "hub_sp_zsul",
                "name": "São Paulo - Zona Sul",
                "city": "São Paulo",
                "state": "SP",
                "lat": -23.7000,
                "lng": -46.6800,
            },
            {
                "id": "hub_rj_centro",
                "name": "Rio de Janeiro - Centro",
                "city": "Rio de Janeiro",
                "state": "RJ",
                "lat": -22.9068,
                "lng": -43.1729,
            },
            {
                "id": "hub_mg_centro",
                "name": "Belo Horizonte - Centro",
                "city": "Belo Horizonte",
                "state": "MG",
                "lat": -19.9167,
                "lng": -43.9345,
            },
        ]

        # Gerar entregas simuladas
        import random

        random.seed(42)  # Reprodutibilidade

        deliveries = []
        statuses = ["pending", "in_transit", "delivered", "delivered", "delivered", "cancelled"]

        for i in range(500):
            hub = random.choice(hubs)

            # Variação de coordenadas ao redor do hub
            lat_var = random.uniform(-0.1, 0.1)
            lng_var = random.uniform(-0.1, 0.1)

            delivery = {
                "id": f"ENT-{i+1:05d}",
                "name": f"Cliente {i+1}",
                "address": f"Rua {random.randint(1, 999)}, {random.choice(['Centro', 'Jardins', 'Vila', 'Bairro'])}",
                "latitude": hub["lat"] + lat_var,
                "longitude": hub["lng"] + lng_var,
                "city": hub["city"],
                "state": hub["state"],
                "status": random.choice(statuses),
                "hub_id": hub["id"],
                "hub_name": hub["name"],
                "weight": round(random.uniform(0.5, 50), 2),
                "value": round(random.uniform(10, 500), 2),
            }
            deliveries.append(delivery)

        df = pd.DataFrame(deliveries)
        logger.info("Dados de exemplo gerados", count=len(df))

        return self._process_dataframe(df)

    def _process_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Processa e limpa o DataFrame.

        Args:
            df: DataFrame bruto

        Returns:
            DataFrame processado
        """
        df = df.copy()
        df.columns = df.columns.str.lower().str.strip()
        if not df.columns.is_unique:
            raise DeliveryDataError("Há colunas duplicadas depois da normalização.")
        missing = [col for col in REQUIRED_FIELDS if col not in df.columns]
        if missing:
            raise DeliveryDataError(f"Colunas obrigatórias ausentes: {', '.join(missing)}.")

        # Apenas os campos utilizados pelo dashboard saem do carregador.
        # Campos adicionais, como nomes e endereços, não seguem ao navegador.
        df = df.reindex(columns=[*REQUIRED_FIELDS, *OPTIONAL_FIELDS]).copy()
        for col in REQUIRED_FIELDS:
            values = df[col]
            if values.isna().any() or (
                not values.map(
                    lambda v, field=col: isinstance(v, str) or (field == "id" and type(v) is int)
                )
                .astype(bool)
                .all()
            ):
                raise DeliveryDataError(f"Valor obrigatório inválido em {col}.")
            df[col] = values.astype("string").str.strip()
            if df[col].eq("").any():
                raise DeliveryDataError(f"Valor obrigatório vazio em {col}.")
        df["state"] = df["state"].str.upper()
        df["status"] = df["status"].str.lower()
        if not df["status"].isin(VALID_STATUSES).all():
            raise DeliveryDataError("Status de entrega inválido.")
        df["hub_name"] = df["hub_name"].where(df["hub_name"].map(lambda v: isinstance(v, str)))
        df["hub_name"] = df["hub_name"].astype("string").str.strip().replace("", pd.NA)
        df["hub_name"] = df["hub_name"].fillna(df["hub_id"])

        for col, lower, upper in (
            ("latitude", -90, 90),
            ("longitude", -180, 180),
            ("weight", 0, np.inf),
            ("value", 0, np.inf),
        ):
            raw = df[col]
            values = pd.to_numeric(raw, errors="coerce").astype(float)
            invalid = raw.notna() & (
                ~np.isfinite(values)
                | ~values.between(lower, upper)
                | raw.map(lambda v: isinstance(v, bool))
            )
            if invalid.any():
                raise DeliveryDataError(
                    f"Campo inválido: {col} ({int(invalid.sum())} registro(s))."
                )
            df[col] = values

        unique = df.drop_duplicates()
        if unique["id"].duplicated().any():
            raise DeliveryDataError("Há registros conflitantes com o mesmo ID de entrega.")
        logger.info("Dados processados", rows=len(unique), duplicates_removed=len(df) - len(unique))
        return unique.reset_index(drop=True)

    def load_hubs(self) -> pd.DataFrame:
        """
        Carrega dados de hubs.

        Returns:
            DataFrame com dados de hubs
        """
        logger.info("Carregando dados de hubs")

        # Dados padrão de hubs
        hubs_data = [
            {
                "id": "hub_sp_centro",
                "name": "São Paulo - Centro",
                "city": "São Paulo",
                "state": "SP",
                "lat": -23.5505,
                "lng": -46.6333,
                "capacity": 1000,
            },
            {
                "id": "hub_sp_zsul",
                "name": "São Paulo - Zona Sul",
                "city": "São Paulo",
                "state": "SP",
                "lat": -23.7000,
                "lng": -46.6800,
                "capacity": 800,
            },
            {
                "id": "hub_rj_centro",
                "name": "Rio de Janeiro - Centro",
                "city": "Rio de Janeiro",
                "state": "RJ",
                "lat": -22.9068,
                "lng": -43.1729,
                "capacity": 600,
            },
            {
                "id": "hub_mg_centro",
                "name": "Belo Horizonte - Centro",
                "city": "Belo Horizonte",
                "state": "MG",
                "lat": -19.9167,
                "lng": -43.9345,
                "capacity": 500,
            },
        ]

        return pd.DataFrame(hubs_data)

    def get_unique_values(self, df: pd.DataFrame, column: str) -> list[Any]:
        """
        Obtém valores únicos de uma coluna.

        Args:
            df: DataFrame
            column: Nome da coluna

        Returns:
            Lista de valores únicos
        """
        if column not in df.columns:
            return []
        return sorted(df[column].dropna().unique().tolist())


def load_data() -> pd.DataFrame:
    """
    Função utilitária para carregar dados.

    Returns:
        DataFrame com dados de entregas

    Example:
        >>> df = load_data()
    """
    loader = DataLoader()
    return loader.load_deliveries()
