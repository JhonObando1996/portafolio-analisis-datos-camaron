# Informe A3 · Reducción de merma en planta procesadora de camarón

**Periodo analizado:** 01-09-2026 al 30-11-2026 · **Lotes:** 1.097 · **Fuente:** PostgreSQL (v_lotes)
**Preparado por:** Área de Mejora Continua · **Método:** DMAIC

> **Datos sintéticos** del proyecto 1, sin ajuste. Los límites de especificación son supuestos.

## 1. Antecedentes
La merma (camarón recibido que no sale como producto) es el principal costo variable de la planta.
Cada punto de merma que se reduce es producto vendible que hoy se pierde.

## 2. Situación actual
- Se recibieron **1.315.673 kg** y se perdieron **380.183 kg (28,9 %)**.
- **Cabeza rota y Mancha negra** explican el **35 %** de los kg perdidos
  (≈ 45.384 kg por mes). Con 5 de 7 causas se supera el 80 %.
- La combinación **línea L4 · turno Noche** pierde **0,3 puntos más**
  que el promedio de su proceso. Tiene el 8 % de los lotes, pero
  el 6 % de las alertas de los gráficos de control.
- 4 lotes salieron de los límites de control: son señales de una causa especial que hay que investigar.
- **Ningún proceso cumple la especificación de forma confiable** (meta: Cpk ≥ 1,33):

| Proceso | Merma promedio | Límite (supuesto) | Cpk | Lotes fuera del límite |
|---|---|---|---|---|
| Entero | 4,0 % | 6 % | 0,88 | 0,9 % |
| Cola | 35,1 % | 38 % | 0,34 | 16,9 % |
| Pelado | 45,0 % | 48 % | 0,36 | 14,0 % |

<img src="../graficos/01_pareto_causas.png" width="49%"> <img src="../graficos/04_matriz_linea_turno.png" width="40%">

## 3. Objetivo (SMART)
Al **30-03-2027**:
1. Reducir en **20 %** los kg perdidos por Cabeza rota y Mancha negra
   (de ≈ 45.384 a ≈ 36.307 kg/mes; **≈ 9.077 kg/mes recuperados**).
2. Mantener todas las combinaciones línea × turno a menos de 0,5 puntos del promedio de su proceso.

## 4. Análisis de causa raíz (hipótesis a validar en planta)
- **Ishikawa (6M)** para *Cabeza rota*: ver `graficos/12_ishikawa.png`.
- **5 porqués:** Porque muchas cabezas se desprenden durante la recepción y la clasificación. → Porque el camarón llega con la cabeza floja y además recibe golpes en la clasificadora. → Porque pasa mucho tiempo entre la cosecha y el proceso, con poco hielo. → Porque no hay un estándar de hielo por gaveta ni de tiempo máximo de espera en recepción. → **Porque nunca se midió el efecto del tiempo y la temperatura sobre la merma: no se registran la hora de cosecha ni la temperatura de llegada.**
- **Causa raíz probable:** Falta de estándar y de registro de tiempo y temperatura entre cosecha y proceso.
- **L4-Noche:** por confirmar en piso. Hipótesis: ajuste de la máquina, personal o supervisión distintos en ese turno.

## 5. Contramedidas propuestas
| Problema | Contramedida | Tipo |
|---|---|---|
| Esperas sin hielo | Estándar de tiempo máximo de espera y de hielo por gaveta, visible en la línea | Método |
| Falta de datos de origen | Registrar hora de cosecha y temperatura de llegada de cada lote | Medición |
| Causa anotada de memoria | Registrar la causa al momento, con criterio fotográfico de cada defecto | Medición |
| L4-Noche | Auditoría en piso del turno; revisar ajuste de la clasificadora y entrenar al personal | Máquina / Mano de obra |
| Recepción sin programar | Programar la descarga según la capacidad de cada línea (FIFO) | Método |

## 6. Plan de implementación
| Qué | Quién | Cuándo |
|---|---|---|
| Validar hipótesis en piso (observación y entrevistas) | Mejora continua + supervisores | 07-12-2026 |
| Auditoría de L4-Noche y ajuste de la clasificadora | Mantenimiento + supervisor de noche | 14-12-2026 |
| Registro de hora de cosecha y temperatura de llegada | Calidad + recepción | 21-12-2026 |
| Estándar de espera e hielo; capacitación de operadores | Jefe de producción + mejora continua | 28-12-2026 |
| Programación de descarga por capacidad de línea | Jefe de planta + recepción | 11-01-2027 |
| Revisión de resultados y ajuste del plan | Jefe de planta + equipo | 30-03-2027 |

## 7. Seguimiento
- **Gráfico I-MR del % de merma por lote** de Cola y del resto de procesos, revisado a diario: cualquier punto rojo se investiga ese mismo día.
- **Gráfico X̄-R diario** para ver si el promedio baja de forma sostenida (8 días seguidos bajo la línea central = mejora real).
- **Pareto mensual de causas** para confirmar que Cabeza rota y Mancha negra pierden peso.
- Cuando la mejora se confirme, **recalcular los límites de control** con los datos nuevos y estandarizar.
