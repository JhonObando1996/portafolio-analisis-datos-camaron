"""
estilo.py
Colores y configuración común de matplotlib para que todos los gráficos
se vean iguales: sobrios, legibles y guardados a 150 dpi.
"""

import matplotlib

matplotlib.use("Agg")  # genera imágenes sin abrir ventanas
import matplotlib.pyplot as plt  # noqa: E402

DPI = 150

# Paleta sobria: azul para lo importante, gris para el resto,
# rojo SOLO para señales de alerta (fuera de control / fuera de especificación).
AZUL = "#1f4e79"
AZUL_CLARO = "#8fb3d9"
GRIS = "#b4bcc5"
GRIS_OSCURO = "#555e68"
NARANJA = "#d9822b"
ROJO = "#c0392b"
VERDE = "#2e7d32"

ORDEN_PROCESOS = ["Entero", "Cola", "Pelado"]
ORDEN_TURNOS = ["Mañana", "Tarde", "Noche"]

plt.rcParams.update({
    "figure.dpi": 100,
    "savefig.dpi": DPI,
    "savefig.bbox": "tight",
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "legend.frameon": False,
})


def guardar(figura, ruta) -> None:
    """Guarda la figura a 150 dpi y libera la memoria."""
    figura.savefig(ruta, dpi=DPI)
    plt.close(figura)


def margen_superior(ax, proporcion: float = 0.22) -> None:
    """Agrega espacio libre arriba del gráfico para que la leyenda no tape datos."""
    abajo, arriba = ax.get_ylim()
    ax.set_ylim(abajo, arriba + (arriba - abajo) * proporcion)
