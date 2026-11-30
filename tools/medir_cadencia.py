#!/usr/bin/env python3
"""Contrasta el veredicto de CI de los sujetos ya auditados con su cadencia de release.

DEFECTO QUE MIDE. `SOLO_MANUAL` (19/31 en la corrida C) tiene una explicacion
alternativa legitima: el repositorio publica a mano POR DISENO y sus guardas
manuales son la consecuencia, no la causa. Si esa explicacion se sostiene, el
61 % no es un defecto del sujeto sino una descripcion, y la ficha comercial que
lo vende como hallazgo es un falso rojo — el mismo que la version 0.1.2 retiro
del instrumento con las ramas fantasma.

QUE MIDE. `releases_12m` (etiquetas publicadas en los ultimos 365 dias),
`p50_dias_entre_releases` (mediana de dias entre releases consecutivos de las
ultimas `--ventana` releases) y `dias_desde_ultimo_release`. Con eso separa a
los sujetos con friccion de los sanos y publica la AUC de la cadencia como
predictor del veredicto.

QUE NO MIDE. No mide intencion ni politica de release: un sujeto con `0`
releases puede publicar por tags de git sin Release de GitHub, y eso aqui se
cuenta como `0`, no como `NO_MEDIDO`. La distincion se publica en `nota`, no se
esconde. Tampoco mide el universo: mide los 31 sujetos con recibo, que son una
muestra de conveniencia.

FALSADOR PRE-REGISTRADO (declarado antes de la primera corrida, 29-Nov-2026).
La cadencia explica el veredicto si AUC >= 0,70 y los sanos publican >= 2x mas
seguido que los sujetos con friccion. Si no, `SOLO_MANUAL` no es diseno y la
ficha se envia tal como esta.

CODIGOS. 0 medido · 1 hipotesis confirmada (cadencia explica) · 2 NO_MEDIDO
(ningun sujeto con recibo) · 20 argumentos o directorio ilegible.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import http.client
import json
import os
import socket
import statistics
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.github.com"
_UA = "ci-silence-audit/cadencia"


class ErrorDeLectura(Exception):
    """La API no respondio lo suficiente para medir este sujeto."""


def _get(ruta: str, token: str | None, intentos: int = 2) -> tuple[object, dict]:
    ultimo = ""
    for numero in range(intentos):
        peticion = urllib.request.Request(API + ruta, headers={"Accept": "application/vnd.github+json", "User-Agent": _UA})
        if token:
            peticion.add_header("Authorization", "Bearer " + token)
        try:
            with urllib.request.urlopen(peticion, timeout=20) as respuesta:
                crudo = b""
                while True:
                    trozo = respuesta.read(65536)
                    if not trozo:
                        break
                    crudo += trozo
                return json.loads(crudo.decode("utf-8")), dict(respuesta.headers)
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429) and numero + 1 < intentos:
                time.sleep(2 * (numero + 1))
                ultimo = f"HTTP {exc.code}"
                continue
            raise ErrorDeLectura(f"HTTP {exc.code} en {ruta}") from exc
        except (
            urllib.error.URLError,
            TimeoutError,
            socket.timeout,
            json.JSONDecodeError,
            http.client.IncompleteRead,
            http.client.HTTPException,
            ConnectionResetError,
        ) as exc:
            ultimo = str(exc)
            if numero + 1 < intentos:
                time.sleep(1 + numero)
    raise ErrorDeLectura(ultimo or f"sin respuesta en {ruta}")


def releases_del_repositorio(
    sujeto: str, token: str | None, ahora: dt.datetime, tope: int = 400, por_pagina: int = 30
) -> tuple[list[dict], bool]:
    """Releases publicadas, paginadas hasta cubrir 365 dias.

    Dos defensas medidas el 29-Nov-2026 contra api.github.com: una pagina de 100
    releases (~2 MB en tt-metal) llega CORTADA (`IncompleteRead` y
    `Unterminated string` a 386 231 caracteres en uv), y cada peticion tarda ~19 s.
    Por eso la pagina baja a 30 y, si aun asi se corta, degrada a 10 y recalcula
    el numero de pagina desde los elementos ya consumidos. Parar al cruzar el
    anio es exacto: la API devuelve de mas nueva a mas vieja.
    """
    salida: list[dict] = []
    limite = ahora - dt.timedelta(days=365)
    tam = por_pagina
    vueltas = 0
    while len(salida) < tope:
        vueltas += 1
        if vueltas > 40:
            return salida, True
        pagina = len(salida) // tam + 1
        try:
            datos, _ = _get(f"/repos/{sujeto}/releases?per_page={tam}&page={pagina}", token)
        except ErrorDeLectura:
            if tam > 10:
                tam = 10
                continue
            raise
        if not isinstance(datos, list):
            raise ErrorDeLectura(f"respuesta no es lista en {sujeto}")
        salida.extend(datos)
        if len(datos) < tam:
            return salida, False
        mas_antigua = _fecha(datos[-1].get("published_at"))
        if mas_antigua is not None and mas_antigua < limite:
            return salida, False
    return salida, True


def _fecha(texto: str | None) -> dt.datetime | None:
    if not texto:
        return None
    try:
        return dt.datetime.strptime(texto.replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        return None


def medir(sujeto: str, token: str | None, ventana: int, ahora: dt.datetime) -> dict:
    crudas, truncado = releases_del_repositorio(sujeto, token, ahora)
    fechas = sorted(
        f for f in (_fecha(r.get("published_at")) for r in crudas if not r.get("draft")) if f is not None
    )
    publicadas = [f for f in fechas if ahora - f <= dt.timedelta(days=365)]
    ultimas = fechas[-ventana:]
    huecos = [(b - a).days for a, b in zip(ultimas, ultimas[1:])]
    nota = "0 releases = cero medido; puede publicar por tag de git"
    if truncado:
        nota += "; releases_12m es cota inferior (paginacion truncada)"
    return {
        "sujeto": sujeto,
        "releases_total": len(fechas),
        "releases_12m": len(publicadas),
        "p50_dias_entre_releases": statistics.median(huecos) if huecos else None,
        "dias_desde_ultimo_release": (ahora - fechas[-1]).days if fechas else None,
        "paginacion_truncada": truncado,
        "nota": nota,
    }


def _auc(friccion: list[float], sanos: list[float]) -> float | None:
    """P(cadencia de un sano > cadencia de uno con friccion), empates a 0,5."""
    if not friccion or not sanos:
        return None
    puntos = 0.0
    for sano in sanos:
        for otro in friccion:
            if sano > otro:
                puntos += 1.0
            elif sano == otro:
                puntos += 0.5
    return puntos / (len(friccion) * len(sanos))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cadencia de release contra veredicto de CI.")
    parser.add_argument("--recibos", required=True, help="directorio con los recibos --json del barrido")
    parser.add_argument("--salida", required=True, help="JSON de evidencia a escribir")
    parser.add_argument("--ventana", type=int, default=30, help="releases usadas para la mediana (default 30)")
    parser.add_argument("--paralelo", type=int, default=8, help="sujetos en vuelo (default 8)")
    parser.add_argument("--pausa", type=float, default=0.0, help="segundos entre sujetos")
    args = parser.parse_args(argv)

    directorio = Path(args.recibos)
    if not directorio.is_dir():
        print(f"ERROR: no existe el directorio {directorio}", file=sys.stderr)
        return 20
    rutas = sorted(directorio.glob("*.json"))
    if not rutas:
        print("NO_MEDIDO: el directorio no tiene recibos", file=sys.stderr)
        return 2

    token = os.environ.get("GITHUB_TOKEN") or None
    ahora = dt.datetime.now(dt.timezone.utc)
    filas: list[dict] = []
    def _una(ruta: Path) -> dict:
        recibo = json.loads(ruta.read_text(encoding="utf-8"))
        sujeto = recibo["sujeto"]
        try:
            cadencia = medir(sujeto, token, args.ventana, ahora)
            cadencia["veredicto"] = recibo["veredicto"]
            cadencia["silenciosos"] = recibo["silenciosos"]
        except ErrorDeLectura as exc:
            cadencia = {
                "sujeto": sujeto,
                "veredicto": recibo["veredicto"],
                "silenciosos": recibo["silenciosos"],
                "releases_total": None,
                "releases_12m": None,
                "p50_dias_entre_releases": None,
                "dias_desde_ultimo_release": None,
                "paginacion_truncada": None,
                "nota": f"NO_MEDIDO: {exc}",
            }
        print(
            f"[{cadencia['veredicto']:11}] {sujeto:38} 12m={str(cadencia['releases_12m']):>5} "
            f"p50={str(cadencia['p50_dias_entre_releases']):>6}",
            flush=True,
        )
        if args.pausa:
            time.sleep(args.pausa)
        return cadencia

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.paralelo)) as pool:
        filas = list(pool.map(_una, rutas))
    filas.sort(key=lambda f: (f["veredicto"] == "SANO", f["sujeto"]))
    for cadencia in filas:
        print(
            f"{cadencia['sujeto']:38} {cadencia['veredicto']:11} "
            f"12m={str(cadencia['releases_12m']):>5} p50={str(cadencia['p50_dias_entre_releases']):>6} "
            f"ultimo={str(cadencia['dias_desde_ultimo_release']):>6}",
            flush=True,
        )

    con_friccion = [f for f in filas if f["veredicto"] != "SANO" and f["releases_12m"] is not None]
    sanos = [f for f in filas if f["veredicto"] == "SANO" and f["releases_12m"] is not None]
    auc = _auc([float(f["releases_12m"]) for f in con_friccion], [float(f["releases_12m"]) for f in sanos])
    mediana_friccion = statistics.median([f["releases_12m"] for f in con_friccion]) if con_friccion else None
    mediana_sanos = statistics.median([f["releases_12m"] for f in sanos]) if sanos else None
    cociente = (
        mediana_sanos / mediana_friccion
        if mediana_friccion not in (None, 0) and mediana_sanos is not None
        else None
    )
    veredicto = "CADENCIA_NO_EXPLICA"
    if auc is not None and auc >= 0.70 and cociente is not None and cociente >= 2.0:
        veredicto = "CADENCIA_EXPLICA"

    salida = {
        "generado_utc": ahora.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "recibos": str(directorio),
        "ventana_mediana": args.ventana,
        "n": len(filas),
        "n_no_medidos": sum(1 for f in filas if f["releases_12m"] is None),
        "mediana_releases_12m_friccion": mediana_friccion,
        "mediana_releases_12m_sanos": mediana_sanos,
        "cociente_de_medianas": cociente,
        "auc": auc,
        "veredicto": veredicto,
        "falsador": "CADENCIA_EXPLICA si AUC>=0,70 y cociente de medianas>=2",
        "filas": filas,
    }
    Path(args.salida).parent.mkdir(parents=True, exist_ok=True)
    Path(args.salida).write_text(json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"\nVEREDICTO {veredicto} · n={len(filas)} · no_medidos={salida['n_no_medidos']} · "
        f"mediana_friccion={mediana_friccion} · mediana_sanos={mediana_sanos} · "
        f"cociente={cociente} · AUC={auc if auc is None else round(auc, 3)}"
    )
    return 1 if veredicto == "CADENCIA_EXPLICA" else 0


if __name__ == "__main__":
    raise SystemExit(main())
