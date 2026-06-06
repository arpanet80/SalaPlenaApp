import secrets
import string

def generar_password(longitud: int = 12, usar_simbolos: bool = False) -> str:
    """Genera una contrasena segura aleatoria."""
    caracteres = string.ascii_letters + string.digits
    if usar_simbolos:
        caracteres += "!@#$%^&*-_+="

    return ''.join(secrets.choice(caracteres) for _ in range(longitud))

def generar_password_numerico_bolivia(digitos: int = 8) -> str:
    """Genera una contrasena numerica tipo telefono boliviano para WhatsApp.
    
    Formato: 591 + 8 digitos (ej: 59171234567).
    WhatsApp detecta esto como numero de telefono clickeable.
    
    Args:
        digitos: Cantidad de digitos despues del 591 (default 8, como celular BO)
    
    Returns:
        Contrasena numerica de 11 digitos: 591XXXXXXXX
    """
    # 591 = codigo Bolivia. 8 digitos = formato celular boliviano (7XX XXX XX)
    numeros = string.digits
    sufijo = ''.join(secrets.choice(numeros) for _ in range(digitos))
    return f"591{sufijo}"

def generar_nombre_carpeta(fecha: str, titulo: str) -> str:
    """Genera el nombre normalizado de la carpeta de sesion."""
    titulo_limpio = titulo.strip()
    titulo_limpio = titulo_limpio.replace(' ', '_')
    titulo_limpio = ''.join(c for c in titulo_limpio if c.isalnum() or c in '_-')
    return f"{fecha}_{titulo_limpio}"