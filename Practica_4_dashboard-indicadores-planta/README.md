# Proyecto 4 · Dashboard de indicadores de planta

Dashboard web interactivo (Streamlit + Plotly) para que un jefe de planta vea **en 30 segundos** cómo va la producción de camarón y **dónde está el problema**.

Es la capa de visualización del portafolio: usa los datos validados del [Proyecto 1](../Practica_1_Limpieza-datos-produccion), opcionalmente la base PostgreSQL del [Proyecto 2](../Practica_2_Analisis-sql-produccion), y lleva al día a día las herramientas del [Proyecto 3](../Practica_3_Pareto-control-merma) (Pareto, gráficos de control, Cpk).

> ⚠️ **Datos sintéticos.** Todos los datos fueron generados por un script y **no provienen de ninguna empresa real**. Igual que en el proyecto 3, se ajustaron en un paso explícito y documentado ([`src/ajuste_datos.py`](src/ajuste_datos.py)) para que tengan patrones que mostrar. Las metas de merma son **supuestos**.

🔗 **Demo en línea:** *pendiente de publicar (ver [Publicación](#publicación-en-streamlit-community-cloud))*

---

## Problema

En la planta, los indicadores se arman a mano en Excel al final de la semana. Cuando el jefe de planta se entera de que una línea perdió más de lo normal, el problema ya lleva días. Además, cada persona calcula la merma a su manera.

## Para quién es y qué decisión ayuda a tomar

| Usuario | Pregunta que responde | Decisión |
|---|---|---|
| **Jefe de planta** | ¿Cómo vamos este mes frente al anterior? ¿Hay alguna línea en rojo? | Dónde enfocar la reunión diaria |
| **Supervisor de turno** | ¿Mi línea o mi turno pierden más que el resto? | Qué revisar en el piso hoy |
| **Mejora continua / calidad** | ¿El proceso es estable y capaz? ¿Qué causa concentra la merma? | Qué proyecto de mejora abrir |

---

## Capturas

**Resumen:** KPIs con variación contra el periodo anterior, semáforo por línea y alertas automáticas.
![Resumen](capturas/01_resumen.png)

**Producción:** diaria con promedio móvil de 7 días, por línea y turno, y mezcla de procesos y tallas.
![Producción](capturas/02_produccion.png)

**Merma:** Pareto, mapa de calor línea × turno, tendencia semanal y ranking de operadores dentro de cada proceso.
![Merma](capturas/03_merma.png)

**Control de proceso:** gráfico I-MR con reglas de Western Electric y Cpk explicado en una línea.
![Control de proceso](capturas/04_control_de_proceso.png)

**Calidad de datos:** resultado de la limpieza del proyecto 1.
![Calidad de datos](capturas/05_calidad_de_datos.png)

**Detalle de lotes:** tabla filtrable con los lotes fuera de meta resaltados y descarga en Excel o CSV.
![Detalle de lotes](capturas/06_detalle_de_lotes.png)

**En el celular**, las tarjetas se apilan y se leen sin hacer zoom:

<img src="capturas/07_resumen_celular.png" width="280">

---

## Indicadores y cómo se calculan

Todos los porcentajes son **ponderados por kg** (se suman los kg y luego se divide), para que un lote de 2.000 kg pese más que uno de 300 kg.

| Indicador | Fórmula |
|---|---|
| Rendimiento % | Σ kg procesados / Σ kg recibidos × 100 |
| Merma % | Σ kg merma / Σ kg recibidos × 100 |
| % lotes fuera de meta | lotes con merma % > meta de su proceso / total de lotes × 100 |
| Variación de kg y lotes | (actual − anterior) / anterior × 100 → en **%** |
| Variación de indicadores en % | actual − anterior → en **puntos porcentuales (pp)** |
| Periodo anterior | mismo número de días, justo antes del rango elegido (1–30 nov → 2–31 oct) |
| Meta de una línea (semáforo) | Σ (kg recibidos × meta del proceso) / Σ kg recibidos |
| Semáforo | 🔴 merma > meta · 🟡 a menos de 1 pp bajo la meta · 🟢 con 1 pp o más de holgura |
| Desvío línea × turno | promedio de (merma del lote − merma promedio de su proceso), en pp |
| Pareto | causas ordenadas por kg; "vitales" = las necesarias para llegar al 80 % |
| Límites I-MR | LC = x̄ ; LCS / LCI = x̄ ± 3·MR̄/1,128 ; LCS del rango = 3,267·MR̄ |
| Cpk | (meta − promedio) / (3 · MR̄/1,128) — solo límite superior: menos merma siempre es mejor |

**Metas de merma (supuestos, configurables en la barra lateral):** Entero 6 %, Cola 38 %, Pelado 48 %.

**Regla del análisis:** todo se compara **dentro del mismo proceso**. Pelado pierde ~46 % por naturaleza y Entero ~4 %. Por eso el mapa de calor, el ranking de operadores y el semáforo comparan contra el promedio o la meta de cada proceso.

---

## Arquitectura

```mermaid
flowchart LR
    A[Excel de producción<br/>con errores] -->|Proyecto 1<br/>limpieza con Python| B[reporte_calidad_datos.xlsx]
    B -->|Proyecto 2<br/>cargar_datos.py| C[(PostgreSQL<br/>vista v_lotes)]
    B -->|por defecto| D[src/datos.py<br/>caché de Streamlit]
    C -.->|opcional, si hay .env| D
    D --> E[src/ajuste_datos.py<br/>ajuste explícito]
    E --> F[src/filtros.py<br/>barra lateral]
    F --> G[src/indicadores.py<br/>cálculos puros]
    G --> H[src/graficos.py<br/>figuras Plotly]
    H --> I[app.py + pages/<br/>páginas del dashboard]
    G --> T[tests/<br/>pytest]
```

**Separación de responsabilidades:**

| Archivo | Responsabilidad | ¿Usa Streamlit? |
|---|---|---|
| `src/datos.py` | Leer Excel o PostgreSQL, con caché | Sí (`st.cache_data`) |
| `src/indicadores.py` | **Todos** los cálculos (KPIs, Pareto, I-MR, Cpk, alertas) | **No**, por eso se prueba con pytest |
| `src/graficos.py` | Convertir tablas en figuras de Plotly | No |
| `src/filtros.py` | Barra lateral compartida por todas las páginas | Sí |
| `app.py`, `pages/` | Ordenar y mostrar: no calculan nada | Sí |

---

## Cómo ejecutarlo localmente

**Requisitos:** Python 3.10 o superior.

```bash
cd Practica_4_dashboard-indicadores-planta
pip install -r requirements.txt
streamlit run app.py
```

Se abre en el navegador en <http://localhost:8501>.

**Opcional, leer desde PostgreSQL:** copia `.env.example` como `.env`, completa la contraseña y enciende la base del proyecto 2 (`docker compose up -d` en esa carpeta). Si la base no responde, el dashboard usa el Excel automáticamente. La barra lateral indica la fuente usada.

---

## Pruebas

```bash
pytest -v
```

14 pruebas sobre `src/indicadores.py`, con datos pequeños cuyo resultado se calcula a mano:

| Qué se prueba | Pruebas |
|---|---|
| Rendimiento y merma ponderados, y que sumen 100 % | 2 |
| Sin datos: devuelve "sin valor" en lugar de un error | 1 |
| Lotes fuera de meta según la meta de su proceso | 1 |
| Periodo anterior de igual duración y cálculo de variaciones | 3 |
| Límites de control I-MR y LCI nunca negativo | 2 |
| Reglas de Western Electric | 1 |
| Cpk con valores conocidos y su interpretación | 1 |
| Pareto: orden, acumulado y causas vitales | 1 |
| Semáforo por línea con meta ponderada | 1 |
| Formato de números en español (1.234,5) | 1 |

> Las pruebas ya encontraron un error real durante el desarrollo: la meta ponderada del semáforo se multiplicaba dos veces por 100, y todas las líneas salían siempre en verde.

---

## Publicación en Streamlit Community Cloud

1. Sube el proyecto a GitHub (el repositorio debe ser **público**).
2. Entra a <https://share.streamlit.io> e inicia sesión con tu cuenta de GitHub.
3. Clic en **Create app** → **Deploy a public app from GitHub**.
4. Completa:
   - **Repository:** `JhonObando1996/portafolio-analisis-datos-camaron`
   - **Branch:** `main`
   - **Main file path:** `Practica_4_dashboard-indicadores-planta/app.py`
   - **App URL:** elige un nombre, por ejemplo `indicadores-planta-camaron`
5. En **Advanced settings**, elige **Python 3.12**. No hace falta configurar secretos: en la nube el dashboard lee el Excel.
6. Clic en **Deploy**. La primera vez tarda unos minutos en instalar las librerías.
7. Copia el enlace (`https://indicadores-planta-camaron.streamlit.app`) y pégalo arriba, en "Demo en línea".

Cada `git push` a `main` actualiza la app automáticamente. Si la app no recibe visitas en varios días, Streamlit la "duerme"; se despierta con un clic en el botón que aparece.

---

## Estructura

```
Practica_4_dashboard-indicadores-planta/
├── app.py                       Navegación, filtros y página Resumen
├── pages/
│   ├── 1_Produccion.py
│   ├── 2_Merma.py
│   ├── 3_Control_de_proceso.py
│   ├── 4_Calidad_de_datos.py
│   └── 5_Detalle_de_lotes.py
├── src/
│   ├── datos.py                 Carga con caché (Excel o PostgreSQL)
│   ├── ajuste_datos.py          Ajuste explícito de datos sintéticos (del proyecto 3)
│   ├── indicadores.py           Cálculos puros, sin Streamlit
│   ├── graficos.py              Figuras de Plotly
│   └── filtros.py               Barra lateral compartida
├── tests/test_indicadores.py    14 pruebas con pytest
├── datos/reporte_calidad_datos.xlsx
├── capturas/                    Imágenes para este README
├── .streamlit/config.toml       Tema de colores sobrios
├── requirements.txt
├── pytest.ini
├── .env.example
└── .gitignore
```

---

## Tecnologías

- **Streamlit**: interfaz web en Python, navegación entre páginas, caché de datos
- **Plotly**: gráficos interactivos (zoom y detalle al pasar el mouse)
- **pandas / numpy**: cálculo de indicadores
- **SQLAlchemy + psycopg2**: lectura opcional desde PostgreSQL
- **pytest**: pruebas automáticas de los indicadores
- **openpyxl**: lectura del Excel y descarga de datos en Excel
