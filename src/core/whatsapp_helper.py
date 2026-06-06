import webbrowser
import pyperclip
from typing import Optional
from datetime import datetime

class WhatsAppHelper:
    """Gestiona la notificacion via WhatsApp Web sin usar API."""

    def __init__(self, web_url: str = "https://web.whatsapp.com", template: str = ""):
        self.web_url = web_url
        # CAMBIO: Template sin backticks ni caracteres que interfieran con la deteccion
        # de numeros de telefono en WhatsApp. El numero 591XXXXXXXX debe aparecer limpio.
        self.template = template or (
            "*Sala Plena — TED Potosi*\n"
            "*{titulo}*\n"
            "Fecha: {fecha}\n\n"
            "🔗 Enlace de acceso:\n"
            "{url}\n\n"
            "🔐 Contrasena (mantener presionado para copiar):\n"
            "{password}\n\n"
            "Documentos disponibles para revision.\n"
            "Este enlace expira 10 dias despues de la fecha de sesion."
        )

    def generar_mensaje(self, titulo: str, fecha: str, url: str, password: str) -> str:
        """Genera el mensaje de WhatsApp con contrasena como numero detectable."""
        return self.template.format(
            titulo=titulo,
            fecha=fecha,
            url=url,
            password=password
        )

    def copiar_al_portapapeles(self, mensaje: str) -> bool:
        """Copia el mensaje completo al portapapeles del sistema."""
        try:
            pyperclip.copy(mensaje)
            return True
        except Exception:
            return False

    def abrir_whatsapp_web(self) -> bool:
        """Abre WhatsApp Web en el navegador predeterminado."""
        try:
            webbrowser.open(self.web_url, new=2)
            return True
        except Exception:
            return False

    def preparar_notificacion(self, titulo: str, fecha: str, url: str, password: str) -> dict:
        """Ejecuta el flujo completo de notificacion WhatsApp."""
        mensaje = self.generar_mensaje(titulo, fecha, url, password)

        resultado = {
            'mensaje_generado': True,
            'mensaje': mensaje,
            'portapapeles_ok': False,
            'navegador_abierto': False
        }

        resultado['portapapeles_ok'] = self.copiar_al_portapapeles(mensaje)
        resultado['navegador_abierto'] = self.abrir_whatsapp_web()

        return resultado

    def volver_a_copiar(self, titulo: str, fecha: str, url: str, password: str) -> bool:
        """Regenera y copia el mensaje nuevamente (por si se perdio del portapapeles)."""
        mensaje = self.generar_mensaje(titulo, fecha, url, password)
        return self.copiar_al_portapapeles(mensaje)