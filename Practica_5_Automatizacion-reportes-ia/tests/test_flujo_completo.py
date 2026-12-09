"""Prueba de punta a punta: de los Excel al PDF y al correo, en una carpeta temporal y sin IA."""

import email
from email import policy

import main
from simular_turnos import simular


def test_flujo_completo_genera_pdf_correo_y_mueve_archivos(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    config = main.cargar_config()
    config["rutas"] = {**config["rutas"],
                       **{nombre: tmp_path / nombre for nombre in ["entrada", "procesados", "reportes", "logs"]},
                       "historico": tmp_path / "historico" / "lotes.csv"}
    simular(hasta="2026-11-30", dias=3, carpeta=config["rutas"]["entrada"])

    resultados = [main.ejecutar(fecha, config) for fecha in ["2026-11-28", "2026-11-29", "2026-11-30"]]

    ultimo = resultados[-1]
    pdf = ultimo["pdf"].read_bytes()
    assert pdf.startswith(b"%PDF")
    assert pdf.count(b"/Subtype /Image") >= 3                       # los gráficos quedaron dentro del PDF
    assert ultimo["fuente_observaciones"] == "respaldo"
    assert ultimo["correo"] == "simulacion"
    assert resultados[0]["turnos_faltantes"] == ["Noche"]          # el 28 falta a propósito

    correo = email.message_from_bytes((config["rutas"]["reportes"] / "correo_2026-11-30.eml").read_bytes(),
                                    policy=policy.default)
    assert correo["Subject"] == "Reporte diario de producción - 2026-11-30"
    assert [p.get_filename() for p in correo.walk() if p.get_filename()] == ["reporte_produccion_2026-11-30.pdf"]

    assert list(config["rutas"]["entrada"].glob("*.xlsx")) == []   # todo se movió
    assert len(list(config["rutas"]["procesados"].glob("*.xlsx"))) == 8
    assert config["rutas"]["historico"].exists()
