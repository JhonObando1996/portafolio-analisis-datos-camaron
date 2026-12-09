# Informe A3 · Reducción de merma en planta procesadora de camarón

**Periodo analizado:** 01-09-2026 al 30-11-2026 · **Lotes:** 1.097 · **Fuente:** PostgreSQL (v_lotes)
**Preparado por:** Área de Mejora Continua · **Método:** DMAIC

> **Datos sintéticos**, ajustados a propósito para el ejercicio (ver `src/ajuste_datos.py`). Los límites de especificación son supuestos.

## 1. Antecedentes
La merma (camarón recibido que no sale como producto) es el principal costo variable de la planta.
Cada punto de merma que se reduce es producto vendible que hoy se pierde.

## 2. Situación actual
- Se recibieron **1.315.673 kg** y se perdieron **395.607 kg (30,1 %)**.
- **Deshidratación y Cabeza rota** explican el **77 %** de los kg perdidos
  (≈ 103.053 kg por mes). Con 3 de 7 causas se supera el 80 %.
- La combinación **línea L3 · turno Noche** pierde **2,9 puntos más**
  que el promedio de su proceso. Tiene el 10 % de los lotes, pero
  el 23 % de las alertas de los gráficos de control.
- 6 lotes salieron de los límites de control: son señales de una causa especial que hay que investigar.
- **Ningún proceso cumple la especificación de forma confiable** (meta: Cpk ≥ 1,33):

| Proceso | Merma promedio | Límite (supuesto) | Cpk | Lotes fuera del límite |
|---|---|---|---|---|
| Entero | 4,5 % | 6 % | 0,58 | 5,4 % |
| Cola | 36,6 % | 38 % | 0,15 | 32,2 % |
| Pelado | 46,4 % | 48 % | 0,17 | 30,5 % |

<img src="../graficos/01_pareto_causas.png" width="49%"> <img src="../graficos/04_matriz_linea_turno.png" width="40%">

## 3. Objetivo (SMART)
Al **30-03-2027**:
1. Reducir en **20 %** los kg perdidos por Deshidratación y Cabeza rota
   (de ≈ 103.053 a ≈ 82.442 kg/mes; **≈ 20.611 kg/mes recuperados**).
2. Bajar la brecha de L3-Noche de 2,9 a menos de 0,5 puntos.

## 4. Análisis de causa raíz (hipótesis a validar en planta)
- **Ishikawa (6M)** para *Deshidratación*: ver `graficos/12_ishikawa.png`.
- **5 porqués:** Porque el camarón pierde agua (peso) entre la recepción y el empaque. → Porque queda expuesto al aire de la sala, sin hielo suficiente, durante las esperas. → Porque se acumulan gavetas en las mesas cuando la etapa siguiente está ocupada. → Porque la recepción descarga todo el camión de una vez, sin programar según la capacidad de cada línea. → **Porque no existe un estándar de tiempo máximo de espera ni se mide el tiempo entre etapas.**
- **Causa raíz probable:** Falta de estándar de tiempo máximo de espera y de hielo entre etapas.
- **L3-Noche:** por confirmar en piso. Hipótesis: ajuste de la máquina, personal o supervisión distintos en ese turno.

## 5. Contramedidas propuestas
| Problema | Contramedida | Tipo |
|---|---|---|
| Esperas sin hielo | Estándar de tiempo máximo de espera y de hielo por gaveta, visible en la línea | Método |
| Falta de datos de origen | Registrar hora de cosecha y temperatura de llegada de cada lote | Medición |
| Causa anotada de memoria | Registrar la causa al momento, con criterio fotográfico de cada defecto | Medición |
| L3-Noche | Auditoría en piso del turno; revisar ajuste de la clasificadora y entrenar al personal | Máquina / Mano de obra |
| Recepción sin programar | Programar la descarga según la capacidad de cada línea (FIFO) | Método |

## 6. Plan de implementación
| Qué | Quién | Cuándo |
|---|---|---|
| Validar hipótesis en piso (observación y entrevistas) | Mejora continua + supervisores | 07-12-2026 |
| Auditoría de L3-Noche y ajuste de la clasificadora | Mantenimiento + supervisor de noche | 14-12-2026 |
| Registro de hora de cosecha y temperatura de llegada | Calidad + recepción | 21-12-2026 |
| Estándar de espera e hielo; capacitación de operadores | Jefe de producción + mejora continua | 28-12-2026 |
| Programación de descarga por capacidad de línea | Jefe de planta + recepción | 11-01-2027 |
| Revisión de resultados y ajuste del plan | Jefe de planta + equipo | 30-03-2027 |

## 7. Seguimiento
- **Gráfico I-MR del % de merma por lote** de Cola y del resto de procesos, revisado a diario: cualquier punto rojo se investiga ese mismo día.
- **Gráfico X̄-R diario** para ver si el promedio baja de forma sostenida (8 días seguidos bajo la línea central = mejora real).
- **Pareto mensual de causas** para confirmar que Deshidratación y Cabeza rota pierden peso.
- Cuando la mejora se confirme, **recalcular los límites de control** con los datos nuevos y estandarizar.
