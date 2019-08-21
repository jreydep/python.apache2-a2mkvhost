# Apache2 VirtualHost Generator (`a2mkvhost`)

![Python](https://img.shields.io/badge/Python-2.7-blue.svg?style=flat-square)
![Year](https://img.shields.io/badge/Year-2019-lightgrey.svg?style=flat-square)
![License](https://img.shields.io/badge/License-GPLv3-green.svg?style=flat-square)

> _"Because life is too short to fight with Apache closing tags."_

Herramienta CLI para Linux que automatiza la creación de ficheros de configuración `VirtualHost` en `/etc/apache2/sites-available/` y su correspondiente directorio raíz en `/var/www/` a partir de plantillas estandarizadas para HTTP, HTTPS con redirección permanente, modo mixto HTTP+HTTPS, certificados SSL personalizados o Let's Encrypt y soporte avanzado de _Reverse Proxy_ (cabeceras `X-Forwarded-Proto` y WebSockets).

---

## Estructura del repositorio

```text
python.apache2-a2mkvhost/
├── templates/
│   ├── both.conf             # Plantilla dual HTTP + HTTPS (:80 y :443)
│   ├── default.conf          # Plantilla VirtualHost HTTP (:80)
│   ├── proxy.conf            # Bloque Reverse Proxy con soporte WebSockets
│   └── ssl.conf              # Plantilla VirtualHost HTTPS (:443) con redirección
├── a2mkvhost.py
├── LICENSE
└── README.md
```

---

## Uso

### Requisitos

- **Python 2.7**
- **Apache 2.4** (`apache2`)
- Módulos de Apache habilitados según el modo elegido:
  ```bash
  # Para modos SSL (-ssl / -both)
  a2enmod ssl

  # Para modo Reverse Proxy (-proxy)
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
a2mkvhost -normal -sitio ejemplo.com -email admin@ejemplo.com

# Crear un VirtualHost HTTPS (443) con certificados de Let's Encrypt
a2mkvhost -ssl -sitio ejemplo.com -letsencrypt

# Crear un VirtualHost con Reverse Proxy hacia un servicio interno
a2mkvhost -ssl -sitio https://ejemplo.com -letsencrypt -proxy -backend http://127.0.0.1:3000

# Exponer un backend únicamente bajo una subruta (/api)
a2mkvhost -ssl -sitio ejemplo.com -proxy -proxy-path /api -backend http://127.0.0.1:8080
```

### Parámetros

| Parámetro            | Descripción                                                                                                       |
| :------------------- | :---------------------------------------------------------------------------------------------------------------- |
| `-normal`            | Genera un `VirtualHost` estándar en el puerto `80` (`templates/default.conf`).                                    |
| `-ssl`               | Genera un `VirtualHost` en el puerto `443` con redirección `301` desde el puerto `80` (`templates/ssl.conf`).     |
| `-both`              | Genera bloques independientes para HTTP (`80`) y HTTPS (`443`) (`templates/both.conf`).                           |
| `-sitio <site>`      | **(Obligatorio)** Nombre de dominio del `VirtualHost` a crear.                                                    |
| `-email <mail>`      | Dirección de contacto `ServerAdmin` (por defecto `webmaster@localhost`).                                          |
| `-cert <path>`       | Ruta al certificado SSL `SSLCertificateFile` (por defecto `ssl-cert-snakeoil.pem`).                               |
| `-key <path>`        | Ruta a la clave privada `SSLCertificateKeyFile` (por defecto `ssl-cert-snakeoil.key`).                            |
| `-letsencrypt`       | Configura automáticamente las rutas `/etc/letsencrypt/live/<sitio>/{fullchain,privkey}.pem`.                      |
| `-proxy`             | Inyecta las directivas de _Reverse Proxy_, cabeceras `X-Forwarded` y soporte WebSockets (`templates/proxy.conf`). |
| `-backend <url>`     | URL del servidor destino para `-proxy` (por defecto `http://127.0.0.1:8080`).                                     |
| `-proxy-path <path>` | Ruta pública donde se montará el proxy (por defecto `/`).                                                         |
| `-force`             | Sobrescribe el archivo `.conf` en `sites-available/` si ya existía previamente.                                   |
| `-version`           | Muestra la versión del programa (`1.0`).                                                                          |
| `-h`, `--help`       | Muestra la ayuda y las opciones disponibles.                                                                      |

---

## Autoría y Licencia

Desarrollado por **Jorge Antonio Rey de Piño** en 2019.  
Distribuido bajo la licencia **[GNU General Public License v3.0 (GPL-3.0)](LICENSE)**.
