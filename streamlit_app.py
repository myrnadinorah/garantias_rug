import streamlit as st

from ai_summary import generate_ai_summary
from boleta_parser import extract_text, parse_boleta
from formatter import format_gravamen
from selection import select_boletas
from syntage_client import SyntageClient

st.set_page_config(page_title="Gravámenes RUG", page_icon="📄", layout="wide")


def check_login() -> bool:
    if st.session_state.get("authenticated"):
        return True

    st.title("Iniciar sesión")
    with st.form("login_form"):
        username = st.text_input("Usuario")
        password = st.text_input("Contraseña", type="password")
        submitted = st.form_submit_button("Entrar")

    if submitted:
        expected_user = st.secrets.get("APP_USERNAME")
        expected_pass = st.secrets.get("APP_PASSWORD")
        if username == expected_user and password == expected_pass:
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("Usuario o contraseña incorrectos.")

    return False


def run_analysis(rfc: str):
    api_key = st.secrets.get("SYNTAGE_API_KEY")
    if not api_key:
        st.error("Falta configurar SYNTAGE_API_KEY en los secretos de la app.")
        return

    client = SyntageClient(api_key)

    with st.spinner(f"Consultando garantías RUG para el RFC {rfc}..."):
        garantias = client.get_garantias(rfc)

    if not garantias:
        st.warning(f"No se encontraron garantías RUG para el RFC {rfc}.")
        return

    total_garantias = len({g.get("numeroDeGarantia") for g in garantias})
    st.success(f"Se encontraron {total_garantias} gravamen(es) registrados para {rfc}.")

    boletas = select_boletas(garantias)
    if not boletas:
        st.warning("Las garantías encontradas no tienen boletas (archivos) descargables.")
        return

    hay_ano_actual = any(b["fecha"].year == boletas[0]["fecha"].year for b in boletas)
    st.caption(
        f"Analizando las {len(boletas)} boleta(s) más recientes "
        f"({'con movimientos en el año en curso' if hay_ano_actual else 'sin movimientos en el año en curso, últimas con movimiento'})."
    )

    vistos = set()
    gravamenes_unicos = []
    for b in boletas:
        num = b["garantia"].get("numeroDeGarantia")
        if num not in vistos:
            vistos.add(num)
            gravamenes_unicos.append(b)

    st.subheader(f"Gravámenes analizados: {len(gravamenes_unicos)}")

    progress = st.progress(0.0, text="Descargando y leyendo boletas...")
    for i, item in enumerate(boletas, start=1):
        operacion = item["operacion"]
        file_ref = operacion.get("file", "")
        file_id = file_ref.rsplit("/", 1)[-1]
        try:
            pdf_bytes = client.download_boleta(file_id)
            text = extract_text(pdf_bytes)
            item["boleta_fields"] = parse_boleta(text)
        except Exception as exc:  # noqa: BLE001
            item["boleta_fields"] = {}
            st.caption(f"⚠️ No se pudo leer la boleta {file_id}: {exc}")
        progress.progress(i / len(boletas), text=f"Boleta {i}/{len(boletas)}")
    progress.empty()

    # Persistimos en session_state para que el botón de IA (que provoca un
    # rerun) no tenga que volver a llamar a la API de Syntage.
    st.session_state["rfc"] = rfc
    st.session_state["gravamenes_unicos"] = gravamenes_unicos
    st.session_state["ai_summary"] = None


def render_resultados():
    gravamenes_unicos = st.session_state.get("gravamenes_unicos")
    if not gravamenes_unicos:
        return

    rfc = st.session_state.get("rfc", "")
    st.subheader(f"Gravámenes analizados: {len(gravamenes_unicos)}")

    ai_summary = st.session_state.get("ai_summary")

    generar = st.button("✨ Generar resumen ejecutivo con IA")
    if generar:
        api_key = st.secrets.get("GEMINI_API_KEY")
        if not api_key:
            st.error("Falta configurar GEMINI_API_KEY en los secretos de la app.")
        else:
            with st.spinner("Redactando resumen ejecutivo con Gemini..."):
                try:
                    payload = [
                        {
                            "indice": idx,
                            "garantia": item["garantia"],
                            "boleta_fields": item.get("boleta_fields", {}),
                        }
                        for idx, item in enumerate(gravamenes_unicos, start=1)
                    ]
                    ai_summary = generate_ai_summary(api_key, rfc, payload)
                    st.session_state["ai_summary"] = ai_summary
                except Exception as exc:  # noqa: BLE001
                    st.error(f"No se pudo generar el resumen con IA: {exc}")

    if ai_summary:
        st.markdown("### Resumen ejecutivo")
        st.info(ai_summary.get("resumen_general", ""))
        resumen_por_indice = {
            g["indice"]: g["resumen_markdown"] for g in ai_summary.get("gravamenes", [])
        }
    else:
        resumen_por_indice = {}

    for idx, item in enumerate(gravamenes_unicos, start=1):
        garantia = item["garantia"]
        boleta_fields = item.get("boleta_fields", {})
        texto = resumen_por_indice.get(idx) or format_gravamen(idx, garantia, boleta_fields)
        with st.container(border=True):
            st.markdown(texto.replace("\n", "  \n"))


def main():
    if not check_login():
        return

    st.title("Análisis de Gravámenes RUG")

    with st.form("rfc_form"):
        rfc = st.text_input("RFC del prospecto", max_chars=13).strip().upper()
        submitted = st.form_submit_button("Analizar")

    if submitted:
        if not rfc:
            st.error("Ingresa un RFC.")
        else:
            run_analysis(rfc)

    render_resultados()

    with st.sidebar:
        if st.button("Cerrar sesión"):
            st.session_state["authenticated"] = False
            st.rerun()


if __name__ == "__main__":
    main()
