"""
Paso 7 del flujo: enviar el reporte por correo con el PDF adjunto.

Por defecto trabaja en MODO SIMULACIÓN: arma el correo completo y lo guarda como
archivo .eml en reportes/ (se puede abrir con Outlook o Thunderbird para verlo).
Solo envía de verdad si se ejecuta con --enviar y hay datos SMTP en el archivo .env.
"""

import logging
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

log = logging.getLogger("reporte")


class ErrorCorreo(Exception):
    """No se pudo enviar el correo (faltan datos SMTP o el servidor lo rechazó)."""


def construir_correo(config_correo, fecha, ruta_pdf, cuerpo):
    mensaje = EmailMessage()
    mensaje["Subject"] = config_correo["asunto"].format(fecha=fecha)
    mensaje["From"] = config_correo["remitente"]
    mensaje["To"] = ", ".join(config_correo["destinatarios"])
    mensaje.set_content(cuerpo)
    ruta_pdf = Path(ruta_pdf)
    mensaje.add_attachment(ruta_pdf.read_bytes(), maintype="application", subtype="pdf", filename=ruta_pdf.name)
    return mensaje


def cuerpo_correo(fecha, redaccion, avisos):
    """Texto corto del correo: lo esencial se lee sin abrir el PDF."""
    lineas = [f"Buenos días,", "", f"Adjunto el reporte de producción del {fecha}.", ""]
    lineas += [f"ATENCIÓN: {a}" for a in avisos]
    lineas += ["Observaciones principales:"] + [f"- {o}" for o in redaccion.observaciones[:3]]
    lineas += ["", "Este correo se generó automáticamente. " + redaccion.etiqueta]
    return "\n".join(lineas)


def guardar_eml(mensaje, carpeta, fecha):
    ruta = Path(carpeta) / f"correo_{fecha}.eml"
    ruta.write_bytes(bytes(mensaje))
    return ruta


def enviar_smtp(mensaje):
    """Envía usando los datos SMTP del .env (servidor con STARTTLS, puerto 587 normalmente)."""
    host, usuario, clave = os.getenv("SMTP_HOST"), os.getenv("SMTP_USUARIO"), os.getenv("SMTP_CLAVE")
    if not (host and usuario and clave):
        raise ErrorCorreo("faltan SMTP_HOST, SMTP_USUARIO o SMTP_CLAVE en el archivo .env")
    try:
        with smtplib.SMTP(host, int(os.getenv("SMTP_PUERTO", "587")), timeout=30) as servidor:
            servidor.starttls()
            servidor.login(usuario, clave)
            servidor.send_message(mensaje)
    except (smtplib.SMTPException, OSError) as error:
        raise ErrorCorreo(f"el servidor de correo respondió: {error}") from error


def enviar_reporte(mensaje, carpeta_reportes, fecha, simulacion=True):
    """Envía o simula. Devuelve (modo, ruta_eml). Si el envío real falla, deja el .eml igual."""
    if simulacion:
        ruta = guardar_eml(mensaje, carpeta_reportes, fecha)
        log.info("Modo simulación: el correo para %s se guardó en %s (no se envió).", mensaje["To"], ruta.name)
        return "simulacion", ruta
    try:
        enviar_smtp(mensaje)
        log.info("Correo enviado a %s.", mensaje["To"])
        return "enviado", None
    except ErrorCorreo as error:
        ruta = guardar_eml(mensaje, carpeta_reportes, fecha)
        log.error("No se pudo enviar el correo: %s. Se guardó una copia en %s para enviarla a mano.", error, ruta.name)
        return "fallido", ruta
