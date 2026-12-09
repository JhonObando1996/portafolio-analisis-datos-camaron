# Portafolio de análisis de datos · Planta procesadora de camarón 🦐

Proyectos prácticos de datos aplicados a **mejora continua** en una planta procesadora de camarón: limpieza y control de calidad de datos, modelado de bases de datos, análisis con SQL, herramientas Lean Six Sigma (DMAIC), un dashboard interactivo de indicadores y la automatización del reporte diario con inteligencia artificial.

> **Datos sintéticos.** Todos los datos fueron generados por un script con fines de práctica. No provienen de ninguna empresa real.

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

- La planta perdió el **28,9 %** de la materia prima en el periodo (sep–nov 2026), con un rendimiento de **71,1 %**.
- La merma depende sobre todo del **proceso**: Entero 4,0 %, Cola 35,1 % y Pelado 45,0 %. Por eso todo el análisis compara dentro del mismo proceso.
- Las líneas y los turnos se comportan casi igual (diferencias menores a 0,3 puntos porcentuales): la variación viene de lote a lote.
- No hay una causa dominante: hacen falta 5 de 6 causas para explicar el 80 % de la merma.
- En el proyecto 3, con datos ajustados de forma explícita para el ejercicio, dos causas explican el 77 % de la merma, la línea L3 en turno Noche pierde 2,9 puntos más que su proceso, y Cola y Pelado tienen un Cpk menor a 0,2.

- En el proyecto 5, el reporte automático muestra que parte de un aumento de la merma total viene de la **mezcla de productos** (ese día se procesó más Cola), no de que los procesos empeoraran. Comparar contra la meta ponderada evita una conclusión equivocada.

Cada proyecto tiene su propio README con el detalle y los pasos para ejecutarlo.
