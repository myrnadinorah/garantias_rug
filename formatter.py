"""Arma el resumen de cada gravamen en el formato solicitado, combinando los
datos estructurados del JSON de Syntage con los campos narrativos extraídos
de la boleta (PDF)."""
from datetime import datetime

MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

MONEDAS = {
    "11_peso_mexicano": "MXN",
}


def _fmt_fecha(fecha_raw: str | None) -> str:
    if not fecha_raw:
        return "No disponible"
    try:
        dt = datetime.fromisoformat(fecha_raw.replace("Z", "+00:00"))
    except ValueError:
        return fecha_raw
    return f"{dt.day} de {MESES[dt.month - 1]} de {dt.year}"


def _fmt_monto(monto, moneda_code: str | None) -> str:
    if monto is None:
        return "No disponible"
    try:
        monto_fmt = f"${float(monto):,.2f}"
    except (TypeError, ValueError):
        monto_fmt = str(monto)
    moneda = MONEDAS.get(moneda_code, moneda_code or "")
    return f"{monto_fmt} {moneda}".strip()


def _fmt_tipo_garantia(tipo_code: str | None) -> str:
    if not tipo_code:
        return "No disponible"
    return tipo_code.replace("_", " ").capitalize()


def _fmt_lista(items: list[str]) -> str:
    items = [i for i in items if i]
    if not items:
        return "No especificados en la boleta"
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " y " + items[-1]


def format_gravamen(indice: int, garantia: dict, boleta_fields: dict) -> str:
    numero_garantia = garantia.get("numeroDeGarantia", "N/A")
    acreedor = garantia.get("acreedor", "No disponible")
    vigente = garantia.get("fechaDeCancelacion") is None
    estatus = "vigente" if vigente else "cancelada"

    deudores = boleta_fields.get("deudores") or []
    otorgantes = [o.get("nombre") for o in garantia.get("otorgantes", []) if o.get("nombre")]
    if not deudores:
        deudores = otorgantes
    deudores_txt = _fmt_lista(deudores)

    tipos_bien = garantia.get("tipoDeLosBienes") or []
    monto_txt = _fmt_monto(garantia.get("monto"), garantia.get("moneda"))

    lineas = [
        f"**Inscripción N.{indice}** — **{acreedor}** (Folio RUG {numero_garantia}) — "
        f"inscripción {estatus} que compromete a {deudores_txt} como deudores solidarios.",
        "",
        f"**Tipo de Garantía Mobiliaria:** {_fmt_tipo_garantia(garantia.get('tipoDeGarantia'))}.",
        "",
        f"**Fecha de celebración:** {_fmt_fecha(garantia.get('fechaDeCelebracionDelActoOContrato'))}.",
        "",
        f"**Fecha de inscripción:** {_fmt_fecha(garantia.get('fechaDeInscripcion'))}.",
        "",
        f"**Fecha de terminación:** {_fmt_fecha(garantia.get('fechaDeTerminacionDelActoOContrato'))}.",
    ]

    if boleta_fields.get("vigencia"):
        lineas += ["", f"**Vigencia:** {boleta_fields['vigencia']}."]

    lineas += [
        "",
        f"**Monto Máximo Garantizado:** {monto_txt}.",
        "",
        f"**Deudores solidarios:** {deudores_txt}.",
        "",
        f"**Tipo de bien(es):** {_fmt_lista(tipos_bien) if tipos_bien else 'No disponible'}.",
        "",
        f"**Bienes Afectados:** {garantia.get('descripcionDeLosBienes') or 'No disponible'}",
    ]

    acto = boleta_fields.get("acto_juridico")
    lineas += ["", f"**Acto que lo origina:** {acto if acto else 'No disponible en la boleta.'}"]

    terminos = boleta_fields.get("terminos_condiciones")
    lineas += [
        "",
        f"**Términos y condiciones:** {terminos if terminos else 'No disponible en la boleta.'}",
    ]

    return "\n".join(lineas)
