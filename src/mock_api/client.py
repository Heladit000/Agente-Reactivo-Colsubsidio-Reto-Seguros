import json
from pathlib import Path
from typing import Any


class MockAPIClient:
    def __init__(self) -> None:
        data_dir = Path(__file__).parent / "data"
        with open(data_dir / "catalog.json", encoding="utf-8") as f:
            raw = json.load(f)
            self._productos: list[dict[str, Any]] = raw.get("productos", [])
            self._productos_by_id: dict[str, dict[str, Any]] = {
                p["id"]: p for p in self._productos
            }
        with open(data_dir / "triangulation.json", encoding="utf-8") as f:
            self._rules: list[dict[str, Any]] = json.load(f)["rules"]

    async def get_catalog(self, category: str | None = None) -> list[dict[str, Any]]:
        if category is None:
            return self._productos
        return [p for p in self._productos if category.lower() in p.get("categoria", "").lower()]

    def _match_conditions(self, conditions: dict[str, Any], profile: dict[str, Any]) -> bool:
        for key, expected in conditions.items():
            if key not in profile:
                return False
            actual = profile[key]
            if isinstance(expected, dict):
                if "lte" in expected and actual > expected["lte"]:
                    return False
                if "gte" in expected and actual < expected["gte"]:
                    return False
                continue
            if actual != expected:
                return False
        return True

    def get_product_by_id(self, product_id: str) -> dict[str, Any] | None:
        return self._productos_by_id.get(product_id)

    def get_lowest_price(self, product_id: str) -> int:
        product = self._productos_by_id.get(product_id)
        if product and product.get("planes"):
            return min(p["precio_fijo"] for p in product["planes"])
        return 0

    async def get_recommendations(
        self, user_profile: dict[str, Any], top_n: int = 3
    ) -> list[dict[str, Any]]:
        matched_rules: list[dict[str, Any]] = []
        default_rule: dict[str, Any] | None = None
        for rule in self._rules:
            if not rule["conditions"]:
                default_rule = rule
                continue
            if self._match_conditions(rule["conditions"], user_profile):
                matched_rules.append(rule)

        source = matched_rules if matched_rules else ([default_rule] if default_rule else [])
        source.sort(key=lambda r: r["rank"])

        scored: dict[str, dict[str, Any]] = {}
        for rule in source:
            for rec in rule["recommendations"]:
                rid = rec["insurance_id"]
                if rid not in scored or rec["score"] > scored[rid]["score"]:
                    scored[rid] = rec

        merged = sorted(scored.values(), key=lambda r: r["score"], reverse=True)
        return merged[:top_n]

    async def post_conversion(
        self, user_id: str, insurance_id: str, status: str
    ) -> dict[str, Any]:
        return {
            "status": "ok",
            "user_id": user_id,
            "insurance_id": insurance_id,
            "conversion_status": status,
            "message": f"Conversion registered: {status}",
        }
