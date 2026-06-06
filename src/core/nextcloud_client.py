import requests
import xml.etree.ElementTree as ET
from typing import Dict, Any, Optional, Tuple
from urllib.parse import quote

class NextcloudError(Exception):
    """Error en operacion con Nextcloud."""
    pass

class NextcloudClient:
    """Cliente para API OCS y WebDAV de Nextcloud.

    Basado en llamadas validadas con Postman:
    - WebDAV usa user_id en URL (no username)
    - OCS API usa username + headers anti-CSRF
    - Auth Basic con contrasena de AD
    """

    def __init__(self, base_url: str, username: str, password: str, user_id: str = "",
                 verify_ssl: bool = True):
        self.base_url = base_url.rstrip('/')
        self.username = username
        self.password = password
        self.user_id = user_id or username  # user_id para WebDAV, username para OCS
        self.verify_ssl = verify_ssl

        # Auth Basic para requests
        self.auth = (username, password)

        # Headers base para OCS (anti-CSRF obligatorios)
        self.ocs_headers = {
            'OCS-APIRequest': 'true',
            'Accept': 'application/json',
            'User-Agent': 'SalaPlenaApp/1.0',
            'X-Requested-With': 'XMLHttpRequest'
        }

        # Headers base para WebDAV
        self.webdav_headers = {
            'User-Agent': 'SalaPlenaApp/1.0'
        }

    def _request(self, method: str, url: str, headers: Dict = None,
                 use_ocs_headers: bool = False, **kwargs) -> requests.Response:
        """Ejecuta una peticion HTTP con manejo de errores."""
        req_headers = {}
        if use_ocs_headers:
            req_headers.update(self.ocs_headers)
        if headers:
            req_headers.update(headers)

        try:
            resp = requests.request(
                method, url, auth=self.auth, headers=req_headers,
                verify=self.verify_ssl, timeout=30, **kwargs
            )

            # Manejo especifico de errores comunes
            if resp.status_code == 401:
                raise NextcloudError(
                    "401 Unauthorized - Credenciales rechazadas. "
                    "Verifique usuario y contrasena en config.yaml"
                )
            elif resp.status_code == 403:
                raise NextcloudError(
                    "403 Forbidden - Sin permisos para esta operacion. "
                    "Verifique que la cuenta tiene acceso a la API."
                )
            elif resp.status_code == 404:
                raise NextcloudError(
                    "404 Not Found - Recurso no encontrado. "
                    "Verifique que la carpeta o archivo existe."
                )
            elif resp.status_code == 405:
                raise NextcloudError(
                    "405 Method Not Allowed - Metodo no permitido. "
                    "El recurso puede ya existir o la URL es incorrecta."
                )
            elif resp.status_code == 412:
                raise NextcloudError(
                    "412 Precondition Failed - CSRF check failed. "
                    "Headers anti-CSRF no enviados correctamente."
                )

            resp.raise_for_status()
            return resp

        except requests.exceptions.SSLError as e:
            raise NextcloudError(
                f"Error SSL: {e}. Si usa certificado autofirmado, "
                f"configure verify_ssl: false en config.yaml"
            )
        except requests.exceptions.ConnectionError as e:
            raise NextcloudError(
                f"No se puede conectar a {self.base_url}: {e}"
            )
        except requests.exceptions.Timeout as e:
            raise NextcloudError(f"Timeout al conectar con Nextcloud: {e}")

    def _webdav_url(self, path: str) -> str:
        """Genera URL WebDAV usando user_id."""
        if path:
            encoded_path = '/'.join(quote(part, safe='') for part in path.strip('/').split('/'))
            return f"{self.base_url}/remote.php/dav/files/{self.user_id}/{encoded_path}"
        else:
            return f"{self.base_url}/remote.php/dav/files/{self.user_id}/"

    def _ocs_url(self, endpoint: str) -> str:
        """Genera URL OCS."""
        return f"{self.base_url}{endpoint}"

    def test_connection(self) -> Tuple[bool, str]:
        """Prueba la conexion con Nextcloud.

        Returns:
            (exitoso, mensaje)
        """
        try:
            total, used, free = self.get_user_quota()
            if total > 0:
                libre_pct = (free / total) * 100
                return True, (
                    f"Conectado. Espacio: {used/1024**3:.1f} GB usado / "
                    f"{total/1024**3:.1f} GB total ({libre_pct:.1f}% libre)"
                )
            else:
                return True, "Conectado (cuota no disponible)"
        except NextcloudError as e:
            return False, str(e)

    def get_user_quota(self) -> Tuple[int, int, int]:
        """Obtiene la cuota del usuario via WebDAV PROPFIND.

        Returns:
            (total_bytes, used_bytes, free_bytes)
        """
        # URL debe terminar con / para PROPFIND en la raiz
        url = f"{self.base_url}/remote.php/dav/files/{self.user_id}/"

        body = """<?xml version="1.0" encoding="UTF-8"?>
<d:propfind xmlns:d="DAV:">
  <d:prop>
    <d:quota-available-bytes/>
    <d:quota-used-bytes/>
  </d:prop>
</d:propfind>"""

        resp = self._request(
            'PROPFIND', url,
            headers={'Content-Type': 'application/xml', 'Depth': '0'},
            data=body
        )

        try:
            root = ET.fromstring(resp.content)
            ns = {'d': 'DAV:'}

            for propstat in root.findall('.//d:propstat', ns):
                status = propstat.find('d:status', ns)
                if status is not None and '200' in status.text:
                    prop = propstat.find('d:prop', ns)
                    if prop is not None:
                        avail = prop.find('d:quota-available-bytes', ns)
                        used = prop.find('d:quota-used-bytes', ns)

                        free_bytes = int(avail.text) if avail is not None and avail.text else 0
                        used_bytes = int(used.text) if used is not None and used.text else 0

                        if free_bytes < 0:
                            free_bytes = 999999999999

                        total_bytes = used_bytes + free_bytes
                        return total_bytes, used_bytes, free_bytes

            raise NextcloudError("No se encontraron datos de cuota en PROPFIND")

        except ET.ParseError as e:
            raise NextcloudError(f"Error parseando XML de WebDAV: {e}")

    def create_folder(self, path: str) -> bool:
        """Crea una carpeta via WebDAV MKCOL. Crea directorios intermedios si es necesario.

        Args:
            path: Ruta relativa (ej: "SalaPlena/2026-06-15_SalaPlenaOrdinaria")
        """
        parts = path.strip('/').split('/')
        current_path = ""

        for part in parts:
            current_path = f"{current_path}/{part}".strip('/')

            if self.file_exists(current_path):
                continue

            url = self._webdav_url(current_path)
            try:
                self._request('MKCOL', url, headers=self.webdav_headers)
            except NextcloudError:
                # Si ya existe, no es error
                if self.file_exists(current_path):
                    continue
                raise

        return True

    def upload_file(self, local_path: str, remote_path: str) -> bool:
        """Sube un archivo via WebDAV PUT.

        Args:
            local_path: Ruta local del archivo
            remote_path: Ruta destino en Nextcloud (relativa a files/)
        """
        url = self._webdav_url(remote_path)

        # Detectar content-type basico
        content_type = 'application/octet-stream'
        if local_path.lower().endswith('.pdf'):
            content_type = 'application/pdf'

        with open(local_path, 'rb') as f:
            resp = self._request(
                'PUT', url,
                headers={'Content-Type': content_type, **self.webdav_headers},
                data=f
            )
        return resp.status_code in (201, 204)

    def delete_file(self, path: str) -> bool:
        """Elimina un archivo o carpeta via WebDAV DELETE."""
        url = self._webdav_url(path)
        resp = self._request('DELETE', url, headers=self.webdav_headers)
        return resp.status_code in (204, 404)

    def file_exists(self, path: str) -> bool:
        """Verifica si un archivo/carpeta existe via WebDAV PROPFIND."""
        url = self._webdav_url(path)
        try:
            resp = self._request(
                'PROPFIND', url,
                headers={'Content-Type': 'application/xml', 'Depth': '0'},
                data='<?xml version="1.0" encoding="UTF-8"?><d:propfind xmlns:d="DAV:"><d:prop></d:prop></d:propfind>'
            )
            return resp.status_code == 207
        except NextcloudError:
            return False

    def create_share(self, path: str, password: str, expiry_days: int = 10,
                     permissions: int = 1) -> Tuple[str, str]:
        """Crea un enlace compartido via API OCS.

        Args:
            path: Ruta de la carpeta/archivo a compartir (ej: "SalaPlena/2026-06-15...")
            password: Contrasena del enlace
            expiry_days: Dias hasta expiracion
            permissions: 1=lectura

        Returns:
            (share_url, token)
        """
        url = self._ocs_url("/ocs/v2.php/apps/files_sharing/api/v1/shares")

        from datetime import datetime, timedelta
        expiry_date = (datetime.now() + timedelta(days=expiry_days)).strftime("%Y-%m-%d")

        payload = {
            'shareType': 3,
            'path': f"/{path}",
            'password': password,
            'expireDate': expiry_date,
            'permissions': permissions
        }

        resp = self._request(
            'POST', url, use_ocs_headers=True,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            data=payload
        )

        try:
            data = resp.json()
            ocs = data.get('ocs', {})
            ocs_data = ocs.get('data', {})

            # Manejar lista si es necesario
            if isinstance(ocs_data, list) and len(ocs_data) > 0:
                ocs_data = ocs_data[0]
            if not isinstance(ocs_data, dict):
                ocs_data = {}

            share_url = ocs_data.get('url', '')
            token = ocs_data.get('token', '')
            if not share_url:
                raise NextcloudError(
                    f"No se recibio URL del share. Respuesta: {data}"
                )
            return share_url, token
        except (KeyError, ValueError, TypeError) as e:
            raise NextcloudError(f"Error parseando respuesta de share: {e}")

    def list_shares(self) -> list:
        """Lista todos los shares del usuario via API OCS.

        Returns:
            Lista de diccionarios con datos de shares
        """
        url = self._ocs_url("/ocs/v2.php/apps/files_sharing/api/v1/shares")

        resp = self._request('GET', url, use_ocs_headers=True)

        try:
            data = resp.json()
            ocs = data.get('ocs', {})
            ocs_data = ocs.get('data', [])

            if isinstance(ocs_data, list):
                return ocs_data
            elif isinstance(ocs_data, dict):
                return [ocs_data]
            return []
        except (KeyError, ValueError, TypeError) as e:
            raise NextcloudError(f"Error parseando lista de shares: {e}")

    def delete_share(self, share_id: str) -> bool:
        """Elimina un share via API OCS.

        Args:
            share_id: ID del share a eliminar
        """
        url = self._ocs_url(f"/ocs/v2.php/apps/files_sharing/api/v1/shares/{share_id}")

        resp = self._request('DELETE', url, use_ocs_headers=True)
        return resp.status_code == 200