# Sala Plena App - TED Potosí

Aplicación de escritorio para la gestión documental de sesiones de Sala Plena del Tribunal Electoral Departamental de Potosí (TED Potosí). Sincroniza documentos PDF con Nextcloud privado del OEP y notifica a los Vocales vía correo institucional y WhatsApp Web.

---

## 📋 Requisitos del Sistema

| Componente | Versión mínima |
|------------|---------------|
| Windows | 10/11 (64 bits) |
| Python | 3.11+ (solo desarrollo) |
| Red | Acceso a red institucional OEP |

---

## 🚀 Instalación para Usuarios Finales

### Opción A: Instalador (.exe)

1. Descargar `SalaPlena_Setup_v1.0.0.exe`
2. Ejecutar como Administrador
3. Se instalará en `C:\SalaPlenaApp`
4. Acceso directo en el escritorio

### Opción B: Ejecutable Portable

1. Descomprimir `SalaPlenaApp.zip` en `C:\SalaPlenaApp`
2. Ejecutar `SalaPlenaApp.exe`

---

## ⚙️ Configuración

Editar `C:\SalaPlenaApp\config\config.yaml`:

```yaml
nextcloud:
  url: "https://nube.oep.net"
  username: "usuario_nextcloud"
  password: "contrasena"
  user_id: "usuario_nextcloud"  # ID WebDAV (Configuraciones > WebDAV en Nextcloud)

email:
  smtp_host: "NALEXC002.oep.net"
  smtp_port: 25
  smtp_user: "paola.rodriguez@oep.org.bo"
  recipients:
    - "dante.ibanez@oep.org.bo"

paths:
  nextcloud_sync_folder: "C:\SalaPlenaApp\local"
```

---

## 🔧 Desarrollo

### 1. Clonar repositorio

```bash
git clone https://github.com/TEDPotosi/salaplena_app.git
cd salaplena_app
```

### 2. Crear entorno virtual

```bash
python -m venv venv
venv\Scriptsctivate
```

### 3. Instalar dependencias

```bash
pip install -r requirements-dev.txt
```

### 4. Configurar

```bash
copy config\config.yaml.example config\config.yaml
# Editar config.yaml con credenciales de prueba
```

### 5. Ejecutar

```bash
python src\main.py
```

### 6. Generar instalador

```bash
build.bat
```

---

## 📁 Estructura del Proyecto

```
salaplena_app/
├── assets/                 # Iconos e imágenes
├── config/
│   └── config.yaml.example # Plantilla de configuración
├── src/
│   ├── main.py             # Punto de entrada
│   ├── core/               # Lógica de negocio
│   │   ├── config_loader.py
│   │   ├── database.py
│   │   ├── logger.py
│   │   ├── nextcloud_client.py
│   │   ├── backup_manager.py
│   │   ├── email_sender.py
│   │   ├── whatsapp_helper.py
│   │   └── rotation_manager.py
│   ├── gui/                # Interfaz gráfica (PyQt6)
│   │   ├── login_dialog.py
│   │   ├── main_window.py
│   │   ├── session_form.py
│   │   ├── dashboard.py
│   │   └── notification_panel.py
│   └── utils/              # Utilidades
│       ├── crypto_utils.py
│       └── validators.py
├── tests/                  # Tests pytest
├── requirements.txt        # Dependencias de producción
├── requirements-dev.txt    # Dependencias de desarrollo
├── SalaPlenaApp.spec      # Configuración PyInstaller
├── setup.iss              # Script Inno Setup
└── build.bat              # Script de build automatizado
```

---

## 🔐 Credenciales de Acceso

| Usuario | Contraseña | Rol |
|---------|-----------|-----|
| `admin` | `Admin2026` | Administrador/Secretaría |

---

## 🌐 Flujo de Trabajo

```
1. Nueva Sesión
   ├── Seleccionar fecha, título y PDFs
   ├── Validar espacio en Nextcloud
   ├── Respaldo a red institucional (\10.51.15.91\SalaPlena)
   ├── Subir a Nextcloud + crear enlace compartido
   ├── Registrar en base de datos local
   ├── Enviar correo a Vocales (SMTP/Exchange)
   └── Preparar mensaje WhatsApp (portapapeles)

2. Dashboard
   ├── Estadísticas de sesiones
   ├── Monitoreo de espacio en Nextcloud
   └── Rotación manual de archivos antiguos

3. Notificaciones
   ├── Ver última sesión publicada
   ├── Copiar mensaje WhatsApp nuevamente
   └── Confirmar envío manual
```

---

## 🛠️ Stack Tecnológico

| Capa | Tecnología |
|------|-----------|
| Lenguaje | Python 3.11+ |
| GUI | PyQt6 |
| Base de datos | SQLite3 |
| HTTP/APIs | requests |
| Portapapeles | pyperclip |
| Empaquetado | PyInstaller |
| Instalador | Inno Setup |

---

## 📞 Soporte

- **Área de Infraestructura** - TED Potosí
- Email: infraestructura@oep.org.bo

---

## 📄 Licencia

Propiedad del **Tribunal Electoral Departamental de Potosí - OEP Bolivia**.
Uso exclusivo para fines institucionales.
