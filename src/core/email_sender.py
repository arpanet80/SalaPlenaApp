import smtplib
import ssl
import subprocess
import tempfile
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Tuple
from datetime import datetime


class EmailError(Exception):
    """Error en envio de correo."""
    pass


class EmailSender:
    """Envia correos institucionales via SMTP o PowerShell (NTLM implicito)."""

    def __init__(self, host: str, port: int, username: str, password: str,
                 use_tls: bool = True, from_name: str = ""):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.use_tls = use_tls
        self.from_name = from_name

    def _enviar_via_smtp(self, destinatarios: List[str], msg: MIMEMultipart) -> Tuple[bool, str]:
        """Intento 1: SMTP estandar."""
        server = smtplib.SMTP(self.host, self.port, timeout=30)
        server.ehlo()

        if self.use_tls and server.has_extn('starttls'):
            context = ssl.create_default_context()
            server.starttls(context=context)
            server.ehlo()

        if self.username and self.password:
            server.login(self.username, self.password)

        server.sendmail(self.username, destinatarios, msg.as_string())
        server.quit()
        return True, f"Correo enviado a {len(destinatarios)} destinatario(s) via SMTP"

    def _enviar_via_powershell(self, destinatarios: List[str], subject: str,
                                body_html: str, body_text: str) -> Tuple[bool, str]:
        """Intento 2: PowerShell con UseDefaultCredentials (NTLM implicito de Windows)."""
        from_addr = f"{self.from_name} <{self.username}>" if self.from_name else self.username
        to_addr = ";".join(destinatarios)

        # Script PowerShell que usa System.Net.Mail con NTLM implicito
        ps_script = f"""
$ErrorActionPreference = 'Stop'
try {{
    $message = New-Object System.Net.Mail.MailMessage(
        "{from_addr}",
        "{to_addr}",
        "{subject}",
        "{body_text}"
    )
    $message.IsBodyHtml = $true
    $message.Body = @"
{body_html}
"@
    $smtp = New-Object System.Net.Mail.SmtpClient("{self.host}", {self.port})
    $smtp.EnableSsl = $false
    $smtp.UseDefaultCredentials = $true
    $smtp.Send($message)
    Write-Output "OK"
}} catch {{
    Write-Output "ERROR: $($_.Exception.Message)"
}}
"""

        # Escribir script temporal
        fd, path = tempfile.mkstemp(suffix=".ps1")
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(ps_script)

            # Ejecutar PowerShell con bypass de politica
            result = subprocess.run(
                ["powershell.exe", "-ExecutionPolicy", "Bypass", "-File", path],
                capture_output=True,
                text=True,
                timeout=60
            )

            output = result.stdout.strip()
            if result.returncode != 0 or output.startswith("ERROR"):
                err = result.stderr.strip() or output
                raise EmailError(f"PowerShell fallo: {err}")

            return True, "Enviado via PowerShell (NTLM implicito / UseDefaultCredentials)"
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass

    def enviar_notificacion_sesion(self, destinatarios: List[str], titulo: str,
                                    fecha: str, url: str, password: str,
                                    documentos: List[str]) -> Tuple[bool, str]:
        """Envia correo de notificacion de nueva sesion a los Vocales."""

        if not self.host:
            return False, "Servidor SMTP no configurado"

        if not destinatarios:
            return False, "No hay destinatarios configurados"

        docs_list = "\n".join(f"<li>{doc}</li>" for doc in documentos)

        html_body = f"""<<html>
<body style="font-family: Arial, sans-serif; color: #2c3e50;">
<h2 style="color: #1a5276;">Tribunal Electoral Departamental de Potosi</h2>
<h3>Notificacion de Sala Plena</h3>
<p><strong>Titulo:</strong> {titulo}</p>
<p><strong>Fecha:</strong> {fecha}</p>
<div style="background-color: #eaf2f8; padding: 15px; border-radius: 5px; margin: 15px 0;">
<p><strong>Enlace de acceso:</strong><br>
<a href="{url}" style="color: #2874a6; font-size: 14px;">{url}</a></p>
<p><strong>Contrasena:</strong> <span style="font-family: monospace; background-color: #fff; padding: 3px 8px; border: 1px solid #bdc3c7;">{password}</span></p>
</div>
<p><strong>Documentos disponibles:</strong></p>
<ul>{docs_list}</ul>
<p style="font-size: 11px; color: #7f8c8d; margin-top: 30px;">
Este enlace expira automaticamente 10 dias despues de la fecha de sesion.<br>
Por favor no comparta este enlace fuera de Sala Plena.<br>
Para soporte tecnico, contacte al area de Infraestructura del TED Potosi.
</p>
</body></html>"""

        text_body = f"""TRIBUNAL ELECTORAL DEPARTAMENTAL DE POTOSI
Notificacion de Sala Plena

Titulo: {titulo}
Fecha: {fecha}

Enlace: {url}
Contrasena: {password}

Documentos:
{chr(10).join(f'- {doc}' for doc in documentos)}

Este enlace expira automaticamente 10 dias despues de la fecha de sesion."""

        subject = f"[Sala Plena] {titulo} - {fecha}"
        from_addr = f"{self.from_name} <{self.username}>" if self.from_name else self.username

        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = from_addr
        msg['To'] = ", ".join(destinatarios)
        msg['Date'] = datetime.now().strftime("%a, %d %b %Y %H:%M:%S %z")
        msg.attach(MIMEText(text_body, 'plain', 'utf-8'))
        msg.attach(MIMEText(html_body, 'html', 'utf-8'))

        # --- Intento 1: SMTP estandar ---
        try:
            return self._enviar_via_smtp(destinatarios, msg)
        except (smtplib.SMTPAuthenticationError, smtplib.SMTPNotSupportedError,
                smtplib.SMTPException, OSError) as e:
            # Si falla por auth o conexion, pasar a PowerShell
            pass

        # --- Intento 2: PowerShell (NTLM implicito) ---
        try:
            return self._enviar_via_powershell(destinatarios, subject, html_body, text_body)
        except EmailError as e:
            return False, str(e)
        except Exception as e:
            return False, f"Error inesperado en PowerShell: {e}"