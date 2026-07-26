from unittest.mock import AsyncMock

import pytest

from src.agent.tools.catalog_tool import fetch_insurance_catalog
from src.agent.tools.conversion_tool import log_user_conversion_status
from src.agent.tools.recommendation_tool import get_recommendation_triangulation


class TestCatalogTool:
    @pytest.mark.asyncio
    async def test_fetch_insurance_catalog_all(self, mock_api):
        mock_api.get_catalog.return_value = [
            {
                "id": "TEST-01",
                "nombre": "Seguro de Prueba",
                "categoria": "Test / Prueba",
                "aseguradora": "Aseguradora Test",
                "planes": [
                    {
                        "nombre_plan": "Plan Basico",
                        "precio_fijo": 100000,
                        "frecuencia_pago": "mensual",
                        "coberturas_y_limites": {
                            "cobertura_principal": "Cobertura completa de prueba",
                            "suma_asegurada_principal_cop": 5000000,
                            "coberturas_adicionales_incluidas": ["Adicional 1"]
                        },
                        "condiciones_contractuales": {"periodo_carencia": "30 dias", "deducible_aplicable": "10%", "exclusiones_especificas": ["Exclusion 1"]}
                    }
                ]
            }
        ]
        result = await fetch_insurance_catalog("prueba", mock_api)
        assert "Seguro de Prueba" in result
        assert "$100,000" in result


class TestConversionTool:
    @pytest.mark.asyncio
    async def test_log_conversion_bought(self, mock_pool, mock_api):
        mock_api.post_conversion.return_value = {"status": "ok"}
        result = await log_user_conversion_status(
            "user-1", "autos_basico", "bought", mock_pool, mock_api
        )
        assert "Excelente" in result
        assert "autos_basico" in result

    @pytest.mark.asyncio
    async def test_log_conversion_rejected(self, mock_pool, mock_api):
        mock_api.post_conversion.return_value = {"status": "ok"}
        result = await log_user_conversion_status(
            "user-1", "mascotas_basico", "rejected", mock_pool, mock_api
        )
        assert "no está interesado" in result


class TestRecommendationTool:
    @pytest.mark.asyncio
    async def test_get_recommendation_triangulation(self, mock_pool, mock_api):
        mock_api.get_recommendations.return_value = [
            {
                "insurance_id": "desempleo_proteccion",
                "score": 0.92,
                "reasoning": ["joven", "primer empleo"],
                "hook": "Red de seguridad por $35.000 COP/mes"
            }
        ]
        conn = AsyncMock()
        conn.fetchrow.return_value = {"profile": {"has_pets": True}}
        mock_pool.acquire.return_value.__aenter__.return_value = conn

        result = await get_recommendation_triangulation(
            "user-1", mock_pool, mock_api
        )
        assert "desempleo_proteccion" in result
        assert "score" in result
        assert "hook" in result
        assert "Hipótesis" in result

    @pytest.mark.asyncio
    async def test_get_recommendation_triangulation_empty(self, mock_pool, mock_api):
        mock_api.get_recommendations.return_value = []
        conn = AsyncMock()
        conn.fetchrow.return_value = {"profile": {}}
        mock_pool.acquire.return_value.__aenter__.return_value = conn

        result = await get_recommendation_triangulation(
            "user-2", mock_pool, mock_api
        )
        assert "No hay datos" in result
