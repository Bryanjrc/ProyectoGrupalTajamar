"""Servidor local que imita la API externa de Login de Tajamar.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\mock_auth_server.py

Después arranca la API con EXTERNAL_AUTH_URL apuntando al mock:
    $env:EXTERNAL_AUTH_URL = "http://127.0.0.1:9000/api/Auth/Login"
    .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --reload

Credenciales: cualquier email demo de scripts/seed_demo.py con password 12345.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEMO_EMAILS = {
    "alumno.demo@tajamar365.com",
    "conductor.demo@tajamar365.com",
    "pasajero.demo@tajamar365.com",
    "otro.demo@tajamar365.com",
    "multi.demo@tajamar365.com",
}
PASSWORD_DEMO = "12345"


class MockAuthHandler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        if self.path.rstrip("/") != "/api/Auth/Login":
            self._responder(404, {"detail": "Not Found"})
            return

        try:
            longitud = int(self.headers.get("Content-Length", "0"))
            datos = json.loads(self.rfile.read(longitud) or b"{}")
        except (ValueError, TypeError):
            self._responder(400, {"detail": "JSON inválido"})
            return

        email = str(datos.get("userName", "")).strip().lower()
        password = str(datos.get("password", ""))

        if email in DEMO_EMAILS and password == PASSWORD_DEMO:
            self._responder(
                200,
                {
                    "response": f"mock-external-token::{email}",
                    "role": "ALUMNO",
                    "idrole": 2,
                },
            )
        else:
            self._responder(401, {"detail": "Unauthorized"})

    def _responder(self, codigo: int, cuerpo: dict) -> None:
        payload = json.dumps(cuerpo).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, formato, *args):
        sys.stdout.write("%s - %s\n" % (self.address_string(), formato % args))


def main() -> None:
    servidor = ThreadingHTTPServer(("127.0.0.1", 9000), MockAuthHandler)
    print("Mock de autenticación Tajamar en http://127.0.0.1:9000/api/Auth/Login")
    print("Credenciales: emails de scripts/seed_demo.py + password 12345")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
