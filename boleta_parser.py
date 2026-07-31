"""Extrae texto y campos narrativos de una boleta RUG (PDF) que no vienen
en el JSON de la API (deudores, vigencia en meses, acto jurídico que da
origen a la garantía, términos y condiciones relevantes)."""
import io
import re

from pypdf import PdfReader


def extract_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _label_pattern(label: str) -> str:
    """Convierte una etiqueta en texto plano a un patrón regex tolerante a
    caracteres acentuados mal decodificados (algunos PDFs los extraen como
    '�') y a saltos de línea dentro de la etiqueta (el PDF a veces envuelve
    la frase entre dos líneas)."""
    parts = []
    for ch in label:
        if ch.isspace():
            parts.append(r"\s+")
        elif ord(ch) > 127:
            parts.append(".")
        else:
            parts.append(re.escape(ch))
    return "".join(parts)


def _section(text: str, start_label: str, end_labels: list[str]) -> str | None:
    start_match = re.search(_label_pattern(start_label), text)
    if not start_match:
        return None

    tail = text[start_match.end():]
    end_pos = len(tail)
    for end_label in end_labels:
        end_match = re.search(_label_pattern(end_label), tail)
        if end_match and end_match.start() < end_pos:
            end_pos = end_match.start()

    section = tail[:end_pos].strip(" :\n")
    return section or None


def _extract_repeated(section_text: str | None, label: str) -> list[str]:
    if not section_text:
        return []
    pattern = _label_pattern(label) + r"\s*(.+)"
    values = [v.strip() for v in re.findall(pattern, section_text)]
    return [v for v in values if v and v.upper() != "N/A"]


def parse_boleta(text: str) -> dict:
    """Best-effort: si una sección no se encuentra, se regresa None/[]. El
    llamador debe tolerar campos faltantes."""
    deudores_section = _section(
        text, "DATOS DE LOS DEUDORES", ["DATOS DE LA GARANT"]
    )
    acto_juridico = _section(
        text,
        "Datos del Instrumento Público mediante el cual se formalizó el Acto o Contrato:",
        ["Términos y Condiciones del Acto o Contrato"],
    )
    terminos = _section(
        text,
        "Términos y Condiciones del Acto o Contrato que creó la obligación garantizada:",
        ["PERSONA QUE FIRMÓ EL ASIENTO", "Pagina", "Página"],
    )
    vigencia = _section(text, "Vigencia:", ["Inscrito en el folio mercantil"])
    es_deudor_otorgante = _section(
        text,
        "El Otorgante de la Garantía Mobiliaria es Deudor",
        ["DATOS DEL ACREEDOR"],
    )

    return {
        "deudores": _extract_repeated(deudores_section, "Nombre, Denominación o Razón Social:"),
        "acto_juridico": acto_juridico,
        "terminos_condiciones": terminos,
        "vigencia": vigencia,
        "otorgante_es_deudor": (es_deudor_otorgante or "").strip().upper().startswith("SI"),
    }
