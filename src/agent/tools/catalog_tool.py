async def fetch_insurance_catalog(query: str | None, mock_api) -> str:
    catalog = await mock_api.get_catalog(None)
    if not catalog:
        return "No se encontraron seguros en el catalogo."

    if query:
        q = query.lower()
        matching = [
            p for p in catalog
            if q in p["categoria"].lower() or q in p["nombre"].lower() or q in p["id"].lower()
        ]
        if not matching:
            return f"No se encontraron seguros que coincidan con '{query}'. Prueba con: moto, carro, hogar, mascotas, vida, salud, desempleo, viaje, soat, bicicleta, arrendamiento, accidentes, oncologico, exequial."
        products = matching[:3]
    else:
        return (
            "El catalogo es muy extenso. Para consultar productos especificos, usa el parametro query. "
            "Categorias disponibles: vida, moto, carro, hogar, mascotas, salud, desempleo, viaje, "
            "soat, bicicleta, arrendamiento, accidentes, oncologico, exequial, asistencias, credito."
        )

    lines = []
    for product in products:
        planes = product.get("planes", [])
        line = [f"**{product['nombre']}** (ID: {product['id']}) | {product['aseguradora']}"]
        for plan in planes[:2]:
            nombre = plan.get("nombre_plan", "")
            precio = plan["precio_fijo"]
            freq = plan.get("frecuencia_pago", "mensual")
            cobertura = plan.get("coberturas_y_limites", {}).get("cobertura_principal", "")
            exclusiones = plan.get("condiciones_contractuales", {}).get("exclusiones_especificas", [])
            price_str = f"${precio:,} COP" if freq != "pago_unico" else f"${precio:,} COP (unico)"
            ex = exclusiones[0] if exclusiones else "ninguna relevante"
            line.append(f"  {nombre} — {price_str}/{freq} — {cobertura} — NO cubre: {ex}")
        lines.append("\n".join(line))

    return "\n\n".join(lines)
