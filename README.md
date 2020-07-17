# Apache2 VirtualHost Generator (`a2mkvhost`)

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg?style=flat-square)
![Year](https://img.shields.io/badge/Year-2020-lightgrey.svg?style=flat-square)
![License](https://img.shields.io/badge/License-GPLv3-green.svg?style=flat-square)

> _"Because life is too short to fight with Apache closing tags."_

Herramienta CLI para Linux escrita en **Python 3.8+** que automatiza la creación, activación (`a2ensite`) y recarga (`systemctl reload apache2`) de ficheros `VirtualHost` en Apache2 componiendo dos plantillas base (`default.conf` y `ssl.conf`), con soporte para redirección HTTP->HTTPS, certificados SSL / Let's Encrypt y _Reverse Proxy_ (WebSockets y `X-Forwarded-Proto`).

_(Nota: La versión inicial v1.0 `a2mkvhost.py` escrita en Python 2.7 se conserva en la rama [`legacy`](<..(../../tree/legacy)>).)_

---

## Estructura del repositorio

```text
python.apache2-a2mkvhost/
├── templates/
│   ├── default.conf          # Plantilla base VirtualHost HTTP (:80)
│   └── ssl.conf              # Plantilla base VirtualHost HTTPS (:443)
├── a2mkvhost.py
├── LICENSE
└── README.md
```

---

## Uso

### Requisitos

- **Python 3.8** o superior
- **Apache 2.4** (`apache2`) con los módulos necesarios habilitados:
  ```bash
  # Para modos SSL (--ssl / --both)
  a2enmod ssl

  # Para modo Reverse Proxy (--proxy)
  a2enmod proxy proxy_http proxy_wstunnel headers rewrite
  ```
- Privilegios de superusuario (**`root`** / `sudo`)

### Instalación

```bash
mkdir -p /opt/a2mkvhost
cp -r a2mkvhost.py templates/ /opt/a2mkvhost/
chmod +x /opt/a2mkvhost/a2mkvhost.py
ln -sf /opt/a2mkvhost/a2mkvhost.py /usr/local/bin/a2mkvhost
```

### Ejemplos de ejecución

```bash
# Crear un VirtualHost HTTP estándar
sudo a2mkvhost --normal --sitio proyecto.local --email admin@proyecto.local

# Crear un VirtualHost HTTPS con Let's Encrypt, redirección 301 desde HTTP y activación
sudo a2mkvhost --ssl --sitio ejemplo.com --letsencrypt --redirect --enable

# Crear un VirtualHost con Reverse Proxy hacia Node/Sails (puerto 1337 por defecto)
sudo a2mkvhost --ssl --sitio https://ejemplo.com --letsencrypt --redirect --proxy --enable

# Exponer un backend en un puerto y subruta personalizados (/api -> :3000)
sudo a2mkvhost --normal --sitio ejemplo.com --proxy 3000 --proxy-path /api --enable
```

### Parámetros

| Parámetro                            | Descripción                                                                                          |
| :----------------------------------- | :--------------------------------------------------------------------------------------------------- |
| `-normal`, `--normal`                | Crea un `VirtualHost` HTTP en el puerto `80` (`templates/default.conf`).                             |
| `-ssl`, `--ssl`                      | Crea un `VirtualHost` HTTPS en el puerto `443` (`templates/ssl.conf`).                               |
| `-both`, `--both`                    | Combina `default.conf` (`80`) y `ssl.conf` (`443`) en un único fichero.                              |
| `-sitio`, `--sitio <DOMINIO>`        | **(Obligatorio)** Nombre del dominio a configurar.                                                   |
| `-email`, `--email <MAIL>`           | Email de contacto `ServerAdmin` (por defecto `webmaster@localhost`).                                 |
| `-cert`, `--cert <PATH>`             | Ruta al certificado SSL `SSLCertificateFile` (por defecto `ssl-cert-snakeoil.pem`).                  |
| `-key`, `--key <PATH>`               | Ruta a la clave privada `SSLCertificateKeyFile` (por defecto `ssl-cert-snakeoil.key`).               |
| `-letsencrypt`, `--letsencrypt`      | Configura automáticamente `/etc/letsencrypt/live/<dominio>/{fullchain,privkey}.pem`.                 |
| `-redirect`, `--redirect`            | Añade un bloque `VirtualHost *:80` con `Redirect permanent / https://<dominio>/` (solo con `--ssl`). |
| `-proxy`, `--proxy [PUERTO]`         | Activa _Reverse Proxy_ hacia `127.0.0.1:PUERTO` (puerto `1337` si se omite).                         |
| `-proxy-path`, `--proxy-path <RUTA>` | Ruta pública donde se montará el proxy (por defecto `/`).                                            |
| `-enable`, `--enable`                | Ejecuta `a2ensite` y `systemctl reload apache2` automáticamente tras crear el sitio.                 |
| `-force`, `--force`                  | Sobrescribe el fichero `.conf` en `sites-available/` si ya existía previamente.                      |
| `-version`, `--version`              | Muestra la versión del programa (`2.0.0`).                                                           |
| `-h`, `--help`                       | Muestra la ayuda y las opciones disponibles.                                                         |

---

## Autoría y Licencia

Desarrollado por **Jorge Antonio Rey de Piño** (2019–2020).  
Distribuido bajo la licencia **[GNU General Public License v3.0 (GPL-3.0)](LICENSE)**.
