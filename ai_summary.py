"""Usa la API de Google Gemini (capa gratuita) para redactar, a partir de los
datos ya extraídos (JSON de Syntage + campos parseados de la boleta), un
resumen ejecutivo del prospecto y un resumen pulido por cada gravamen."""
import json

from google import genai
from google.genai import types

MODEL_NAME = "gemini-2.0-flash"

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
"""


def generate_ai_summary(api_key: str, rfc: str, gravamenes: list[dict]) -> dict:
    """gravamenes: lista de {"indice": int, "garantia": dict, "boleta_fields": dict}"""
    client = genai.Client(api_key=api_key)

    payload = [
        {
            "indice": item["indice"],
            "garantia": item["garantia"],
            "boleta_fields": item.get("boleta_fields", {}),
        }
        for item in gravamenes
    ]

    prompt = (
        f"RFC del prospecto: {rfc}\n\n"
        f"Datos de los gravámenes:\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2, default=str)}"
    )

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=SUMMARY_SCHEMA,
        ),
    )
    return json.loads(response.text)
