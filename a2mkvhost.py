#!/usr/bin/env python3
"""
a2mkvhost.py - Apache2 VirtualHost Generator for Linux
 - --  ---   ------------------------------------------------------------
Creación rápida y estandarizada de VirtualHosts en Apache2 (HTTP, HTTPS,
modo dual o HTTPS con redirección 301), con soporte para certificados SSL /
Let's Encrypt, Reverse Proxy (WebSockets y X-Forwarded-Proto) y activación.

Author:  Jorge Antonio Rey de Piño <operador@gmail.com>
Date:    17.07.2020 17:21 UTC
Version: 2.0.0 - Python 3.8
License: GNU General Public License v3.0
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

SITES_AVAILABLE = Path("/etc/apache2/sites-available")
WWW_ROOT = Path("/var/www")
DEFAULT_SSL_CERT = "/etc/ssl/certs/ssl-cert-snakeoil.pem"
DEFAULT_SSL_KEY = "/etc/ssl/private/ssl-cert-snakeoil.key"

LOCAL_TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
FALLBACK_TEMPLATES_DIR = Path("/root/.apache2")

if sys.stdout.isatty():
    GREEN = "\033[1;32m"
    CYAN = "\033[1;36m"
    YELLOW = "\033[1;33m"
    RED = "\033[1;31m"
    RESET = "\033[0m"
else:
    GREEN = CYAN = YELLOW = RED = RESET = ""


# - --  ---   ------------------------------------------------------------
class VirtualHost:
    """Gestiona la creación, activación y recarga de un VirtualHost de Apache2."""

    def __init__(
        self,
        mode: str,
        host: str,
        mail: str = "webmaster@localhost",
        proxy_port: Optional[int] = None,
        proxy_path: str = "/",
        ssl_cert: str = DEFAULT_SSL_CERT,
        ssl_key: str = DEFAULT_SSL_KEY,
        redirect: bool = False,
        enable: bool = False,
        force: bool = False,
    ) -> None:
        """Inicializa los parámetros del dominio, SSL, proxy, redirección y activación."""
        self.mode = mode.lower()
        self.host = host.lower().strip()
        self.mail = mail.lower().strip()
        self.proxy_port = proxy_port
        self.proxy_path = proxy_path.strip() or "/"
        if not self.proxy_path.startswith("/"):
            self.proxy_path = f"/{self.proxy_path}"
        self.ssl_cert = ssl_cert.strip()
        self.ssl_key = ssl_key.strip()
        self.redirect = redirect
        self.enable = enable
        self.force = force

        self.templates_dir = (
            LOCAL_TEMPLATES_DIR
            if LOCAL_TEMPLATES_DIR.is_dir()
            else FALLBACK_TEMPLATES_DIR
        )

    def validate_host(self) -> None:
        """Valida que el dominio tenga formato válido y sin path traversal."""
        if not re.match(
            r"^[a-z0-9]([a-z0-9\-]{0,61}[a-z0-9])?(\.[a-z0-9\-]+)+$", self.host
        ):
            raise ValueError(
                f"Nombre de dominio {RED}inválido{RESET}: '{CYAN}{self.host}{RESET}'"
            )

    def build_redirect_block(self) -> str:
        """Construye el bloque VirtualHost *:80 de redirección permanente hacia HTTPS."""
        return (
            f"<VirtualHost *:80>\n"
            f"    ServerName {self.host}\n"
            f"    ServerAdmin {self.mail}\n"
            f"    Redirect permanent / https://{self.host}/\n"
            f"</VirtualHost>"
        )

    def build_proxy_block(self) -> str:
        """Construye el bloque Reverse Proxy con cabeceras X-Forwarded y WebSockets."""
        if not self.proxy_port:
            return ""
        if not (1 <= self.proxy_port <= 65535):
            raise ValueError(
                f"Puerto de proxy {RED}inválido{RESET}: {CYAN}{self.proxy_port}{RESET}"
            )

        suffix = "/" if self.proxy_path == "/" else ""
        backend_url = f"http://127.0.0.1:{self.proxy_port}{suffix}"

        return (
            f"\n    # Reverse Proxy options\n"
            f"    ProxyVia On\n"
            f"    ProxyRequests Off\n"
            f"    ProxyPreserveHost On\n"
            f"    ProxyTimeout 300\n"
            f"    RequestHeader set X-Forwarded-Proto expr=%{{REQUEST_SCHEME}}\n\n"
            f"    RewriteEngine On\n"
            f"    RewriteCond %{{HTTP:Upgrade}} websocket [NC]\n"
            f"    RewriteCond %{{HTTP:Connection}} upgrade [NC]\n"
            f'    RewriteRule ^/?(.*) "ws://127.0.0.1:{self.proxy_port}/$1" [P,L]\n\n'
            f"    ProxyPass {self.proxy_path} {backend_url}\n"
            f"    ProxyPassReverse {self.proxy_path} {backend_url}\n"
        )

    def _read_single_template(self, tpl_name: str) -> str:
        """Lee una plantilla base desde templates/ limpiando la línea modeline de Vim."""
        template_path = self.templates_dir / f"{tpl_name}.conf"
        if not template_path.is_file():
            raise FileNotFoundError(
                f"{RED}NO{RESET} existe la plantilla '{CYAN}{template_path}{RESET}'."
            )
        lines = [
            line
            for line in template_path.read_text(encoding="utf-8").splitlines()
            if not line.startswith("# vim:")
        ]
        return "\n".join(lines).strip()

    def render_template(self) -> str:
        """Compone la plantilla final (default, ssl o both) y sustituye variables."""
        if self.redirect and self.mode != "ssl":
            raise ValueError(
                f"La opción {CYAN}--redirect{RESET} solo es compatible con el modo {CYAN}--ssl{RESET}."
            )

        if self.mode == "both":
            raw = (
                f"{self._read_single_template('default')}\n\n"
                f"{self._read_single_template('ssl')}"
            )
        elif self.mode == "ssl" and self.redirect:
            raw = (
                f"{self.build_redirect_block()}\n\n{self._read_single_template('ssl')}"
            )
        else:
            raw = self._read_single_template(self.mode)

        raw = f"{raw}\n\n# vim: syntax=apache ts=4 sw=4 sts=4 sr noet\n"

        content = raw.replace("{host}", self.host)
        content = content.replace("{mail}", self.mail)
        content = content.replace("{ssl_cert}", self.ssl_cert)
        content = content.replace("{ssl_key}", self.ssl_key)
        content = content.replace("{proxy}", self.build_proxy_block())
        return content

    def create(self) -> str:
        """Genera el fichero .conf, el DocumentRoot y opcionalmente activa el sitio."""
        self.validate_host()

        if os.geteuid() != 0:
            raise PermissionError(
                f"{RED}a2mkvhost{RESET} debe ejecutarse como {CYAN}root{RESET} (usa sudo)."
            )

        target_conf = SITES_AVAILABLE / f"{self.host}.conf"
        if target_conf.exists() and not self.force:
            return (
                f"a2mkvhost: el VirtualHost '{CYAN}{self.host}{RESET}' {YELLOW}YA{RESET} existe "
                f"en {CYAN}{target_conf}{RESET} (usa --force para sobrescribir)."
            )

        content = self.render_template()
        SITES_AVAILABLE.mkdir(parents=True, exist_ok=True)
        target_conf.write_text(content, encoding="utf-8")

        site_dir = WWW_ROOT / self.host
        site_dir.mkdir(parents=True, exist_ok=True)

        extras: List[str] = []
        if self.redirect:
            extras.append(f"{CYAN}redirect 301{RESET}")
        if self.proxy_port:
            extras.append(
                f"{YELLOW}proxy{RESET} {self.proxy_path} -> :{self.proxy_port}"
            )
        extra_tag = f" + {' + '.join(extras)}" if extras else ""

        if self.enable:
            subprocess.run(["a2ensite", f"{self.host}.conf"], check=True)
            subprocess.run(["systemctl", "reload", "apache2"], check=True)
            return (
                f"a2mkvhost: VirtualHost '{CYAN}{self.host}{RESET}' "
                f"({GREEN}{self.mode}{RESET}{extra_tag}) {GREEN}creado, activado y recargado{RESET} en Apache2."
            )

        return (
            f"a2mkvhost: VirtualHost '{CYAN}{self.host}{RESET}' "
            f"({GREEN}{self.mode}{RESET}{extra_tag}) {GREEN}creado{RESET} en {CYAN}{target_conf}{RESET}."
        )


# - --  ---   ------------------------------------------------------------
def main() -> int:
    """Punto de entrada CLI y análisis de argumentos."""
    parser = argparse.ArgumentParser(
        prog="a2mkvhost",
        description="Configura dominios y VirtualHosts en Apache2 de forma rápida y estandarizada.",
        epilog="Because copying and pasting 000-default.conf in the 21st century should be a crime.",
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "-normal",
        "--normal",
        action="store_true",
        help="Crea un VirtualHost HTTP (puerto 80).",
    )
    group.add_argument(
        "-both",
        "--both",
        action="store_true",
        help="Crea un VirtualHost HTTP + HTTPS independientes (80 y 443).",
    )
    group.add_argument(
        "-ssl",
        "--ssl",
        action="store_true",
        help="Crea un VirtualHost HTTPS (puerto 443).",
    )

    parser.add_argument(
        "-sitio",
        "--sitio",
        metavar="DOMINIO",
        required=True,
        help="Nombre del dominio (ej. proyecto.local).",
    )
    parser.add_argument(
        "-email",
        "--email",
        metavar="MAIL",
        default="webmaster@localhost",
        help="Email de contacto ServerAdmin (defecto: webmaster@localhost).",
    )
    parser.add_argument(
        "-cert",
        "--cert",
        metavar="PATH",
        default=DEFAULT_SSL_CERT,
        help="Ruta al certificado SSL SSLCertificateFile (defecto: snakeoil).",
    )
    parser.add_argument(
        "-key",
        "--key",
        metavar="PATH",
        default=DEFAULT_SSL_KEY,
        help="Ruta a la clave privada SSLCertificateKeyFile (defecto: snakeoil).",
    )
    parser.add_argument(
        "-letsencrypt",
        "--letsencrypt",
        action="store_true",
        help="Usa automáticamente /etc/letsencrypt/live/<dominio>/{fullchain,privkey}.pem.",
    )
    parser.add_argument(
        "-redirect",
        "--redirect",
        action="store_true",
        help="Añade redirección permanente HTTP (80) -> HTTPS (443) en modo --ssl.",
    )
    parser.add_argument(
        "-proxy",
        "--proxy",
        metavar="PUERTO",
        type=int,
        nargs="?",
        const=1337,
        help="Activa Reverse Proxy local al puerto indicado (defecto: 1337).",
    )
    parser.add_argument(
        "-proxy-path",
        "--proxy-path",
        metavar="RUTA",
        default="/",
        help="Ruta pública de montaje del proxy (defecto: /).",
    )
    parser.add_argument(
        "-enable",
        "--enable",
        action="store_true",
        help="Activa el sitio con a2ensite y recarga Apache2 automáticamente.",
    )
    parser.add_argument(
        "-force",
        "--force",
        action="store_true",
        help="Sobrescribe el fichero .conf si ya existía previamente.",
    )
    parser.add_argument(
        "-version", "--version", action="version", version="%(prog)s 2.0.0"
    )

    args = parser.parse_args()

    mode = "default" if args.normal else ("both" if args.both else "ssl")
    host_clean = args.sitio.lower().strip()

    if args.letsencrypt:
        ssl_cert = f"/etc/letsencrypt/live/{host_clean}/fullchain.pem"
        ssl_key = f"/etc/letsencrypt/live/{host_clean}/privkey.pem"
    else:
        ssl_cert = args.cert
        ssl_key = args.key

    try:
        vh = VirtualHost(
            mode=mode,
            host=host_clean,
            mail=args.email,
            proxy_port=args.proxy,
            proxy_path=args.proxy_path,
            ssl_cert=ssl_cert,
            ssl_key=ssl_key,
            redirect=args.redirect,
            enable=args.enable,
            force=args.force,
        )
        print(vh.create())
        return 0
    except Exception as exc:
        print(f"a2mkvhost [{RED}ERROR{RESET}]: {exc}", file=sys.stderr)
        return 1


# - --  ---   ------------------------------------------------------------
if __name__ == "__main__":
    sys.exit(main())
