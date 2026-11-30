"""Falsadores de la aritmetica con la que `tools/medir_cadencia.py` decide.

El veredicto comercial de la corrida D se apoya en dos cuentas: la AUC de la
cadencia como predictor del veredicto y el conteo de releases dentro de la
ventana anual. Si cualquiera de las dos se invierte, la conclusion se invierte
con ella, asi que se fijan aqui sin red y sin reloj.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import medir_cadencia as mc


def test_auc_uno_cuando_los_sanos_publican_mas():
    assert mc._auc([1.0, 2.0], [10.0, 20.0]) == 1.0


def test_auc_cero_cuando_los_sanos_publican_menos():
    # Es el caso medido en la corrida D: el signo va al reves de la hipotesis benigna.
    assert mc._auc([26.0, 43.0], [1.0, 9.0]) == 0.0


def test_auc_empata_a_medio_y_no_inventa_con_listas_vacias():
    assert mc._auc([5.0], [5.0]) == 0.5
    assert mc._auc([], [5.0]) is None
    assert mc._auc([5.0], []) is None


def test_releases_12m_solo_cuenta_la_ventana_anual(monkeypatch):
    ahora = dt.datetime(2026, 11, 30, tzinfo=dt.timezone.utc)
    crudas = [
        {"published_at": "2026-11-01T00:00:00Z"},
        {"published_at": "2026-06-01T00:00:00Z"},
        {"published_at": "2025-01-01T00:00:00Z"},
        {"published_at": "2024-01-01T00:00:00Z"},
        {"published_at": "2026-11-15T00:00:00Z", "draft": True},
    ]
    monkeypatch.setattr(mc, "releases_del_repositorio", lambda *a, **k: (crudas, False))

    fila = mc.medir("o/r", None, 30, ahora)

    assert fila["releases_12m"] == 2
    assert fila["releases_total"] == 4
    # La mediana se calcula sobre las ultimas `--ventana` releases leidas, no solo
    # sobre la ventana anual: huecos de 153, 366 y 516 dias -> 366.
    assert fila["p50_dias_entre_releases"] == 366
    assert fila["paginacion_truncada"] is False


def test_sin_releases_es_un_cero_medido_no_un_no_medido(monkeypatch):
    ahora = dt.datetime(2026, 11, 30, tzinfo=dt.timezone.utc)
    monkeypatch.setattr(mc, "releases_del_repositorio", lambda *a, **k: ([], False))

    fila = mc.medir("o/r", None, 30, ahora)

    assert fila["releases_12m"] == 0
    assert fila["p50_dias_entre_releases"] is None
    assert fila["dias_desde_ultimo_release"] is None
