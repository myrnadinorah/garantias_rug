"""Usa la API de Groq (capa gratuita) para redactar, a partir de los
datos ya extraídos (JSON de Syntage + campos parseados de la boleta), un
resumen ejecutivo del prospecto y un resumen pulido por cada gravamen."""
import json
import re

from groq import Groq

MODEL_NAME = "llama-3.3-70b-versatile"

# El free tier de Groq limita a 12,000 tokens/minuto. Algunas boletas (sobre
# todo factoraje financiero) traen decenas de "Folio Fiscal: <uuid>" o textos
# legales larguísimos que no aportan nada al resumen ejecutivo; se comprimen
# antes de armar el payload para no exceder ese límite.
MAX_TEXT_CHARS = 600
FOLIO_FISCAL_RE = re.compile(r"Folio Fiscal:\s*([0-9A-Fa-f-]{8,})")


def _compact_text(value):
    if not isinstance(value, str):
        return value

    folios = FOLIO_FISCAL_RE.findall(value)
    if len(folios) > 3:
        muestra = ", ".join(folios[:3])
        return f"{len(folios)} folios fiscales de derechos de cobro (muestra: {muestra}, ...)."

    if len(value) > MAX_TEXT_CHARS:
        return value[:MAX_TEXT_CHARS].rstrip() + "... [truncado]"

    return value


def _compact_garantia(garantia: dict) -> dict:
    return {
        key: _compact_text(val) if isinstance(val, str) else val
        for key, val in garantia.items()
    }


def _compact_boleta_fields(boleta_fields: dict) -> dict:
    return {
        key: _compact_text(val) if isinstance(val, str) else val
        for key, val in boleta_fields.items()
    }

SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "resumen_general": {
            "type": "string",
            "description": "Resumen ejecutivo del prospecto: cuántos gravámenes tiene, con qué "
            "acreedores, y cualquier patrón relevante (montos altos, vigencias próximas a "
            "vencer, etc.). 2 a 4 oraciones.",
        },
        "gravamenes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "indice": {"type": "integer"},
                    "resumen_markdown": {
                        "type": "string",
                        "description": "Resumen del gravamen en Markdown, con etiquetas en negritas.",
                    },
                },
                "required": ["indice", "resumen_markdown"],
            },
        },
    },
    "required": ["resumen_general", "gravamenes"],
}

SYSTEM_PROMPT = """Eres un analista legal que redacta resúmenes de gravámenes del RUG \
(Registro Único de Garantías Mobiliarias) para un expediente de análisis de riesgo crediticio.

Con la información estructurada y el texto de cada boleta que se te proporciona (JSON), \
redacta un resumen ejecutivo general y, para cada gravamen, un resumen individual en \
Markdown con este formato exacto de etiquetas:

Inscripción N.<indice> — **<ACREEDOR>** (Folio RUG <numeroDeGarantia>) — inscripción \
<vigente/cancelada> que compromete a <deudores> como deudores solidarios.

**Tipo de Garantía Mobiliaria:** ...
**Fecha de celebración:** ...
**Fecha de inscripción:** ...
**Fecha de terminación:** ...
**Vigencia:** ...
**Monto Máximo Garantizado:** ...
**Deudores solidarios:** ... (indica si cada uno es persona física o persona moral, \
cuando el dato lo permita inferir razonablemente, p. ej. "S.A. DE C.V." o "SOFOM" = \
persona moral; un nombre de persona = persona física)
**Bienes Afectados:** ... (resume la idea central en 1-3 oraciones, no copies el párrafo legal completo)
**Acto que lo origina:** ... (resume el contrato/convenio y su folio, en 1-2 oraciones)
**Términos y condiciones:** ... (1-3 cláusulas más relevantes, en lenguaje claro)

Reglas estrictas:
- Usa SOLO la información presente en los datos proporcionados. Nunca inventes cifras, \
nombres, fechas, folios ni cláusulas.
- Si un dato no está disponible en absoluto, escribe "No disponible" en ese campo — no lo \
omitas ni lo inventes.
- Fechas en formato "DD de mes de AAAA".
- Sé conciso: resume, no copies el texto legal completo en los campos narrativos.

Responde ÚNICAMENTE con un objeto JSON válido que siga exactamente este esquema (sin texto \
adicional, sin markdown fences):
{schema}
""".format(schema=json.dumps(SUMMARY_SCHEMA, ensure_ascii=False, indent=2))


def generate_ai_summary(api_key: str, rfc: str, gravamenes: list[dict]) -> dict:
    """gravamenes: lista de {"indice": int, "garantia": dict, "boleta_fields": dict}"""
    client = Groq(api_key=api_key)

    payload = [
        {
            "indice": item["indice"],
            "garantia": _compact_garantia(item["garantia"]),
            "boleta_fields": _compact_boleta_fields(item.get("boleta_fields", {})),
        }
        for item in gravamenes
    ]

    prompt = (
        f"RFC del prospecto: {rfc}\n\n"
        f"Datos de los gravámenes:\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2, default=str)}"
    )

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
    )
    return json.loads(response.choices[0].message.content)
