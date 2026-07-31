"""Regla de selección de boletas: últimas 5 si hay movimientos en el año en
curso, o últimas 2 con movimientos si no los hay."""
from datetime import datetime, timezone


def _parse_fecha(fecha_raw: str | None) -> datetime | None:
    if not fecha_raw:
        return None
    try:
        return datetime.fromisoformat(fecha_raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def flatten_operaciones(garantias: list[dict]) -> list[dict]:
    """Une todas las operaciones (boletas) de todas las garantías en una sola
    lista, cada una con referencia a su garantía padre."""
    rows = []
    for garantia in garantias:
        for operacion in garantia.get("operaciones", []):
            fecha = _parse_fecha(operacion.get("fecha"))
            if fecha is None or not operacion.get("file"):
                continue
            rows.append({"garantia": garantia, "operacion": operacion, "fecha": fecha})
    return rows


def select_boletas(garantias: list[dict], current_year: int | None = None) -> list[dict]:
    current_year = current_year or datetime.now(timezone.utc).year

    rows = flatten_operaciones(garantias)
    rows.sort(key=lambda r: r["fecha"], reverse=True)

    hay_movimientos_ano_actual = any(r["fecha"].year == current_year for r in rows)
    limite = 5 if hay_movimientos_ano_actual else 2

    return rows[:limite]
