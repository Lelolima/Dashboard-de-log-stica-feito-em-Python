"""
Processamento de dados para o dashboard.

Transforma dados brutos em métricas e aggregações para visualização.
"""

from typing import Any

import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)


def _soma_conhecida(values: pd.Series) -> float:
    """Não somar registros todos ausentes como zero."""
    return values.sum(min_count=1)


class DataProcessor:
    """
    Processador de dados para extração de métricas e filtragem.

    Example:
        >>> processor = DataProcessor(df)
        >>> metrics = processor.calcular_metricas()
    """

    def __init__(self, df: pd.DataFrame):
        """
        Inicializa o processador.

        Args:
            df: DataFrame com dados de entregas
        """
        self.df = df.copy()
        logger.info("DataProcessor inicializado", rows=len(self.df))

    def calcular_metricas(self) -> dict[str, Any]:
        """
        Calcula métricas principais do dashboard.

        Returns:
            Dicionário com métricas calculadas
        """
        total = len(self.df)

        if total == 0:
            return self._metricas_vazias()

        # Contar por status
        status_counts = (
            self.df["status"].value_counts().to_dict() if "status" in self.df.columns else {}
        )

        entregas_pendentes = status_counts.get("pending", 0)
        entregas_em_transito = status_counts.get("in_transit", 0)
        entregas_entregues = status_counts.get("delivered", 0)
        entregas_canceladas = status_counts.get("cancelled", 0)

        # Taxa de sucesso
        taxa_sucesso = (entregas_entregues / total * 100) if total > 0 else 0

        def medidas(col: str) -> tuple[float | None, float | None, int]:
            if col not in self.df:
                return None, None, 0
            conhecidos = self.df[col].dropna()
            if conhecidos.empty:
                return None, None, 0
            return (
                round(float(conhecidos.sum()), 2),
                round(float(conhecidos.mean()), 2),
                len(conhecidos),
            )

        peso_total, peso_medio, entregas_com_peso = medidas("weight")
        valor_total, valor_medio, entregas_com_valor = medidas("value")

        metricas = {
            "total_entregas": total,
            "entregas_pendentes": entregas_pendentes,
            "entregas_em_transito": entregas_em_transito,
            "entregas_entregues": entregas_entregues,
            "entregas_canceladas": entregas_canceladas,
            "entregas_devolvidas": status_counts.get("returned", 0),
            "taxa_sucesso": round(taxa_sucesso, 2),
            "peso_total": peso_total,
            "peso_medio": peso_medio,
            "valor_total": valor_total,
            "valor_medio": valor_medio,
            "entregas_com_peso": entregas_com_peso,
            "entregas_com_valor": entregas_com_valor,
        }

        logger.info("Métricas calculadas", total=total, taxa_sucesso=taxa_sucesso)
        return metricas

    def _metricas_vazias(self) -> dict[str, Any]:
        """Retorna métricas vazias para DataFrame vazio."""
        return {
            "total_entregas": 0,
            "entregas_pendentes": 0,
            "entregas_em_transito": 0,
            "entregas_entregues": 0,
            "entregas_canceladas": 0,
            "entregas_devolvidas": 0,
            "taxa_sucesso": 0.0,
            "peso_total": None,
            "peso_medio": None,
            "valor_total": None,
            "valor_medio": None,
            "entregas_com_peso": 0,
            "entregas_com_valor": 0,
        }

    def filtrar_por_regiao(
        self, estado: str | None = None, cidade: str | None = None
    ) -> "DataProcessor":
        """
        Filtra dados por região.

        Args:
            estado: UF do estado
            cidade: Nome da cidade

        Returns:
            Self para chaining
        """
        if estado:
            self.df = self.df[self.df["state"] == estado.upper()]
            logger.info(f"Filtrado por estado: {estado}", rows=len(self.df))

        if cidade:
            self.df = self.df[self.df["city"].str.lower() == cidade.lower()]
            logger.info(f"Filtrado por cidade: {cidade}", rows=len(self.df))

        return self

    def filtrar_por_status(self, statuses: list[str]) -> "DataProcessor":
        """
        Filtra dados por status.

        Args:
            statuses: Lista de statuses para filtrar

        Returns:
            Self para chaining
        """
        if "status" in self.df.columns:
            self.df = self.df[self.df["status"].isin(statuses)]
            logger.info(f"Filtrado por status: {statuses}", rows=len(self.df))

        return self

    def filtrar_por_hub(self, hub_ids: list[str]) -> "DataProcessor":
        """
        Filtra dados por hub.

        Args:
            hub_ids: Lista de IDs de hubs

        Returns:
            Self para chaining
        """
        if "hub_id" in self.df.columns:
            self.df = self.df[self.df["hub_id"].isin(hub_ids)]
            logger.info(f"Filtrado por hubs: {hub_ids}", rows=len(self.df))

        return self

    def agrupar_por_cidade(self) -> pd.DataFrame:
        """
        Agrega dados por cidade.

        Returns:
            DataFrame agrupado por cidade
        """
        if "city" not in self.df.columns:
            return pd.DataFrame()

        grouped = (
            self.df.groupby("city")
            .agg(
                {
                    "id": "count",
                    "weight": [_soma_conhecida, "mean"],
                    "value": [_soma_conhecida, "mean"],
                }
            )
            .reset_index()
        )

        grouped.columns = [
            "cidade",
            "total_entregas",
            "peso_total",
            "peso_medio",
            "valor_total",
            "valor_medio",
        ]
        grouped = grouped.sort_values("total_entregas", ascending=False)

        logger.info("Agrupamento por cidade realizado", cities=len(grouped))
        return grouped

    def agrupar_por_hub(self) -> pd.DataFrame:
        """
        Agrega dados por hub.

        Returns:
            DataFrame agrupado por hub
        """
        if "hub_id" not in self.df.columns:
            return pd.DataFrame()

        grouped = (
            self.df.groupby("hub_id")
            .agg(
                {
                    "id": "count",
                    "hub_name": "first",
                    "weight": _soma_conhecida,
                    "value": _soma_conhecida,
                }
            )
            .reset_index()
        )

        grouped.columns = ["hub_id", "hub_name", "total_entregas", "peso_total", "valor_total"]
        grouped = grouped.sort_values("total_entregas", ascending=False)

        logger.info("Agrupamento por hub realizado", hubs=len(grouped))
        return grouped

    def agrupar_por_status(self) -> pd.DataFrame:
        """
        Agrega dados por status.

        Returns:
            DataFrame agrupado por status
        """
        if "status" not in self.df.columns:
            return pd.DataFrame()

        grouped = (
            self.df.groupby("status")
            .agg(
                {
                    "id": "count",
                    "weight": _soma_conhecida,
                    "value": _soma_conhecida,
                }
            )
            .reset_index()
        )

        grouped.columns = ["status", "total_entregas", "peso_total", "valor_total"]
        grouped = grouped.sort_values("total_entregas", ascending=False)

        logger.info("Agrupamento por status realizado")
        return grouped

    def get_dados_mapa(self) -> pd.DataFrame:
        """
        Prepara dados para visualização no mapa.

        Returns:
            DataFrame com colunas necessárias para o mapa
        """
        required_cols = ["id", "latitude", "longitude", "city", "state", "status"]
        available_cols = [col for col in required_cols if col in self.df.columns]

        if "latitude" not in self.df.columns or "longitude" not in self.df.columns:
            logger.warning("Dados de latitude/longitude não encontrados")
            return pd.DataFrame()

        return self.df[available_cols].dropna(subset=["latitude", "longitude"]).copy()

    def get_unique_cities(self) -> list[str]:
        """Retorna lista de cidades únicas."""
        if "city" not in self.df.columns:
            return []
        return sorted(self.df["city"].dropna().unique().tolist())

    def get_unique_states(self) -> list[str]:
        """Retorna lista de estados únicos."""
        if "state" not in self.df.columns:
            return []
        return sorted(self.df["state"].dropna().unique().tolist())

    def get_unique_hubs(self) -> list[dict[str, str]]:
        """Retorna lista de hubs únicos com id e nome."""
        if "hub_id" not in self.df.columns:
            return []

        hubs = self.df[["hub_id", "hub_name"]].drop_duplicates(subset=["hub_id"])
        hubs = hubs.rename(columns={"hub_id": "id"})
        return hubs.to_dict("records")

    def get_unique_statuses(self) -> list[str]:
        """Retorna lista de statuses únicos."""
        if "status" not in self.df.columns:
            return []
        return sorted(self.df["status"].dropna().unique().tolist())
