import pytest

from src.mock_api.client import MockAPIClient


class TestMockAPIClient:
    @pytest.fixture
    def client(self):
        return MockAPIClient()

    @pytest.mark.asyncio
    async def test_get_catalog_all(self, client):
        catalog = await client.get_catalog()
        assert len(catalog) >= 6
        categories = {p["categoria"] for p in catalog}
        assert any("mascotas" in c.lower() for c in categories)
        assert any("automovil" in c.lower() or "movilidad" in c.lower() for c in categories)
        assert any("creditos" in c.lower() or "desempleo" in c.lower() for c in categories)
        assert any("hogar" in c.lower() for c in categories)
        assert any("vida" in c.lower() for c in categories)

    @pytest.mark.asyncio
    async def test_get_catalog_by_category(self, client):
        mascotas = await client.get_catalog("mascotas")
        assert len(mascotas) >= 1
        assert all("mascotas" in p["categoria"].lower() for p in mascotas)

    @pytest.mark.asyncio
    async def test_get_catalog_unknown_category(self, client):
        result = await client.get_catalog("inexistente")
        assert result == []

    @pytest.mark.asyncio
    async def test_match_conditions_exact(self, client):
        result = client._match_conditions(
            {"has_pets": True, "age": 22},
            {"has_pets": True, "age": 22}
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_match_conditions_fail(self, client):
        result = client._match_conditions(
            {"has_pets": True},
            {"has_pets": False}
        )
        assert result is False

    @pytest.mark.asyncio
    async def test_match_conditions_missing_key(self, client):
        result = client._match_conditions(
            {"has_car": True},
            {}
        )
        assert result is False

    @pytest.mark.asyncio
    async def test_match_conditions_range(self, client):
        result = client._match_conditions(
            {"age_lte": 25, "age_gte": 18},
            {"age_lte": 25, "age_gte": 18}
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_get_recommendations_with_pets(self, client):
        recs = await client.get_recommendations({"has_pets": True})
        assert 1 <= len(recs) <= 3
        insurance_ids = [r["insurance_id"] for r in recs]
        assert any("PET" in iid for iid in insurance_ids)
        for r in recs:
            assert "insurance_id" in r
            assert "score" in r
            assert "reasoning" in r
            assert "hook" in r

    @pytest.mark.asyncio
    async def test_get_recommendations_empty_profile_returns_default(self, client):
        recs = await client.get_recommendations({})
        assert 1 <= len(recs) <= 3

    @pytest.mark.asyncio
    async def test_get_recommendations_top_n(self, client):
        recs = await client.get_recommendations({"has_pets": True}, top_n=2)
        assert len(recs) <= 2

    @pytest.mark.asyncio
    async def test_get_recommendations_sorted_by_score(self, client):
        recs = await client.get_recommendations({"has_car": True, "age_gte": 26})
        if len(recs) >= 2:
            assert recs[0]["score"] >= recs[1]["score"]

    @pytest.mark.asyncio
    async def test_post_conversion(self, client):
        result = await client.post_conversion("user-1", "mascotas_basico", "bought")
        assert result["status"] == "ok"
        assert result["conversion_status"] == "bought"
        assert result["user_id"] == "user-1"
