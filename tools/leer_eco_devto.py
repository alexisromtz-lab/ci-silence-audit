"""Lector del eco de la pieza publicada: dev.to y trafico del repositorio.

Cierra el lazo publicar -> medir. Una publicacion sin lector no es un resultado:
es una hipotesis que nadie evaluo. Aqui se guarda una linea JSONL por lectura
en `~/lanzamiento-corpus/leads-ci/`, con fecha UTC, para que la serie temporal
se pueda auditar sin depender de la memoria de quien la escribio.

Tres campos no se pueden leer sin credencial y se publican como NO_MEDIDO, no
como cero:

  * `vistas_devto` — la API publica devuelve `page_views_count: null`; solo
    `/api/articles/me/published` con `DEV_TO_API_KEY` las expone.
  * `trafico` — `traffic/views` exige permiso de escritura sobre el repo y solo
    cubre los ultimos 14 dias. Fuera de esa ventana es NO_MEDIDO, no 0.

Dependencias externas: ninguna (urllib). El token de GitHub se lee de
`GITHUB_TOKEN`/`GH_TOKEN` o de `gh auth token`.

    python3 tools/leer_eco_devto.py --json
    python3 tools/leer_eco_devto.py --dry
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request

RC_MEDIDO = 0
RC_NO_MEDIDO = 2

ARTICULO = ("alexisromtz7/31-repositorios-de-primer-nivel-168-guardas-apagadas-"
            "a-mano-y-ninguna-pausada-por-github-6eh")
REPOSITORIO = "alexisromtz-lab/ci-silence-audit"
SERIE = pathlib.Path.home() / "lanzamiento-corpus" / "leads-ci" / "eco_devto_cmx2s82s.jsonl"

DEVTO = "https://dev.to/api/articles/"
API = "https://api.github.com"
INTENTOS = 3
VENTANA_TRAFICO_DIAS = 14
MIN_HORAS_PARA_VEREDICTO = 72
UMBRAL_VIVO = 10


def _ahora():
    return datetime.datetime.now(datetime.timezone.utc)


def _leer(url, cabeceras=None):
    peticion = urllib.request.Request(url, headers=cabeceras or {})
    if cabeceras is None:
        peticion.add_header("User-Agent", "leer-eco-devto/1.0")
    for intento in range(INTENTOS):
        ultimo = intento + 1 >= INTENTOS
        try:
            with urllib.request.urlopen(peticion, timeout=30) as respuesta:
                return json.loads(respuesta.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            if error.code in (401, 403, 404):
                raise
            if ultimo:
                raise
        except (urllib.error.URLError, OSError, ValueError):
            if ultimo:
                raise
        time.sleep(0.5 * (2 ** intento))
    raise RuntimeError("sin lectura de %s" % url)


def token_de_github():
    for nombre in ("GITHUB_TOKEN", "GH_TOKEN"):
        if os.environ.get(nombre):
            return os.environ[nombre]
    try:
        salida = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True,
                                timeout=20, check=False)
        if salida.returncode == 0 and salida.stdout.strip():
            return salida.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def leer_articulo(articulo=ARTICULO, clave=None):
    """Metricas publicas del articulo; `vistas` solo si hay clave de dev.to."""
    datos = _leer(DEVTO + articulo)
    vistas, fuente = None, "NO_MEDIDO (la API publica devuelve page_views_count: null)"
    if clave:
        try:
            mios = _leer(DEVTO + "me/published?per_page=100",
                         {"api-key": clave, "User-Agent": "leer-eco-devto/1.0"})
        except (urllib.error.HTTPError, urllib.error.URLError, OSError, ValueError):
            mios = []
        for mio in mios if isinstance(mios, list) else []:
            if mio.get("id") == datos.get("id"):
                vistas = mio.get("page_views_count")
                fuente = "dev.to /articles/me/published (autenticado)"
                break
        else:
            fuente = "NO_MEDIDO (la clave no expone el articulo en /articles/me)"
    return {
        "id": datos.get("id"),
        "titulo": datos.get("title"),
        "url": datos.get("url"),
        "publicado_utc": datos.get("published_at"),
        "reacciones": datos.get("public_reactions_count"),
        "comentarios": datos.get("comments_count"),
        "vistas": vistas,
        "fuente_de_vistas": fuente,
        "horas_de_lectura": datos.get("reading_time_minutes"),
    }


def leer_trafico(repositorio=REPOSITORIO, token=None, desde=None):
    """Vistas y clones del repo; `desde` corta la serie diaria en la publicacion."""
    token = token or token_de_github()
    if not token:
        return {"estado": "NO_MEDIDO (sin token de GitHub)"}
    cabeceras = {"Accept": "application/vnd.github+json",
                 "Authorization": "Bearer " + token,
                 "User-Agent": "leer-eco-devto/1.0"}
    salida = {}
    for nombre, ruta in (("vistas", "views"), ("clones", "clones")):
        try:
            datos = _leer("%s/repos/%s/traffic/%s" % (API, repositorio, ruta), cabeceras)
        except (urllib.error.HTTPError, urllib.error.URLError, OSError, ValueError) as error:
            salida[nombre] = None
            salida[nombre + "_error"] = "%s: %s" % (type(error).__name__, error)
            continue
        serie = datos.get("views") or datos.get("clones") or []
        posterior = [punto for punto in serie
                     if desde is None or str(punto.get("timestamp", ""))[:10] >= desde]
        salida[nombre] = {
            "total_14d": datos.get("count"),
            "unicos_14d": datos.get("uniques"),
            "desde_publicacion": sum(int(punto.get("count") or 0) for punto in posterior)
            if desde else None,
            "unicos_desde_publicacion": sum(int(punto.get("uniques") or 0) for punto in posterior)
            if desde else None,
            "dias": len(serie),
        }
    salida["ventana_dias"] = VENTANA_TRAFICO_DIAS
    return salida


def veredicto_eco(interacciones, vistas_repo, horas):
    """Umbrales declarados antes de leer el primer eco.

    `vistas_repo` mide el paso que paga: alguien leyo la pieza y fue al
    repositorio. Una reaccion sin visita no es un prospecto.
    """
    if vistas_repo is None or interacciones is None:
        return "SIN_DATO"
    if horas is not None and horas < MIN_HORAS_PARA_VEREDICTO:
        return "MUY_TEMPRANO"
    if vistas_repo >= UMBRAL_VIVO:
        return "ECO_VIVO"
    if vistas_repo > 0 or interacciones > 0:
        return "ECO_DEBIL"
    return "ECO_NULO"


def _horas(desde, ahora=None):
    if not desde:
        return None
    try:
        marca = datetime.datetime.strptime(desde.replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        return None
    return round(((ahora or _ahora()) - marca).total_seconds() / 3600.0, 1)


def fila(articulo=None, trafico=None, ahora=None):
    "Una linea de la serie: fecha, metricas y veredicto con sus umbrales."
    articulo = articulo or {}
    trafico = trafico or {}
    ahora = ahora or _ahora()
    horas = _horas(articulo.get("publicado_utc"), ahora)
    interacciones = None
    if articulo.get("reacciones") is not None and articulo.get("comentarios") is not None:
        interacciones = articulo["reacciones"] + articulo["comentarios"]
    vistas = (trafico.get("vistas") or {}).get("desde_publicacion")
    return {
        "fecha_utc": ahora.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "articulo": {clave: articulo.get(clave) for clave in
                     ("id", "titulo", "url", "publicado_utc", "vistas",
                      "fuente_de_vistas", "reacciones", "comentarios")},
        "horas_desde_publicacion": horas,
        "trafico": trafico,
        "interacciones": interacciones,
        "vistas_repo_desde_publicacion": vistas,
        "veredicto": veredicto_eco(interacciones, vistas, horas),
        "umbrales": {"min_horas": MIN_HORAS_PARA_VEREDICTO,
                     "vivo_desde_vistas": UMBRAL_VIVO,
                     "ventana_trafico_dias": VENTANA_TRAFICO_DIAS},
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="leer_eco_devto")
    parser.add_argument("--articulo", default=ARTICULO)
    parser.add_argument("--repositorio", default=REPOSITORIO)
    parser.add_argument("--salida", default=str(SERIE))
    parser.add_argument("--json", action="store_true", help="imprime la linea y no escribe")
    parser.add_argument("--dry", action="store_true", help="mide y no escribe la serie")
    args = parser.parse_args(argv)

    try:
        articulo = leer_articulo(args.articulo, os.environ.get("DEV_TO_API_KEY"))
    except Exception as error:  # noqa: BLE001 - sin articulo no hay eco que leer
        print("NO_MEDIDO: %s: %s" % (type(error).__name__, error), file=sys.stderr)
        return RC_NO_MEDIDO

    desde = (articulo.get("publicado_utc") or "")[:10] or None
    trafico = leer_trafico(args.repositorio, desde=desde)
    linea = fila(articulo, trafico)
    texto = json.dumps(linea, ensure_ascii=False, sort_keys=True)
    if args.json:
        print(texto)
    if args.dry:
        return RC_MEDIDO

    destino = pathlib.Path(args.salida).expanduser()
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("a", encoding="utf-8") as serie:
        serie.write(texto + "\n")
    if not args.json:
        print(texto)
    print("SERIE: %s" % destino, file=sys.stderr)
    return RC_MEDIDO


if __name__ == "__main__":
    sys.exit(main())
