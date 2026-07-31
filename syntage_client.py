"""Cliente delgado para la API de Syntage (datasource RUG)."""
import requests

BASE_URL = "https://api.syntage.com"


class SyntageClient:
    def __init__(self, api_key: str, timeout: int = 60):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"X-API-Key": api_key})

    def get_garantias(self, rfc: str) -> list[dict]:
        """Regresa todas las garantías RUG asociadas a un RFC (con paginación)."""
        url = f"{BASE_URL}/taxpayers/{rfc}/datasources/rug/garantias"
        members: list[dict] = []

        while url:
            resp = self.session.get(url, timeout=self.timeout)
            if resp.status_code == 404:
                return []
            resp.raise_for_status()
            data = resp.json()

            members.extend(data.get("hydra:member", []))

            next_path = (data.get("hydra:view") or {}).get("hydra:next")
            url = f"{BASE_URL}{next_path}" if next_path else None

        return members

    def download_boleta(self, file_id: str) -> bytes:
        """Descarga el PDF de una boleta (sigue el redirect firmado a S3)."""
        url = f"{BASE_URL}/files/{file_id}/download"
        resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
        resp.raise_for_status()
        return resp.content
