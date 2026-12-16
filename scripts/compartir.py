"""Comparte la web de CampusFlow mediante Tailscale Serve mientras la consola esté abierta."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "frontend/dist/frontend/browser/index.html"
URL = "http://127.0.0.1:8000"


def disponible() -> bool:
    try:
        with urlopen(URL + "/api/v1/health", timeout=2) as respuesta:
            if json.load(respuesta).get("status") != "ok":
                return False
        with urlopen(URL, timeout=2) as respuesta:
            return respuesta.read() == WEB.read_bytes()
    except (OSError, ValueError, AttributeError):
        return False


def main() -> int:
    tailscale = shutil.which("tailscale") or Path(os.environ["ProgramFiles"]) / "Tailscale/tailscale.exe"
    if not Path(tailscale).is_file():
        sys.exit("Instala Tailscale desde https://tailscale.com/download/windows, inicia sesión y vuelve a abrir compartir.bat.")
    if not WEB.is_file():
        sys.exit("Falta compilar la web. En la carpeta frontend ejecuta npm ci y después npm run build.")
    estado = subprocess.run([tailscale, "status", "--json"], capture_output=True)
    if estado.returncode or json.loads(estado.stdout).get("BackendState") != "Running":
        sys.exit("Abre Tailscale e inicia sesión antes de compartir.")

    api = None
    try:
        if not disponible():
            api = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
                cwd=ROOT,
            )
            for _ in range(30):
                if api.poll() is not None:
                    sys.exit("No se pudo iniciar CampusFlow. Revisa SQL Server y el puerto 8000.")
                if disponible():
                    break
                time.sleep(0.5)
            else:
                sys.exit("La web local no está disponible.")
        print("Comparte el enlace https://...ts.net con tus compañeros. Pulsa Ctrl+C para terminar.", flush=True)
        return subprocess.call([tailscale, "serve", URL])
    finally:
        if api is not None and api.poll() is None:
            api.terminate()
            api.wait()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("Sesión finalizada.")
