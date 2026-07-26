from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agent.react_loop import run_agent_loop


class TestReActLoop:
    @pytest.mark.asyncio
    async def test_direct_response_no_tools(self, mock_pool, mock_llm, mock_api, sample_user_id):
        mock_response = MagicMock()
        mock_choice = MagicMock()
        mock_choice.message.content = "¡Hola! ¿En qué puedo ayudarle?"
        mock_choice.message.tool_calls = None
        mock_response.choices = [mock_choice]
        mock_llm.complete.return_value = mock_response

        conn = AsyncMock()
        conn.fetchrow.return_value = {"profile": {"age": 25}}
        conn.fetch.return_value = []
        mock_pool.acquire.return_value.__aenter__.return_value = conn

        with patch("src.agent.react_loop.ProfileService") as MockProfile:
            MockProfile.return_value.extract_and_update = AsyncMock(return_value={})
            result = await run_agent_loop(
                user_id=sample_user_id,
                pool=mock_pool,
                mock_api=mock_api,
                llm=mock_llm,
                user_message="Hola",
                profile_service=MockProfile.return_value,
            )

        assert "Hola" in result or "¿En qué" in result

    @pytest.mark.asyncio
    async def test_agent_uses_tools(self, mock_pool, mock_llm, mock_api, sample_user_id):
        call_count = [0]

        def make_response(*args, **kwargs):
            response = MagicMock()
            choice = MagicMock()
            if call_count[0] == 0:
                tool_call = MagicMock()
                tool_call.id = "call_1"
                tool_call.function.name = "fetch_insurance_catalog"
                tool_call.function.arguments = '{"query": "autos"}'
                choice.message.content = None
                choice.message.tool_calls = [tool_call]
            else:
                choice.message.content = "Estos son nuestros seguros de auto disponibles."
                choice.message.tool_calls = None
            call_count[0] += 1
            response.choices = [choice]
            return response

        mock_llm.complete = AsyncMock(side_effect=make_response)
        mock_api.get_catalog.return_value = [
            {"id": "CARRO-01", "nombre": "Seguro para Carro", "categoria": "Movilidad / Automovil",
             "aseguradora": "Aliada",
             "planes": [{"nombre_plan": "Plan Basico", "precio_fijo": 85000, "frecuencia_pago": "mensual",
                        "coberturas_y_limites": {"cobertura_principal": "Danos al vehiculo", "suma_asegurada_principal_cop": 85000000, "coberturas_adicionales_incluidas": []},
                        "condiciones_contractuales": {"periodo_carencia": "Sin carencia", "deducible_aplicable": "10%", "exclusiones_especificas": ["Alcohol"]}}]}
        ]

        conn = AsyncMock()
        conn.fetchrow.return_value = {"profile": {"has_car": True}}
        conn.fetch.return_value = []
        mock_pool.acquire.return_value.__aenter__.return_value = conn

        with patch("src.agent.react_loop.ProfileService") as MockProfile:
            MockProfile.return_value.extract_and_update = AsyncMock(return_value={})
            result = await run_agent_loop(
                user_id=sample_user_id,
                pool=mock_pool,
                mock_api=mock_api,
                llm=mock_llm,
                user_message="Quiero un seguro de auto",
                profile_service=MockProfile.return_value,
            )

        assert "seguro" in result.lower() or "auto" in result.lower()
        assert call_count[0] == 2

    @pytest.mark.asyncio
    async def test_max_turns_fallback(self, mock_pool, mock_llm, mock_api, sample_user_id):
        call_count = [0]

        def always_tool(*args, **kwargs):
            response = MagicMock()
            choice = MagicMock()
            tool_call = MagicMock()
            tool_call.id = f"call_{call_count[0]}"
            tool_call.function.name = "fetch_insurance_catalog"
            tool_call.function.arguments = '{"query": "autos"}'
            choice.message.content = None
            choice.message.tool_calls = [tool_call]
            call_count[0] += 1
            response.choices = [choice]
            return response

        mock_llm.complete = AsyncMock(side_effect=always_tool)

        conn = AsyncMock()
        conn.fetchrow.return_value = {"profile": {}}
        conn.fetch.return_value = []
        mock_pool.acquire.return_value.__aenter__.return_value = conn

        with patch("src.agent.react_loop.ProfileService") as MockProfile:
            MockProfile.return_value.extract_and_update = AsyncMock(return_value={})
            with patch("src.agent.react_loop.MAX_TURNS", 3):
                result = await run_agent_loop(
                    user_id=sample_user_id,
                    pool=mock_pool,
                    mock_api=mock_api,
                    llm=mock_llm,
                    user_message="Hola",
                    profile_service=MockProfile.return_value,
                )

        assert "Disculpe" in result or len(result) > 0
