#!/bin/sh
# Genera el reporte del dia anterior. Lo ejecuta cron a las 7:00.
cd "$(dirname "$0")/.." || exit 1
python3 src/main.py >> logs/cron.log 2>&1
