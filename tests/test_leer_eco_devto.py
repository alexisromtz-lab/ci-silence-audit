"""Falsadores del lector de eco: los umbrales y el `None` que no es cero.

El eco decide si la pieza publicada se replica o se retira, asi que sus dos
fronteras se fijan aqui sin red: antes de 72 h no hay veredicto (seria leer el
reloj, no el mercado) y una visita al repositorio que no se pudo leer nunca
cuenta como cero.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import leer_eco_devto as eco  # noqa: E402

AHORA = dt.datetime(2026, 12, 7, 12, 0, tzinfo=dt.timezone.utc)


def test_antes_de_72_horas_no_hay_veredicto():
    assert eco.veredicto_eco(0, 0, 10.0) == "MUY_TEMPRANO"
    assert eco.veredicto_eco(50, 50, 71.9) == "MUY_TEMPRANO"


def test_umbral_vivo_se_mide_en_vistas_al_repositorio_no_en_reacciones():
    assert eco.veredicto_eco(0, eco.UMBRAL_VIVO, 80.0) == "ECO_VIVO"
    assert eco.veredicto_eco(99, eco.UMBRAL_VIVO - 1, 80.0) == "ECO_DEBIL"
    assert eco.veredicto_eco(0, 0, 80.0) == "ECO_NULO"


def test_lo_no_medido_no_se_lee_como_cero():
    assert eco.veredicto_eco(0, None, 80.0) == "SIN_DATO"
    assert eco.veredicto_eco(None, 0, 80.0) == "SIN_DATO"


def test_horas_desde_la_publicacion_son_de_reloj_de_duracion():
    assert eco._horas("2026-12-07T06:00:00Z", AHORA) == 6.0
    assert eco._horas(None, AHORA) is None
    assert eco._horas("no-es-fecha", AHORA) is None


def test_la_fila_corta_el_trafico_en_la_publicacion_y_no_en_la_ventana():
    articulo = {"id": 1, "publicado_utc": "2026-12-02T00:00:00Z", "reacciones": 3,
                "comentarios": 1, "vistas": None, "titulo": "t", "url": "u",
                "fuente_de_vistas": "NO_MEDIDO"}
    trafico = {"vistas": {"total_14d": 40, "desde_publicacion": 12},
               "clones": {"total_14d": 5, "desde_publicacion": 4}}
    linea = eco.fila(articulo, trafico, AHORA)
    assert linea["vistas_repo_desde_publicacion"] == 12
    assert linea["interacciones"] == 4
    assert linea["veredicto"] == "ECO_VIVO"
    assert linea["fecha_utc"].endswith("Z")
