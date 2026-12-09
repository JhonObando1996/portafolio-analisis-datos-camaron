# Reporte diario de producción automatizado con IA

Automatización del reporte de producción de una planta procesadora de camarón. El programa junta los Excel de los 3 turnos, valida los datos, calcula los indicadores, arma un PDF de 2 páginas y lo envía por correo. La IA (API de Claude) se usa para redactar las observaciones del día, con controles para que no invente datos.

> **Datos sintéticos.** Todos los datos son inventados con fines de práctica y no pertenecen a ninguna empresa. En una empresa real, **antes de enviar cualquier información a un servicio de IA externo hay que revisar la política de datos de la empresa** y contar con la aprobación de las áreas responsables.

**Funciona sin costo y sin API key.** La IA viene apagada en `config.yaml`, y las observaciones las escribe un respaldo automático basado en reglas. Cualquiera puede clonar el repositorio y probar todo el flujo.

---

## Problema

Cada mañana alguien hace este trabajo a mano:

1. Buscar los Excel de los turnos Mañana, Tarde y Noche.
2. Copiarlos en un solo archivo y revisar errores de digitación: turnos escritos de distintas formas, pesos como texto, mermas que no cuadran, filas duplicadas…
3. Calcular kilos, rendimiento y merma por proceso, línea y turno, y compararlos con la meta y con los días anteriores.
4. Armar el reporte, escribir los comentarios y enviarlo por correo.

**Estimación (supuesto):** 45 a 60 minutos diarios, unas 200 horas al año. Además, al copiar y pegar se cuelan errores: fórmulas que no se arrastraron, un turno que no se incluyó, un promedio de porcentajes en lugar de un promedio ponderado.

## Solución

Un programa en Python que hace todo en **unos 2 segundos** y deja registro de cada paso:

```
python src/main.py --fecha 2026-11-30
```

| Paso | Qué hace | Archivo |
|---|---|---|
| 1. Buscar | Encuentra los Excel del día en `entrada/`. Si falta un turno **no falla**: lo avisa en el reporte | [consolidar.py](src/consolidar.py) |
| 2. Validar | Corrige lo seguro, separa lo dudoso y cuenta las incidencias (reglas R01-R19, basadas en el proyecto 1) | [validar.py](src/validar.py) |
| 3. Indicadores | Kg, rendimiento, merma por proceso, línea y turno; comparación con la meta y con los últimos 7 días; top 3 causas; lotes fuera de meta | [indicadores.py](src/indicadores.py) |
| 4. Gráficos | 3 gráficos con matplotlib (el rojo solo marca lo que está mal) | [graficos.py](src/graficos.py) |
| 5. Observaciones | IA con verificación de números, o respaldo sin IA | [redactor_ia.py](src/redactor_ia.py) |
| 6. PDF | Plantilla HTML con Jinja2, convertida a PDF | [generar_pdf.py](src/generar_pdf.py), [reporte.html](plantillas/reporte.html) |
| 7. Correo | Correo con el PDF adjunto. Por defecto **simulación**: lo guarda como `.eml` | [enviar_correo.py](src/enviar_correo.py) |
| 8. Cierre | Mueve los Excel a `procesados/`, guarda el histórico y escribe el log | [main.py](src/main.py) |

## Diagrama del flujo

```mermaid
flowchart TD
    A[Excel de cada turno<br/>entrada/] --> B[Consolidar<br/>¿falta algún turno?]
    B --> C[Validar<br/>corregir · separar · contar]
    C -->|filas dudosas| R[En revisión<br/>no entran a los indicadores]
    C --> D[Indicadores del día<br/>vs meta y vs 7 días]
    H[(Histórico de<br/>días anteriores)] --> D
    D --> E[Gráficos]
    D --> J[JSON solo con indicadores]
    J --> K{¿IA activada<br/>y con API key?}
    K -->|sí| L[API de Claude]
    L --> M{¿JSON válido y<br/>números verificados?}
    M -->|sí| O[Observaciones IA]
    M -->|no| P[Respaldo por reglas]
    K -->|no| P
    O --> F[PDF 2 páginas]
    P --> F
    E --> F
    F --> G[Correo con PDF<br/>o archivo .eml]
    G --> Z[Mover Excel a procesados/<br/>guardar histórico · log]
```

## Captura del PDF generado

PDF de ejemplo completo: [ejemplos/reporte_produccion_2026-11-30.pdf](ejemplos/reporte_produccion_2026-11-30.pdf). También están el [correo .eml](ejemplos/correo_2026-11-30.eml) y el [log](ejemplos/reporte_2026-11-30.log) de esa ejecución.

![Página 1 del reporte](capturas/reporte_pagina_1.png)

<details>
<summary>Página 2: calidad de datos</summary>

![Página 2 del reporte](capturas/reporte_pagina_2.png)
</details>

En el ejemplo, el reporte detecta varias cosas por sí solo:

- **Pelado sobre su meta:** 49,2 % de merma contra una meta de 48,0 %, y 3,3 puntos más que su promedio de 7 días.
- **Efecto mezcla:** la merma total subió 5,1 puntos, pero buena parte se explica porque ese día se procesó más Cola, no porque los procesos empeoraran. La merma esperada según lo procesado subió 4,5 puntos.
- **Calidad de datos:** se corrigieron 5 errores de digitación, se eliminó 1 fila duplicada y 1 lote quedó en revisión porque su peso procesado es mayor que el recibido.

## Cómo se usa la IA de forma segura

| Riesgo | Control en este proyecto |
|---|---|
| Enviar datos sensibles | A la IA se le envía **solo un JSON con indicadores ya calculados**: totales, porcentajes, top 3 causas y lotes fuera de meta. Nunca la tabla de lotes, ni nombres, ni operadores. |
| Que invente números (alucinación) | Se extraen todos los números del texto de la IA y se comprueba que existan en el JSON, aceptando solo el redondeo (por ejemplo, "34 %" para 33,9). Si un número no existe, **esa observación se descarta y se registra en el log**. |
| Que invente causas | El prompt del sistema prohíbe inventar causas y obliga a decir cuando algo no se puede concluir. Las causas se presentan como "registradas por el operador", no como causas raíz. |
| Respuesta con formato incorrecto | Se pide JSON con un esquema fijo (`observaciones`, `acciones`) y se valida: de 3 a 5 observaciones y 1 o 2 acciones. |
| Que la IA falle o no esté disponible | Sin API key, sin conexión, con error de la API o si quedan menos de 2 observaciones válidas → **respaldo automático por reglas**. El reporte siempre sale. |
| No saber quién escribió el texto | El PDF y el correo indican si las observaciones las redactó la IA (y cuántas se descartaron) o el respaldo automático. |
| Costos inesperados | La IA viene apagada. Solo usa la clave del `.env`, nunca otras credenciales del equipo. Al procesar días atrasados (`--todas`) solo se usa en el más reciente. El log registra los tokens y el costo de cada llamada. |

El prompt del sistema está en [redactor_ia.py](src/redactor_ia.py) (`PROMPT_SISTEMA`). Un ejemplo de lo que hace la verificación:

```
IA:  "La merma de Pelado fue 49,2 %, 1,2 puntos sobre su meta."  → 49,2 y 1,2 están en el JSON → se acepta
IA:  "La línea L3 tuvo 61,3 % de merma en el turno Noche."       → 61,3 no existe   → se descarta y se registra en el log
```

## Cómo ejecutarlo

Requisitos: Python 3.10 o superior.

```bash
cd Practica_5_Automatizacion-reportes-ia
pip install -r requirements.txt

# 1. Generar Excel de prueba (15 días; el 2026-11-28 falta a propósito el turno Noche)
python src/simular_turnos.py --reiniciar

# 2. Procesar todos los días en orden (así se arma el historial de 7 días)
python src/main.py --todas

# 3. O solo un día
python src/main.py --fecha 2026-11-30
```

Los resultados quedan en `reportes/`: el PDF, el correo `.eml` y los gráficos. El detalle de la ejecución queda en `logs/`.

| Opción | Qué hace |
|---|---|
| `--fecha AAAA-MM-DD` | Día a reportar. Sin esta opción, se reporta **ayer** (pensado para ejecutarse a las 7:00) |
| `--todas` | Procesa en orden todas las fechas que haya en `entrada/` |
| `--enviar` | Envía el correo de verdad por SMTP (datos en `.env`). Sin esta opción solo se simula |
| `--sin-ia` | No usa la IA aunque esté activada |

Volver a ejecutar un día da el mismo resultado: los Excel que ya se movieron se vuelven a tomar de `procesados/`. Si el archivo de un turno llega tarde, se junta con los otros dos.

### Activar la IA (opcional, tiene costo)

1. Crear una clave en la consola de Anthropic.
2. Copiar `.env.example` como `.env` y poner `ANTHROPIC_API_KEY=...`. El archivo `.env` nunca se sube a GitHub.
3. En `config.yaml`, cambiar `usar_ia: false` por `usar_ia: true`.

El modelo, el esfuerzo, el tope de tokens y los precios usados para estimar el costo también están en `config.yaml`.

## Cómo programarlo para que corra solo cada día a las 7:00

### Windows: Programador de tareas

1. Abrir **Programador de tareas** (buscar "Programador de tareas" en el menú Inicio).
2. Panel derecho → **Crear tarea básica…**
3. **Nombre:** `Reporte diario de producción` → Siguiente.
4. **Desencadenador:** *Diariamente* → Siguiente → **Hora:** `7:00:00`, repetir cada `1` día → Siguiente.
5. **Acción:** *Iniciar un programa* → Siguiente.
6. **Programa o script:** buscar el archivo [programacion/ejecutar_reporte.bat](programacion/ejecutar_reporte.bat) del proyecto. Ese archivo entra a la carpeta del proyecto y ejecuta `python src\main.py`.
7. Finalizar. Luego, en la tarea creada: clic derecho → **Propiedades**:
   - Pestaña *General*: marcar **"Ejecutar tanto si el usuario inició sesión como si no"**.
   - Pestaña *Condiciones*: desmarcar "Iniciar la tarea solo si el equipo está conectado a la corriente alterna" si es una laptop.
   - Pestaña *Configuración*: marcar **"Ejecutar la tarea lo antes posible si no se pudo iniciar en el momento programado"**.
8. Probar: clic derecho → **Ejecutar**. Revisar `logs/programador.log` y `reportes/`.

> Si Windows no encuentra `python`, poner en el `.bat` la ruta completa. Se obtiene con `where python` en una terminal.

### Linux: cron

```bash
crontab -e
```

Agregar esta línea (cambiar la ruta por la del proyecto):

```
0 7 * * * /ruta/al/proyecto/programacion/ejecutar_reporte.sh
```

Se lee así: minuto 0, hora 7, todos los días, todos los meses, todos los días de la semana. Dar permiso de ejecución una vez con `chmod +x programacion/ejecutar_reporte.sh`. La salida queda en `logs/cron.log`.

## Pruebas

```bash
python -m pytest
```

Son 29 pruebas en [tests/](tests/). **Ninguna llama a la API real**: usan un cliente falso con la misma forma que el de Anthropic.

| Archivo | Qué prueba |
|---|---|
| [test_consolidar_validar.py](tests/test_consolidar_validar.py) | Turno faltante sin fallar, archivo dañado, reproceso con un turno que llegó tarde, correcciones seguras, filas dudosas a revisión, duplicados, merma recalculada, lote repetido, lote de otro día |
| [test_indicadores.py](tests/test_indicadores.py) | Merma ponderada por kilos (no promedio de porcentajes), meta ponderada, comparación con 7 días, día sin historial, top causas, formato español |
| [test_redactor_ia.py](tests/test_redactor_ia.py) | Extracción de números en formato español; **respuesta de la IA que pasa** la verificación; **número inventado que se descarta**; respuesta casi toda inventada → respaldo; formato incorrecto → respaldo; sin conexión → respaldo; **sin API key no se crea el cliente**; el texto del respaldo también pasa la verificación |
| [test_flujo_completo.py](tests/test_flujo_completo.py) | De punta a punta en una carpeta temporal: PDF con gráficos, correo con adjunto, archivos movidos e histórico |

## Costos aproximados de la IA

Cada reporte envía unos **2.100 tokens de entrada** (prompt del sistema más el JSON de indicadores). La respuesta es de unos **700 tokens de salida** (texto más razonamiento con esfuerzo `low`). Precios de lista de Anthropic en USD por millón de tokens (diciembre 2026):

| Modelo | Entrada / salida (por millón) | Costo por reporte | **Costo por año (365 reportes)** |
|---|---|---|---|
| Claude Opus 5.5 (el configurado) | $4 / $20 | ≈ $0,022 | **≈ $8** |
| Claude Sonnet 5.5 | $2 / $10 | ≈ $0,011 | **≈ $4** |
| Claude Haiku 5.5 | $0,10 / $0,50 | ≈ $0,0006 | **≈ $0,20** |

Son estimaciones. El costo real de cada llamada queda en el log (`IA: tokens de entrada …, costo aproximado US$ …`). Para comparar, si el reporte manual toma 45 minutos diarios, el costo anual de la IA equivale a menos de una hora de trabajo de una persona. Cambiar de modelo es una línea en `config.yaml`.

## Estructura

```
Practica_5_Automatizacion-reportes-ia/
├── entrada/            Excel de cada turno (no se suben a GitHub)
├── procesados/         Excel ya procesados
├── reportes/           PDF, correos .eml y gráficos generados
├── logs/               un log por fecha de reporte
├── historico/          lotes validados de días anteriores (para la comparación de 7 días)
├── src/                código (un archivo por paso del flujo)
├── plantillas/         plantilla HTML del PDF (Jinja2)
├── programacion/       .bat (Windows) y .sh (Linux) para la ejecución diaria
├── tests/              29 pruebas con pytest
├── ejemplos/           PDF, correo y log de ejemplo
├── capturas/           imágenes del PDF para este README
├── config.yaml         metas, destinatarios, modelo de IA y rutas
└── .env.example        modelo del archivo de claves (el .env real nunca se sube)
```

## Tecnologías

- **Python 3**: pandas y openpyxl para leer y validar los Excel; matplotlib para los gráficos.
- **Jinja2** y **xhtml2pdf**: plantilla HTML convertida a PDF. xhtml2pdf usa reportlab y funciona en Windows sin instalar programas externos.
- **API de Claude** (paquete `anthropic`): salida JSON con esquema fijo y verificación propia de números.
- **python-dotenv** y **PyYAML**: claves en `.env` y configuración en `config.yaml`.
- **smtplib** y **email** (librería estándar): correo con adjunto, o archivo `.eml` en simulación.
- **logging** (librería estándar) y **pytest**.

---

Proyecto 5 del [portafolio de análisis de datos de producción](../README.md).
