@echo off
REM Genera el reporte del dia anterior. Lo ejecuta el Programador de tareas de Windows a las 7:00.
REM %~dp0 es la carpeta de este archivo; se sube un nivel a la carpeta del proyecto.
cd /d "%~dp0.."
python src\main.py >> logs\programador.log 2>&1
