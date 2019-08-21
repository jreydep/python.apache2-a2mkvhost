#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
a2mkvhost - Apache2 VirtualHost Generator
- --  ---   ------------------------------------------------------------
Creacion rapida y estandarizada de archivos VirtualHost en Apache2
(/etc/apache2/sites-available/) a partir de plantillas modulares para
HTTP, HTTPS con redireccion, modo mixto y configuracion de Reverse Proxy
con soporte para WebSockets, cabeceras X-Forwarded y certificados SSL.

Author:  Jorge Antonio Rey de Piño <operador@gmail.com>
Date:    20.08.2019 18:28 UTC
Version: 1.0 - Python 2.7
License: GNU General Public License v3.0
"""

import argparse
import os
import re
import sys

APACHE_SITES_AVAILABLE = "/etc/apache2/sites-available"
WWW_ROOT = "/var/www"
DEFAULT_SSL_CERT = "/etc/ssl/certs/ssl-cert-snakeoil.pem"
DEFAULT_SSL_KEY = "/etc/ssl/private/ssl-cert-snakeoil.key"

LOCAL_TEMPLATES_DIR = os.path.join(
    os.path.dirname(os.path.realpath(__file__)), "templates"
)
FALLBACK_TEMPLATES_DIR = "/root/.apache2"

if sys.stdout.isatty():
    GREEN = "\033[1;32m"
    CYAN = "\033[1;36m"
    YELLOW = "\033[1;33m"
    RED = "\033[1;31m"
    RESET = "\033[0m"
else:
    GREEN = CYAN = YELLOW = RED = RESET = ""


# - --  ---   ------------------------------------------------------------
class VirtualHost(object):
    """
    Genera la configuracion de un VirtualHost de Apache2 a partir de las
    plantillas base (default, both, ssl) e inyecta opciones de proxy y SSL.
    """

    def __init__(
        self,
        mode,
        host,
        mail,
        proxy=False,
        backend="http://127.0.0.1:8080",
        proxy_path="/",
        ssl_cert=DEFAULT_SSL_CERT,
        ssl_key=DEFAULT_SSL_KEY,
        force=False,
    ):
        """Inicializa los parametros del dominio, certificados SSL y proxy."""
        self.mode = mode.lower()
        self.host = self._validate_host(host.lower().strip())
        self.mail = mail.lower().strip()
        self.proxy = proxy
        self.backend = backend.strip().rstrip("/")
        self.proxy_path = proxy_path.strip() or "/"
        if not self.proxy_path.startswith("/"):
            self.proxy_path = "/" + self.proxy_path
        self.ssl_cert = ssl_cert.strip()
        self.ssl_key = ssl_key.strip()
        self.force = force

        # Priorizamos la carpeta templates/ junto al script frente a /root/.apache2
        if os.path.isdir(LOCAL_TEMPLATES_DIR):
            self.templates_dir = LOCAL_TEMPLATES_DIR
        else:
            self.templates_dir = FALLBACK_TEMPLATES_DIR

    @staticmethod
    def _validate_host(host):
        """Valida que el nombre de dominio sea seguro y sin path traversal."""
        if not host or not re.match(r"^[a-z0-9]([a-z0-9\-\.]*[a-z0-9])?$", host):
            raise ValueError(
                "Nombre de sitio '%s%s%s' %sinvalido%s." % (CYAN, host, RESET, RED, RESET)
            )
        return host

    def _load_template(self, name):
        """Carga el contenido de una plantilla .conf desde el directorio activo."""
        tpl_path = os.path.join(self.templates_dir, "%s.conf" % name)
        if not os.path.isfile(tpl_path):
            raise IOError(2, "No se encontro la plantilla %s" % tpl_path)
        with open(tpl_path, "r") as tpl_fp:
            return tpl_fp.read()

    def _inject_proxy(self, vhost_content):
        """Inserta el bloque proxy.conf antes del cierre de cada VirtualHost."""
        proxy_tpl = self._load_template("proxy")
        backend_host = re.sub(r"^https?://", "", self.backend)
        backend_url = self.backend + ("/" if self.proxy_path == "/" else "")

        proxy_block = proxy_tpl % {
            "host": self.host,
            "mail": self.mail,
            "backend": backend_url,
            "backend_host": backend_host,
            "proxy_path": self.proxy_path,
        }
        return vhost_content.replace(
            "</VirtualHost>", "\n%s\n</VirtualHost>" % proxy_block.rstrip()
        )

    def create(self):
        """Genera el fichero .conf en sites-available y el directorio DocumentRoot."""
        target_conf = os.path.join(APACHE_SITES_AVAILABLE, "%s.conf" % self.host)
        target_www = os.path.join(WWW_ROOT, self.host)

        if os.path.exists(target_conf) and not self.force:
            return (
                "El VirtualHost %s%s%s %sYA%s existe en %s%s%s (usa -force para sobrescribir)."
                % (CYAN, self.host, RESET, YELLOW, RESET, CYAN, target_conf, RESET)
            )

        raw_template = self._load_template(self.mode)
        virtual = raw_template % {
            "host": self.host,
            "mail": self.mail,
            "ssl_cert": self.ssl_cert,
            "ssl_key": self.ssl_key,
        }

        if self.proxy:
            virtual = self._inject_proxy(virtual)

        if not os.path.isdir(APACHE_SITES_AVAILABLE):
            os.makedirs(APACHE_SITES_AVAILABLE, 0755)

        with open(target_conf, "w") as final_fp:
            final_fp.write(virtual)

        if not os.path.exists(target_www):
            os.makedirs(target_www, 0755)

        proxy_info = (
            " + %sproxy%s (%s -> %s)" % (YELLOW, RESET, self.proxy_path, self.backend)
            if self.proxy
            else ""
        )
        return (
            "VirtualHost %s%s%s (%s%s%s%s) %sestablecido%s correctamente. "
            "Activalo con: %sa2ensite %s && systemctl reload apache2%s"
            % (
                CYAN,
                self.host,
                RESET,
                GREEN,
                self.mode,
                RESET,
                proxy_info,
                GREEN,
                RESET,
                CYAN,
                self.host,
                RESET,
            )
        )

    def __repr__(self):
        """Devuelve el resultado de la creacion del VirtualHost."""
        return self.create()


# - --  ---   ------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        prog="a2mkvhost",
        description="Configura dominios y VirtualHosts en Apache2 de forma rapida y estandarizada.",
        epilog="Because copying and pasting 000-default.conf in the 21st century should be a crime.",
    )

    # Modos mutuamente excluyentes
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "-normal",
        action="store_true",
        help="crea un VirtualHost HTTP (puerto 80).",
    )
    group.add_argument(
        "-both",
        action="store_true",
        help="crea un VirtualHost HTTP y HTTPS independientes (puertos 80 y 443).",
    )
    group.add_argument(
        "-ssl",
        action="store_true",
        help="crea un VirtualHost HTTPS (443) con redireccion permanente desde HTTP (80).",
    )

    parser.add_argument(
        "-sitio",
        metavar="site",
        required=True,
        help="nombre del dominio o sitio web (ej. ejemplo.com).",
    )
    parser.add_argument(
        "-email",
        metavar="mail",
        default="webmaster@localhost",
        help="email de contacto ServerAdmin (defecto: webmaster@localhost).",
    )
    parser.add_argument(
        "-cert",
        metavar="path",
        default=DEFAULT_SSL_CERT,
        help="ruta al certificado SSL SSLCertificateFile (defecto: snakeoil).",
    )
    parser.add_argument(
        "-key",
        metavar="path",
        default=DEFAULT_SSL_KEY,
        help="ruta a la clave privada SSLCertificateKeyFile (defecto: snakeoil).",
    )
    parser.add_argument(
        "-letsencrypt",
        action="store_true",
        help="usa automaticamente las rutas /etc/letsencrypt/live/<sitio>/{fullchain,privkey}.pem.",
    )
    parser.add_argument(
        "-proxy",
        action="store_true",
        help="activa la configuracion de reverse proxy en el VirtualHost.",
    )
    parser.add_argument(
        "-backend",
        metavar="url",
        default="http://127.0.0.1:8080",
        help="URL del servidor backend para -proxy (defecto: http://127.0.0.1:8080).",
    )
    parser.add_argument(
        "-proxy-path",
        metavar="path",
        default="/",
        help="ruta publica de montaje del proxy (defecto: /).",
    )
    parser.add_argument(
        "-force",
        action="store_true",
        help="sobrescribe el archivo .conf si el VirtualHost ya existe.",
    )
    parser.add_argument(
        "-version",
        action="version",
        version="%(prog)s 1.0",
    )

    args = parser.parse_args()

    if os.geteuid() != 0:
        sys.exit(
            "a2mkvhost [%sERROR%s]: este comando requiere privilegios de root."
            % (RED, RESET)
        )

    try:
        if args.normal:
            mode = "default"
        elif args.both:
            mode = "both"
        else:
            mode = "ssl"

        host_clean = args.sitio.lower().strip()
        if args.letsencrypt:
            ssl_cert = "/etc/letsencrypt/live/%s/fullchain.pem" % host_clean
            ssl_key = "/etc/letsencrypt/live/%s/privkey.pem" % host_clean
        else:
            ssl_cert = args.cert
            ssl_key = args.key

        vhost = VirtualHost(
            mode=mode,
            host=host_clean,
            mail=args.email,
            proxy=args.proxy,
            backend=args.backend,
            proxy_path=args.proxy_path,
            ssl_cert=ssl_cert,
            ssl_key=ssl_key,
            force=args.force,
        )
        print "a2mkvhost: %s" % vhost
    except (IOError, ValueError) as exc:
        sys.exit("a2mkvhost [%sERROR%s]: %s" % (RED, RESET, exc))
