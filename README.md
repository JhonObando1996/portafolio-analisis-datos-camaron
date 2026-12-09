# Portafolio de análisis de datos · Planta procesadora de camarón 🦐

Proyectos prácticos de datos aplicados a **mejora continua** en una planta procesadora de camarón: limpieza y control de calidad de datos, modelado de bases de datos, análisis con SQL, herramientas Lean Six Sigma (DMAIC), un dashboard interactivo de indicadores y la automatización del reporte diario con inteligencia artificial.

> **Datos sintéticos.** Todos los datos fueron generados por un script con fines de práctica. No provienen de ninguna empresa real.

## Para qué puesto es y qué demuestra

Preparé este portafolio para postular a **Trainee de Mejora Continua** en una planta procesadora de camarón. Cada requisito del puesto tiene al menos un proyecto que lo demuestra:

| Requisito del puesto | Dónde se ve | Ejemplo concreto |
|---|---|---|
| Apoyar proyectos de **mejora de procesos** | Proyecto 3 | Ciclo DMAIC completo sobre la merma: Pareto, gráficos de control, Cpk, Ishikawa, 5 porqués e informe A3 con propuestas |
| Apoyar proyectos de **automatización** | Proyectos 1 y 5 | Limpieza de datos con 17 reglas automáticas; reporte diario que se arma y se envía solo a las 7:00 |
| Uso de herramientas de **inteligencia artificial** | Proyecto 5 | La IA redacta las observaciones solo con indicadores, con verificación de números contra alucinaciones y respaldo sin IA |
| **Indicadores** y seguimiento de la operación | Proyectos 2 y 4 | 12 consultas SQL de KPIs; dashboard con semáforo por línea y alertas automáticas |
| **Calidad de los datos** antes de decidir | Proyectos 1, 2 y 5 | Reglas que corrigen lo seguro y separan lo dudoso, con trazabilidad de cada cambio |
| **Documentar y comunicar** con claridad | Todos | Un README por proyecto pensado para quien no programa, informe A3 para el jefe de planta y reporte PDF de 2 páginas |
| Trabajo **verificable** | Proyectos 4 y 5 | 43 pruebas automáticas con pytest: las fórmulas y el flujo completo se comprueban solos |

## Proyectos

| # | Proyecto | Qué hace | Tecnologías |
|---|---|---|---|
| 1 | [Limpieza y control de calidad de datos](Practica_1_Limpieza-datos-produccion) | Detecta y corrige errores en el registro de producción con 17 reglas de calidad. De 1.230 filas deja 1.097 limpias (90,7 % utilizables) y envía el resto a revisión con trazabilidad. | Python, pandas, openpyxl |
| 2 | [Base de datos y análisis con SQL](Practica_2_Analisis-sql-produccion) | Modelo relacional normalizado con reglas de calidad dentro de la base (CHECK, FK) y 12 consultas de análisis: Pareto de causas, tendencias, ranking de operadores, lotes anómalos. | PostgreSQL, SQL, Docker, SQLAlchemy |
| 3 | [Análisis de merma con mejora continua](Practica_3_Pareto-control-merma) | Ciclo DMAIC: Pareto, gráficos de control I-MR y X̄-R con reglas de Western Electric, capacidad de proceso (Cpk), Ishikawa, 5 porqués e informe A3 para el jefe de planta. | Python, matplotlib, scipy, Jupyter |
| 4 | [Dashboard de indicadores de planta](Practica_4_dashboard-indicadores-planta) | Dashboard web interactivo para el jefe de planta: KPIs con variación contra el periodo anterior, semáforo por línea, alertas automáticas, Pareto, gráfico de control y descarga de datos. 14 pruebas con pytest. | Streamlit, Plotly, pytest |
| 5 | [Reporte diario automatizado con IA](Practica_5_Automatizacion-reportes-ia) | Junta los Excel de los 3 turnos, valida, calcula KPIs contra la meta y los últimos 7 días, genera un PDF y lo envía por correo. La IA (API de Claude) redacta las observaciones solo a partir de indicadores, con verificación de números contra alucinaciones y un respaldo sin IA: funciona sin costo. Programable a las 7:00. 29 pruebas. | Python, Claude API, Jinja2, pytest |

## Flujo entre proyectos

```mermaid
flowchart LR
    A[Excel de producción<br/>con errores] --> B[Proyecto 1<br/>Limpieza con Python]
    B --> C[reporte_calidad_datos.xlsx<br/>hoja datos_limpios]
    C --> D[Proyecto 2<br/>PostgreSQL]
    D --> E[12 consultas SQL<br/>resultados en CSV]
    D --> F[Proyecto 3<br/>DMAIC: Pareto, SPC, Cpk]
    C --> F
    F --> G[Informe A3<br/>y propuestas de mejora]
    C --> H[Proyecto 4<br/>Dashboard Streamlit]
    D -.-> H
    B -. mismas reglas .-> I[Proyecto 5<br/>Reporte diario con IA]
    J[Excel de cada turno] --> I
    I --> K[PDF + correo<br/>cada mañana]
```

## Hallazgos clave

- La planta perdió el **28,9 %** de la materia prima en el periodo (sep–nov 2026): de 1.315.673 kg recibidos se obtuvieron 935.490 kg, un rendimiento de **71,1 %**.
- La merma depende sobre todo del **proceso**: Entero 4,0 %, Cola 35,1 % y Pelado 45,0 %. Por eso todo el análisis compara dentro del mismo proceso.
- Las líneas y los turnos se comportan casi igual (diferencias menores a 0,3 puntos porcentuales): la variación viene de lote a lote.
- No hay una causa dominante: hacen falta 5 de 6 causas para explicar el 80 % de la merma.
- En el proyecto 2, la base de datos señala focos concretos para investigar: **34 lotes** superan el promedio + 2σ de su proceso, y **25 lotes** (9.712 kg) no tienen causa de merma registrada. Corregir ese registro es una mejora rápida y barata.
- También en el proyecto 2: en Pelado, el operador con más merma está **4,6 puntos** sobre el de menor merma: una brecha para revisar con capacitación y estandarización.
- En el proyecto 3, con datos ajustados de forma explícita para el ejercicio, dos causas explican el 77 % de la merma, la línea L3 en turno Noche pierde 2,9 puntos más que su proceso, y Cola y Pelado tienen un Cpk menor a 0,2.
- En el proyecto 4 (con los mismos datos ajustados del proyecto 3), el dashboard muestra que de octubre a noviembre la merma bajó **0,5 puntos**, hasta 30,1 %. Aun así, el **22,2 %** de los lotes quedó fuera de meta y Pelado tiene un Cpk de **0,15**: con su variación actual no puede cumplir la meta de forma estable.
- En el proyecto 5, el reporte automático muestra que parte de un aumento de la merma total viene de la **mezcla de productos** (ese día se procesó más Cola), no de que los procesos empeoraran. Comparar contra la meta ponderada evita una conclusión equivocada.

## Cómo ejecutar los proyectos

**Requisitos:** Python 3.10 o superior. Para el proyecto 2 también hace falta Docker Desktop.

```bash
git clone https://github.com/JhonObando1996/portafolio-analisis-datos-camaron.git
cd portafolio-analisis-datos-camaron
```

Cada proyecto se instala por separado con `pip install -r requirements.txt` dentro de su carpeta:

| # | Comando principal | Resultado |
|---|---|---|
| 1 | `python src/generar_datos.py` y luego `python src/limpieza_calidad.py` | Excel con datos limpios, filas en revisión y registro de incidencias |
| 2 | `docker compose up -d`, luego `python src/cargar_datos.py` y `python src/exportar_resultados.py` | Base PostgreSQL con pgAdmin y 12 consultas exportadas a CSV |
| 3 | `python src/main.py` | Gráficos de Pareto, control y capacidad, e informe A3 |
| 4 | `streamlit run app.py` | Dashboard en el navegador (`http://localhost:8501`) |
| 5 | `python src/simular_turnos.py --reiniciar` y luego `python src/main.py --todas` | Reportes PDF diarios y correos `.eml` de ejemplo |

**Orden sugerido:** los proyectos 3, 4 y 5 funcionan solos con los archivos incluidos en cada carpeta. Los proyectos 3 y 4 pueden leer también de la base del proyecto 2 si está encendida; si no lo está, usan el Excel automáticamente.

**Claves y costos:** solo el proyecto 2 pide crear un `.env` (copiando `.env.example`), con las contraseñas que tú elijas para la base local. Los archivos `.env` nunca se suben a GitHub. Ningún proyecto tiene costo: la IA del proyecto 5 viene apagada.

## Tecnologías

| Área | Herramientas | Proyectos |
|---|---|---|
| Lenguaje y análisis de datos | Python, pandas, numpy | 1-5 |
| Excel | openpyxl (lectura, escritura y formato) | 1, 2, 4, 5 |
| Bases de datos | PostgreSQL 16, SQL (CHECK, FK, vistas, CTE, funciones de ventana), SQLAlchemy | 2, 3, 4 |
| Infraestructura | Docker Compose, pgAdmin | 2 |
| Estadística y mejora continua | scipy, gráficos de control I-MR y X̄-R, Cpk, Pareto, DMAIC, A3 | 3 |
| Visualización | matplotlib, Plotly, Jupyter | 3, 4, 5 |
| Dashboard web | Streamlit | 4 |
| Inteligencia artificial | API de Claude (anthropic), salida JSON con esquema, verificación de números | 5 |
| Reportes y automatización | Jinja2, xhtml2pdf, smtplib, logging, Programador de tareas de Windows y cron | 5 |
| Calidad del código | pytest (43 pruebas), configuración en YAML y `.env` | 4, 5 |
| Control de versiones | Git y GitHub | Todos |

Cada proyecto tiene su propio README con el detalle y los pasos para ejecutarlo.
