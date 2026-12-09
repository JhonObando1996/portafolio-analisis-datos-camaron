"""
causa_raiz.py
Herramientas de análisis de causa raíz: diagrama de Ishikawa (6M) y 5 porqués.

IMPORTANTE: el contenido de este módulo son HIPÓTESIS de trabajo, basadas
en cómo suele funcionar una planta camaronera. NO salen de los datos.
Los datos dicen DÓNDE está el problema (qué causa, qué línea, qué turno);
el Ishikawa y los 5 porqués ayudan a preguntar POR QUÉ, y se deben validar
en planta con operadores, supervisores, calidad y mantenimiento
(observación en el piso, "gemba", y datos adicionales).
"""

from pathlib import Path

import matplotlib.pyplot as plt

from estilo import AZUL, GRIS_OSCURO, ROJO, guardar

# Hipótesis 6M por causa de merma ----------------------------------------
ISHIKAWA = {
    "Cabeza rota": {
        "Mano de obra": ["Manipulación brusca al clasificar",
                         "Personal nuevo sin entrenamiento",
                         "Fatiga en turno noche"],
        "Método": ["Sin estándar de manipulación",
                   "Espera larga antes de procesar",
                   "Poco hielo en gavetas"],
        "Máquina": ["Rodillos de clasificadora desajustados",
                    "Caídas entre bandas transportadoras",
                    "Mantenimiento preventivo atrasado"],
        "Materia prima": ["Camarón con cabeza floja (cosecha tardía)",
                          "Transporte largo desde la camaronera",
                          "Llega a temperatura alta"],
        "Medición": ["Criterio de 'cabeza rota' no unificado",
                     "Causa anotada al final del turno",
                     "No se registra hora de cosecha"],
        "Medio ambiente": ["Sala de proceso caliente",
                           "Menor iluminación en la noche",
                           "Pisos y mesas con agua (golpes)"],
    },
    "Deshidratación": {
        "Mano de obra": ["Producto expuesto en pausas",
                         "No se repone hielo a tiempo",
                         "Rotación alta en turno noche"],
        "Método": ["Sin tiempo máximo de espera",
                   "Glaseo no estandarizado",
                   "Se descarga todo el camión de una vez"],
        "Máquina": ["Túnel de congelación sobre consigna",
                    "Puertas de cámara abiertas",
                    "Fallas de la máquina de hielo"],
        "Materia prima": ["Transporte largo sin hielo suficiente",
                          "Tallas pequeñas (más superficie)",
                          "Espera en recepción"],
        "Medición": ["Termómetros sin calibrar",
                     "No se mide temperatura del producto",
                     "Causa anotada al final del turno"],
        "Medio ambiente": ["Temperatura de sala alta",
                           "Corrientes de aire en la línea",
                           "Baja humedad en cámara"],
    },
}

# 5 porqués: cada respuesta se convierte en la siguiente pregunta ----------
CINCO_PORQUES = {
    "Cabeza rota": [
        ("¿Por qué hay tanta merma por cabeza rota?",
         "Porque muchas cabezas se desprenden durante la recepción y la clasificación."),
        ("¿Por qué se desprenden?",
         "Porque el camarón llega con la cabeza floja y además recibe golpes en la clasificadora."),
        ("¿Por qué llega con la cabeza floja?",
         "Porque pasa mucho tiempo entre la cosecha y el proceso, con poco hielo."),
        ("¿Por qué pasa tanto tiempo con poco hielo?",
         "Porque no hay un estándar de hielo por gaveta ni de tiempo máximo de espera en recepción."),
        ("¿Por qué no existe ese estándar?",
         "Porque nunca se midió el efecto del tiempo y la temperatura sobre la merma: "
         "no se registran la hora de cosecha ni la temperatura de llegada."),
    ],
    "Deshidratación": [
        ("¿Por qué hay tanta merma por deshidratación?",
         "Porque el camarón pierde agua (peso) entre la recepción y el empaque."),
        ("¿Por qué pierde agua?",
         "Porque queda expuesto al aire de la sala, sin hielo suficiente, durante las esperas."),
        ("¿Por qué hay esperas?",
         "Porque se acumulan gavetas en las mesas cuando la etapa siguiente está ocupada."),
        ("¿Por qué se acumulan gavetas?",
         "Porque la recepción descarga todo el camión de una vez, sin programar según la capacidad de cada línea."),
        ("¿Por qué no se programa?",
         "Porque no existe un estándar de tiempo máximo de espera ni se mide el tiempo entre etapas."),
    ],
}

CAUSA_RAIZ_HIPOTETICA = {
    "Cabeza rota": "Falta de estándar y de registro de tiempo y temperatura entre cosecha y proceso.",
    "Deshidratación": "Falta de estándar de tiempo máximo de espera y de hielo entre etapas.",
}


def dibujar_ishikawa(efecto: str, ruta: Path) -> None:
    """Dibuja un diagrama de Ishikawa (espina de pescado) con las 6M."""
    categorias = ISHIKAWA[efecto]
    fig, ax = plt.subplots(figsize=(20, 8.5))
    ax.set_xlim(0, 21)
    ax.set_ylim(0, 8)
    ax.axis("off")

    # Espina central y cabeza (efecto)
    ax.annotate("", xy=(18.2, 4), xytext=(1.0, 4),
                arrowprops=dict(arrowstyle="-|>", lw=3, color=GRIS_OSCURO))
    ax.text(19.6, 4, f"Merma por\n{efecto.lower()}", ha="center", va="center", fontsize=14,
            fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.6", facecolor=ROJO, edgecolor=ROJO))

    nombres = list(categorias)
    arriba, abajo = nombres[:3], nombres[3:]
    posiciones_x = [5.0, 10.5, 16.0]

    for fila, signo in ((arriba, 1), (abajo, -1)):
        for nombre, x_base in zip(fila, posiciones_x):
            # Espina diagonal: desde la categoría hasta la espina central
            x_ini, y_ini = x_base - 1.6, 4 + signo * 3.1
            ax.plot([x_ini, x_base], [y_ini, 4], color=AZUL, lw=2)
            ax.text(x_ini, y_ini + signo * 0.35, nombre, ha="center",
                    va="bottom" if signo > 0 else "top", fontsize=12, fontweight="bold",
                    color=AZUL)
            # Causas como "espinas" horizontales a lo largo de la diagonal
            for k, causa in enumerate(categorias[nombre]):
                t = (k + 1) / (len(categorias[nombre]) + 1)
                x = x_ini + (x_base - x_ini) * t
                y = y_ini + (4 - y_ini) * t
                ax.plot([x - 1.25, x], [y, y], color=GRIS_OSCURO, lw=0.8)
                ax.text(x - 1.3, y + 0.06, causa, ha="right", va="bottom", fontsize=8.5,
                        color=GRIS_OSCURO)

    ax.set_title(f"Diagrama de Ishikawa (6M) - causa principal: {efecto}\n"
                 "HIPÓTESIS a validar en planta con el personal, no conclusiones de los datos",
                 fontsize=13)
    guardar(fig, ruta)


def cinco_porques_markdown(efecto: str) -> str:
    """Devuelve los 5 porqués como tabla Markdown."""
    filas = ["| # | Pregunta | Respuesta (hipótesis) |", "|---|---|---|"]
    for i, (pregunta, respuesta) in enumerate(CINCO_PORQUES[efecto], start=1):
        filas.append(f"| {i} | {pregunta} | {respuesta} |")
    filas.append(f"\n**Causa raíz hipotética:** {CAUSA_RAIZ_HIPOTETICA[efecto]}")
    return "\n".join(filas)
