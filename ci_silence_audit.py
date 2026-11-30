#!/usr/bin/env python3
"""ci-silence-audit: un workflow que no puede votar tampoco puede fallar.

El problema que mide este instrumento tiene una sola forma y dos caras.

Una tuberia de CI se lee por sus corridas: si hay verdes, se supone que el
codigo esta medido. Pero un workflow puede estar **declarado** en el arbol y no
ser capaz de producir una sola corrida. Entonces no aparece en ningun censo de
corridas, no genera rojos y su silencio se lee como aprobacion. La ausencia es
del REGISTRO, no del objeto: el archivo sigue ahi y se ve impecable.

Hay dos maneras de que eso pase, y este instrumento las separa:

1. APAGADO. El workflow existe en el arbol y el registro de GitHub lo declara
   `disabled_manually` o `disabled_inactivity`. Nadie lo apago por maldad: se
   apagan para no gastar minutos en un repo privado, y el efecto colateral es
   que la compuerta deja de votar.

2. TRIGGER INALCANZABLE. El workflow esta `active` y su bloque `on:` no puede
   dispararse nunca sobre lo que el repositorio realmente hace: solo acepta
   `workflow_dispatch`, o su unico disparador automatico esta condicionado a
   una rama que **no existe**. Un workflow encendido y sordo vota igual de poco
   que uno apagado, y es mas dificil de ver: el registro dice `active`.

   Pero un filtro que nombra una rama que **si** existe no es un defecto: es
   diseno (una release se corta en `changeset-release/main` y el workflow que la
   sincroniza corre ahi a proposito). Por eso esta version resuelve el filtro
   contra la lista de ramas del repositorio y separa tres casos:

     SOLO_EN_OTRA_RAMA    alguna rama del filtro existe. Corre; no vota rojo.
     RAMA_FANTASMA        ninguna existe: errata o rama borrada. Vota silencio.
     RAMA_NO_VERIFICADA   no se pudo leer la lista de ramas. Es NO_MEDIDO, no
                          un fantasma inventado: la direccion peligrosa es
                          afirmar el 404 sin haberlo recibido.

El predicado, con `E_vivo` = los eventos que el repositorio emite solo
(`push`, `pull_request`, `schedule`, `merge_group`):

    Silencioso(w) <=> estado(w) en {disabled_manually, disabled_inactivity}
                      o ( estado(w) == active y on(w) & E_vivo == vacio )
                      o ( estado(w) == active y on(w) filtra a una rama que
                           el repositorio no tiene )

La tercera clausula exige la lista de ramas: sin ella el predicado no se puede
firmar y el workflow se publica NO_MEDIDO. Un cero de medicion no es un cero del
objeto.

Uso
---

    ci-silence-audit owner/repo                  # vivo, por la API de GitHub
    ci-silence-audit owner/repo --json           # el recibo completo
    ci-silence-audit owner/repo --ref main       # la rama que se audita
    ci-silence-audit owner/repo --sin-ramas      # no resuelve filtros contra ramas vivas
    ci-silence-audit --arbol-dir . --registro r.json   # replay sin red
    ci-silence-audit --arbol-dir . --registro r.json --ramas b.json  # replay con ramas
    ci-silence-audit owner/repo --self-test      # canarios del lector

Codigos de salida
-----------------

    0   SANO: todo workflow declarado esta encendido y puede dispararse
    1   SILENCIO: al menos un workflow no puede votar (la causa se nombra)
    2   NO_MEDIDO: no se pudo leer el sujeto (acceso, red, argumentos)

Regla de honestidad: `2` nunca se degrada a `0`. Un fallo de lectura no es un
repositorio sano, igual que un cero de universo no es un cero del objeto.

Dependencias externas: ninguna. La red se usa solo por `urllib` contra la API
publica de GitHub; el token, si existe, se lee de `GITHUB_TOKEN` o `GH_TOKEN`.
"""

from __future__ import annotations

import argparse
import base64
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

__version__ = "0.1.2"

API = "https://api.github.com"

RC_SANO = 0
RC_SILENCIO = 1
RC_NO_MEDIDO = 2

ACTIVO = "ACTIVO"
APAGADO = "APAGADO"
SIN_REGISTRO = "SIN_REGISTRO"
CLASES_ESTADO = (ACTIVO, APAGADO, SIN_REGISTRO)

ALCANZABLE = "ALCANZABLE"
INALCANZABLE = "INALCANZABLE"
# Dispara solo, pero no sobre el tronco: el filtro nombra ramas que existen.
# No es silencio; es informativo, y por eso tiene veredicto propio en vez de
# colarse en INALCANZABLE (donde votaba rojo sin serlo).
OTRA_RAMA = "OTRA_RAMA"
NO_MEDIDO = "NO_MEDIDO"
REUTILIZABLE = "REUTILIZABLE"
VEREDICTOS_TRIGGER = (ALCANZABLE, INALCANZABLE, OTRA_RAMA, REUTILIZABLE, NO_MEDIDO)

# Un evento es automatico si GitHub lo emite solo. La lista esta cerrada a
# proposito: un evento que no figura aqui se publica NO_MEDIDO, no se asume
# vivo. Asumir vivo es la direccion peligrosa del instrumento.
EVENTOS_AUTOMATICOS = (
    "branch_protection_rule", "check_run", "check_suite", "create", "delete",
    "deployment", "deployment_status", "discussion", "discussion_comment",
    "fork", "gollum", "issue_comment", "issues", "label", "merge_group",
    "milestone", "page_build", "project", "project_card", "project_column",
    "public", "pull_request", "pull_request_review",
    "pull_request_review_comment", "pull_request_target", "push",
    "registry_package", "release", "repository_dispatch", "schedule",
    "status", "watch", "workflow_run",
)

# Solo estos filtran por rama: para el resto, la rama no decide si corre.
EVENTOS_CON_FILTRO_DE_RAMA = (
    "push", "pull_request", "pull_request_target", "merge_group", "workflow_run",
)

# Ni automaticos ni silencio: alguien tiene que invocarlos.
EVENTO_MANUAL = "workflow_dispatch"
EVENTO_REUTILIZABLE = "workflow_call"

ESTADOS_APAGADOS = ("disabled_manually", "disabled_inactivity")

PREFIJO = ".github/workflows/"
EXTENSIONES = (".yml", ".yaml")

# Causas de silencio, nombradas. Una causa sin nombre no es un hallazgo.
C_APAGADO_MANUAL = "APAGADO_A_MANO"
C_APAGADO_INACTIVIDAD = "APAGADO_POR_INACTIVIDAD"
C_SIN_DISPARADOR = "SIN_DISPARADOR_AUTOMATICO"
# `RAMA_INALCANZABLE` afirmaba un hecho que no se habia medido: que la rama no
# existe. Se parte en los tres estados que si se pueden distinguir.
C_SOLO_EN_OTRA_RAMA = "SOLO_EN_OTRA_RAMA"
C_RAMA_FANTASMA = "RAMA_FANTASMA"
C_RAMA_NO_VERIFICADA = "RAMA_NO_VERIFICADA"
C_EXCLUYE_TRONCO = "EXCLUYE_EL_TRONCO"
C_TRIGGER_NO_LEIDO = "TRIGGER_NO_LEIDO"
C_REUTILIZABLE = "SOLO_POR_LLAMADA"
C_EVENTO_NO_RECONOCIDO = "EVENTO_NO_RECONOCIDO"
C_REGISTRO_NO_CUBRE = "REGISTRO_NO_CUBRE_LA_REF"

# Un corte de red se reintenta: perder un sujeto por un reset de conexion
# sesgaria la muestra contra los repositorios que responden despacio.
INTENTOS = 3
PAUSA_REINTENTO = 0.5


class ErrorDeLectura(Exception):
    """No se pudo leer el sujeto. Es NO_MEDIDO, nunca un cero."""


# --------------------------------------------------------------------------
# Lector del bloque `on:` sin PyYAML
# --------------------------------------------------------------------------
#
# Un `yaml.safe_load` traeria una dependencia y, en YAML 1.1, la clave `on` se
# convierte en el booleano `True`: el lector tendria que saber que "True" es
# "on". Aqui solo hace falta el primer nivel del bloque de disparadores, asi que
# se lee por indentacion, que es determinista y no depende del dialecto.


def _indentacion(linea: str) -> int:
    return len(linea) - len(linea.lstrip(" "))


def _limpia(valor: str) -> str:
    return valor.split("#", 1)[0].strip().strip("'\"")


def _lista_o_escalar(valor: str) -> list:
    """`push` · `[push, pull_request]` · `"push"` -> lista de eventos."""
    valor = _limpia(valor)
    if not valor:
        return []
    if valor.startswith("[") and valor.endswith("]"):
        dentro = valor[1:-1]
        return [_limpia(parte) for parte in dentro.split(",") if _limpia(parte)]
    return [valor]


def leer_disparadores(texto: str) -> dict:
    """Devuelve `{evento: {"branches": [...], "branches-ignore": [...]}}`.

    Un evento con `None` en sus listas significa «sin filtro de rama», que es
    distinto de «filtra por una lista vacia». La diferencia decide si el
    workflow puede votar.
    """
    lineas = texto.splitlines()
    inicio = None
    for indice, linea in enumerate(lineas):
        if re.match(r"^on\s*:", linea):
            inicio = indice
            break
        # `"on":` y `'on':` aparecen cuando alguien cito la clave a proposito.
        if re.match(r"^[\"']on[\"']\s*:", linea):
            inicio = indice
            break
    if inicio is None:
        return {}

    cabecera = lineas[inicio]
    en_linea = _lista_o_escalar(cabecera.split(":", 1)[1])
    if en_linea:
        return {evento: {"branches": None, "branches-ignore": None} for evento in en_linea}

    disparadores = {}
    evento_actual = None
    filtro_actual = None
    base = None
    for linea in lineas[inicio + 1:]:
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        sangria = _indentacion(linea)
        if base is None:
            if sangria == 0:
                break  # el bloque `on:` termino sin claves
            base = sangria
        if sangria < base:
            break
        contenido = linea.strip()
        if sangria == base and contenido.startswith("-"):
            # Forma de secuencia, valida y comun: `on:` seguido de la lista de
            # eventos. Sin esta rama el lector publicaba TRIGGER_NO_LEIDO sobre
            # un archivo que si se puede leer.
            for evento in _lista_o_escalar(contenido[1:]):
                disparadores.setdefault(evento, {"branches": None, "branches-ignore": None})
            evento_actual = None
            continue
        if sangria == base:
            if not contenido.endswith(":") and ":" not in contenido:
                break
            clave = _limpia(contenido.split(":", 1)[0])
            resto = contenido.split(":", 1)[1] if ":" in contenido else ""
            evento_actual = clave
            disparadores.setdefault(clave, {"branches": None, "branches-ignore": None})
            filtro_actual = None
            if _limpia(resto):
                # Forma rara pero valida: `push: {branches: [main]}` en una linea.
                for nombre in ("branches-ignore", "branches"):
                    patron = re.search(nombre + r"\s*:\s*\[([^\]]*)\]", resto)
                    if patron:
                        disparadores[clave][nombre] = [
                            _limpia(parte) for parte in patron.group(1).split(",") if _limpia(parte)
                        ]
            continue
        if evento_actual is None:
            continue
        if contenido.endswith(":") or ":" in contenido:
            nombre = _limpia(contenido.split(":", 1)[0])
            resto = contenido.split(":", 1)[1]
            if nombre in ("branches", "branches-ignore"):
                filtro_actual = nombre
                valores = _lista_o_escalar(resto)
                disparadores[evento_actual][nombre] = valores or []
            else:
                filtro_actual = None
            continue
        if filtro_actual is not None:
            item = _limpia(contenido.lstrip("-").strip())
            if item:
                actual = disparadores[evento_actual][filtro_actual] or []
                actual.append(item)
                disparadores[evento_actual][filtro_actual] = actual
    return disparadores


def _regex_de_patron(patron: str):
    """Traduce un patron de `branches:` de GitHub a una regex anclada.

    GitHub documenta `*`, `**`, `?`, `[...]` y `+` (uno o mas del atomo
    anterior). `fnmatch` no entiende `+`: lee `v[0-9]+-stable` como un literal
    que ningun nombre de rama cumple, y asi un patron sano se publicaba como
    fantasma. El `+` solo cuantifica si hay atomo antes; suelto es un signo.
    """
    salida = []
    cuantificable = False
    i = 0
    while i < len(patron):
        caracter = patron[i]
        if caracter == "*":
            if patron[i:i + 2] == "**":
                salida.append(".*")
                i += 2
                cuantificable = True
                continue
            salida.append("[^/]*")
            cuantificable = True
        elif caracter == "?":
            salida.append("[^/]")
            cuantificable = True
        elif caracter == "[":
            cierre = patron.find("]", i + 1)
            if cierre < 0:
                salida.append(re.escape(caracter))
                cuantificable = False
            else:
                clase = patron[i + 1:cierre].replace("\\", "\\\\")
                if clase.startswith("!"):
                    clase = "^" + clase[1:]
                salida.append("[" + clase + "]")
                i = cierre
                cuantificable = True
        elif caracter == "+" and cuantificable:
            salida.append("+")
            cuantificable = False
        else:
            salida.append(re.escape(caracter))
            cuantificable = caracter.isalnum()
        i += 1
    return re.compile("".join(salida) + r"\Z")


_CACHE_PATRONES = {}


def _coincide(patron: str, rama: str) -> bool:
    compilado = _CACHE_PATRONES.get(patron)
    if compilado is None:
        compilado = _CACHE_PATRONES[patron] = _regex_de_patron(patron)
    return compilado.match(rama) is not None


def _cubre(patron: str, rama: str) -> bool:
    if patron == rama:
        return True
    # Compatibilidad con v0.1.x: `rel/**` cubria `rel` ademas de `rel/x`.
    # GitHub, estrictamente, exige la barra; conservar el caso ancho evita
    # convertir en silencio un `main` que antes se leia cubierto.
    if patron.endswith("/**") and rama.startswith(patron[:-3]):
        return True
    return _coincide(patron, rama)


def _resolver_filtro(patrones, ramas):
    """Causa de un filtro de ramas que no cubre el tronco.

    `ramas` es la lista de ramas vivas, o None si no se pudo leer. None no es
    una lista vacia: una lista vacia afirmaria que el repositorio no tiene
    ramas, y volveria fantasma todo filtro. Es la direccion peligrosa.
    """
    if ramas is None:
        return C_RAMA_NO_VERIFICADA
    if any(_cubre(patron, rama) for patron in patrones for rama in ramas):
        return C_SOLO_EN_OTRA_RAMA
    return C_RAMA_FANTASMA


# Si dos eventos automaticos fallan por causas distintas, manda la que mas
# afirma un defecto: un fantasma medido no lo tapa una rama que si existe.
_PRIORIDAD_CAUSA = {C_RAMA_FANTASMA: 0, C_RAMA_NO_VERIFICADA: 1,
                    C_EXCLUYE_TRONCO: 2, C_SOLO_EN_OTRA_RAMA: 3}
_TRIGGER_POR_CAUSA = {C_RAMA_FANTASMA: INALCANZABLE,
                      C_RAMA_NO_VERIFICADA: NO_MEDIDO,
                      C_EXCLUYE_TRONCO: OTRA_RAMA,
                      C_SOLO_EN_OTRA_RAMA: OTRA_RAMA}


def _evento_alcanza(evento, datos, rama_default, ramas=None):
    """(alcanza, motivo, causa). Solo los eventos con filtro de rama pueden no alcanzar."""
    if evento not in EVENTOS_CON_FILTRO_DE_RAMA:
        return True, None, None
    datos = datos or {}
    filtradas = datos.get("branches")
    ignoradas = datos.get("branches-ignore")
    if filtradas is not None:
        if not filtradas:
            return (False, "%s[branches] declara una lista vacia" % evento,
                    C_RAMA_FANTASMA)
        if not any(_cubre(patron, rama_default) for patron in filtradas):
            motivo = "%s[branches] no cubre `%s`: %s" % (
                evento, rama_default, ", ".join(filtradas))
            return False, motivo, _resolver_filtro(filtradas, ramas)
    if ignoradas and any(_cubre(patron, rama_default) for patron in ignoradas):
        # Excluir el tronco a proposito no es una rama que no existe: el
        # workflow corre en las demas. Se informa, no vota silencio.
        return (False, "%s[branches-ignore] excluye `%s`" % (evento, rama_default),
                C_EXCLUYE_TRONCO)
    return True, None, None


def clasificar_disparador(texto: str, rama_default: str, ramas=None) -> dict:
    """Veredicto del bloque `on:` de un workflow, con su causa si la hay.

    El workflow corre si al menos un evento automatico alcanza la rama por
    defecto. Un evento con filtro que no la cubre no anula a otro que si.
    `ramas` son las ramas vivas del repositorio; sin ella, un filtro que no
    cubre el tronco queda NO_MEDIDO en vez de fantasma.
    """
    disparadores = leer_disparadores(texto)
    if not disparadores:
        return {"trigger": NO_MEDIDO, "eventos": [], "causa": C_TRIGGER_NO_LEIDO,
                "detalle": "sin bloque `on:` legible"}

    eventos = sorted(disparadores)
    automaticos = [e for e in eventos if e in EVENTOS_AUTOMATICOS]
    desconocidos = [e for e in eventos
                    if e not in EVENTOS_AUTOMATICOS
                    and e not in (EVENTO_MANUAL, EVENTO_REUTILIZABLE)]

    if automaticos:
        motivos, causas = [], []
        for evento in automaticos:
            alcanza, motivo, causa = _evento_alcanza(
                evento, disparadores.get(evento), rama_default, ramas)
            if alcanza:
                return {"trigger": ALCANZABLE, "eventos": eventos, "causa": None,
                        "detalle": None}
            motivos.append(motivo)
            causas.append(causa)
        causa = min(causas, key=lambda c: _PRIORIDAD_CAUSA.get(c, 9))
        return {"trigger": _TRIGGER_POR_CAUSA[causa], "eventos": eventos,
                "causa": causa, "detalle": "; ".join(motivos)}

    if EVENTO_REUTILIZABLE in eventos:
        return {"trigger": REUTILIZABLE, "eventos": eventos, "causa": C_REUTILIZABLE,
                "detalle": "solo corre si otro workflow lo invoca; hay que cruzar "
                           "llamadas para saber si alguien lo hace"}

    if desconocidos:
        return {"trigger": NO_MEDIDO, "eventos": eventos, "causa": C_EVENTO_NO_RECONOCIDO,
                "detalle": "evento fuera de la lista cerrada: " + ", ".join(desconocidos)}

    return {"trigger": INALCANZABLE, "eventos": eventos, "causa": C_SIN_DISPARADOR,
            "detalle": "solo se dispara a mano: " + ", ".join(eventos)}


# --------------------------------------------------------------------------
# Particion del universo
# --------------------------------------------------------------------------


def _ruta_workflow(ruta: str) -> bool:
    if not ruta.startswith(PREFIJO):
        return False
    if ruta.count("/") != 2:
        return False
    return ruta.endswith(EXTENSIONES)


def particionar(arbol, registro, contenidos=None, rama_default="main",
                registro_autoritativo=True, ramas=None) -> dict:
    """`arbol` son rutas; `registro`, entradas de la API con `path` y `state`.

    `contenidos` es un mapa `ruta -> texto` opcional: sin el, un workflow
    ACTIVO se publica con `NO_MEDIDO` en su trigger, no como sano. La falta de
    contenido es una falta de medicion, y esa es la direccion peligrosa.

    `ramas` es la lista de ramas vivas del repositorio. Sin ella, un filtro que
    no cubre el tronco se publica `RAMA_NO_VERIFICADA` y no vota: no se afirma
    un fantasma que no se ha medido.

    `registro_autoritativo` dice si el registro describe la ref auditada. La API
    de Actions habla de la rama por defecto: al auditar un tag, un workflow del
    arbol sin entrada en el registro no esta muerto, esta fuera del alcance del
    registro. Se publica NO_MEDIDO, no silencio.
    """
    contenidos = contenidos or {}
    rutas = sorted({ruta for ruta in arbol if _ruta_workflow(ruta)})
    estado_por_ruta = {}
    for entrada in registro:
        ruta = entrada.get("path") or entrada.get("name") or ""
        if not ruta.startswith(PREFIJO):
            continue
        estado_por_ruta[ruta] = (entrada.get("state") or "").strip()

    filas = []
    for ruta in rutas:
        estado = estado_por_ruta.get(ruta, "")
        if not estado and not registro_autoritativo:
            fila = {"path": ruta, "state": None, "clase": SIN_REGISTRO,
                    "trigger": NO_MEDIDO, "eventos": [], "causa": C_REGISTRO_NO_CUBRE,
                    "detalle": "el registro de Actions no cubre esta ref",
                    "silencioso": False, "no_medido": True}
            filas.append(fila)
            continue
        if not estado:
            clase = SIN_REGISTRO
        elif estado == "active":
            clase = ACTIVO
        elif estado in ESTADOS_APAGADOS:
            clase = APAGADO
        else:
            # Un estado que no se sabe leer no es ACTIVO: es NO_MEDIDO.
            clase = SIN_REGISTRO

        fila = {"path": ruta, "state": estado or None, "clase": clase,
                "trigger": NO_MEDIDO, "eventos": [], "causa": None, "detalle": None}

        if clase == APAGADO:
            fila["causa"] = (C_APAGADO_MANUAL if estado == "disabled_manually"
                             else C_APAGADO_INACTIVIDAD)
            fila["detalle"] = "el registro dice `%s`" % estado
        elif clase == SIN_REGISTRO:
            fila["detalle"] = ("sin entrada en el registro" if not estado
                               else "estado ilegible `%s`" % estado)
        elif ruta in contenidos:
            veredicto = clasificar_disparador(contenidos[ruta], rama_default, ramas)
            fila.update(veredicto)
        else:
            fila["detalle"] = "contenido no leido"

        # Solo vota quien no puede correr por diseño cumplido: apagado, sin
        # registro, manual sin enlace o con un filtro que nombra ramas que no
        # existen. `SOLO_EN_OTRA_RAMA` corre: se informa y no vota.
        fila["silencioso"] = (fila["clase"] in (APAGADO, SIN_REGISTRO)
                              or fila["causa"] in (C_SIN_DISPARADOR, C_RAMA_FANTASMA))
        fila["no_medido"] = fila["clase"] == ACTIVO and fila["trigger"] == NO_MEDIDO
        filas.append(fila)

    fuera_de_la_ref = sorted(ruta for ruta in estado_por_ruta if ruta not in rutas)
    particion = {clase: sum(1 for fila in filas if fila["clase"] == clase)
                 for clase in CLASES_ESTADO}
    # Dos causas de apagado y dos historias distintas: una guarda que un operador
    # apago y no volvio a encender no es lo mismo que un cron que GitHub pauso
    # solo. El agregado se publica siempre, tambien en cero: un cero medido no es
    # un hueco.
    apagados_por_causa = {causa: sum(1 for fila in filas if fila["causa"] == causa)
                          for causa in (C_APAGADO_MANUAL, C_APAGADO_INACTIVIDAD)}
    silenciosos = [fila for fila in filas if fila["silencioso"]]
    fuera_del_tronco = [fila["path"] for fila in filas
                        if fila["causa"] == C_SOLO_EN_OTRA_RAMA]
    no_verificadas = [fila["path"] for fila in filas
                      if fila["causa"] == C_RAMA_NO_VERIFICADA]

    no_medidos = [fila for fila in filas if fila["no_medido"]]
    # Un workflow manual no es un defecto: es una decision. Se separa para no
    # cobrarle al dueno un hallazgo que el mismo escribio.
    solo_manual = bool(silenciosos) and all(
        fila["causa"] in (C_SIN_DISPARADOR, C_REUTILIZABLE) for fila in silenciosos)
    if not rutas:
        veredicto, rc = "UNIVERSO_VACIO", RC_NO_MEDIDO
    elif solo_manual:
        veredicto, rc = "SOLO_MANUAL", RC_SILENCIO
    elif silenciosos:
        veredicto, rc = "SILENCIO", RC_SILENCIO
    elif no_medidos:
        # Un hueco no es un cero: sin medir el disparador no se firma la salud.
        veredicto, rc = "PARCIAL", RC_NO_MEDIDO
    else:
        veredicto, rc = "SANO", RC_SANO

    return {
        "rama_default": rama_default,
        "ramas_medidas": None if ramas is None else len(ramas),
        "universo": {"arbol": len(rutas), "registro": len(estado_por_ruta)},
        "particion": particion,
        "apagados_por_causa": apagados_por_causa,
        "veredicto": veredicto,
        "rc": rc,
        "silenciosos": len(silenciosos),
        "no_medidos": len(no_medidos),
        "fuera_del_tronco": fuera_del_tronco,
        "no_verificadas": no_verificadas,
        "workflows": filas,
        "fuera_de_la_ref": fuera_de_la_ref,
    }


# --------------------------------------------------------------------------
# Fuentes: vivo (API) y replay (disco)
# --------------------------------------------------------------------------


def _token():
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or None


def _api(ruta, token=None, aceptar_404=False):
    cabeceras = {"Accept": "application/vnd.github+json",
                 "User-Agent": "ci-silence-audit/" + __version__}
    if token:
        cabeceras["Authorization"] = "Bearer " + token
    peticion = urllib.request.Request(API + ruta, headers=cabeceras)
    for intento in range(INTENTOS):
        ultimo = intento + 1 >= INTENTOS
        try:
            with urllib.request.urlopen(peticion, timeout=30) as respuesta:
                crudo = respuesta.read().decode("utf-8")
            break
        except urllib.error.HTTPError as error:
            if aceptar_404 and error.code == 404:
                return None
            # Un 5xx es del servidor y puede pasar; un 4xx es del sujeto y no
            # mejora reintentando.
            if error.code < 500 or ultimo:
                raise ErrorDeLectura("la API respondio %d en %s" % (error.code, ruta))
        except urllib.error.URLError as error:
            if ultimo:
                raise ErrorDeLectura("sin red hacia %s: %s" % (API, error.reason))
        except (OSError, http.client.HTTPException) as error:
            # Un corte a media respuesta no es un veredicto: se reintenta y, si
            # no cede, es falta de medicion. Nunca se lee como cero.
            if ultimo:
                raise ErrorDeLectura("conexion interrumpida hacia %s: %r" % (API, error))
        time.sleep(PAUSA_REINTENTO * (2 ** intento))
    try:
        return json.loads(crudo)
    except ValueError as error:
        raise ErrorDeLectura("respuesta ilegible de %s: %s" % (ruta, error))


def _decodificar(bloque) -> str:
    return base64.b64decode(bloque.get("content") or "").decode("utf-8", "replace")


def ramas_del_repositorio(repositorio: str, token=None):
    """Nombres de las ramas vivas, o None si no se pudo leer.

    None no es una lista vacia: una lista vacia afirmaria que el repositorio no
    tiene ramas y volveria fantasma todo filtro. Si la lectura se corta o la
    paginacion no termina, se devuelve None y el instrumento degrada a
    `RAMA_NO_VERIFICADA`.
    """
    token = token if token is not None else _token()
    ramas, pagina = [], 1
    try:
        while True:
            lote = _api("/repos/%s/branches?per_page=100&page=%d"
                        % (repositorio, pagina), token)
            if not isinstance(lote, list):
                return None
            ramas.extend(str(entrada["name"]) for entrada in lote
                         if isinstance(entrada, dict) and entrada.get("name"))
            if len(lote) < 100:
                break
            pagina += 1
            if pagina > 20:
                # Un repositorio con mas de 2000 ramas no se resuelve por
                # listado: mejor NO_MEDIDO que un fantasma por truncamiento.
                return None
    except ErrorDeLectura:
        return None
    return ramas or None


def _necesita_ramas(contenidos, rama_default: str) -> bool:
    """Solo se pide la lista de ramas si algun workflow la va a usar."""
    return any(clasificar_disparador(texto, rama_default)["causa"] == C_RAMA_NO_VERIFICADA
               for texto in contenidos.values())


def auditar_vivo(repositorio: str, ref=None, token=None, verificar_ramas=True) -> dict:
    if "/" not in repositorio:
        raise ErrorDeLectura("se espera owner/repo, llego %r" % repositorio)
    token = token if token is not None else _token()
    info = _api("/repos/" + repositorio, token)
    # Dos ramas distintas y no intercambiables: `rama` es el arbol que se lee;
    # `default_branch` es contra quien se compara todo filtro `branches:`. Si se
    # audita un tag, comparar contra el tag marcaria inalcanzable a todo.
    default_branch = info.get("default_branch") or "main"
    rama = ref or default_branch

    lista = _api("/repos/%s/contents/.github/workflows?ref=%s" % (repositorio, rama),
                 token, aceptar_404=True)
    if lista is None:
        raise ErrorDeLectura("%s no publica .github/workflows en `%s`" % (repositorio, rama))

    arbol, contenidos = [], {}
    for entrada in lista:
        if entrada.get("type") != "file":
            continue
        ruta = entrada.get("path") or ""
        if not _ruta_workflow(ruta):
            continue
        arbol.append(ruta)

    registro, total, pagina = [], None, 1
    while True:
        trozo = _api("/repos/%s/actions/workflows?per_page=100&page=%d" % (repositorio, pagina), token)
        if total is None:
            total = trozo.get("total_count")
        lote = trozo.get("workflows") or []
        registro.extend(lote)
        if not lote or len(lote) < 100:
            break
        pagina += 1
        if pagina > 50:
            raise ErrorDeLectura("el registro no termina: 50 paginas sin cierre")
    if isinstance(total, int) and total > len(registro):
        raise ErrorDeLectura("registro truncado: total_count=%d, leidos=%d" % (total, len(registro)))

    # El contenido solo se pide para los que estan encendidos: un workflow
    # apagado ya tiene su causa y leerlo gastaria una llamada sin cambiar nada.
    estados = {}
    for entrada in registro:
        ruta = entrada.get("path") or ""
        estados[ruta] = (entrada.get("state") or "").strip()
    for ruta in arbol:
        if estados.get(ruta) != "active":
            continue
        detalle = _api("/repos/%s/contents/%s?ref=%s" % (repositorio, ruta, rama),
                       token, aceptar_404=True)
        if detalle and detalle.get("content"):
            contenidos[ruta] = _decodificar(detalle)

    ramas = ramas_del_repositorio(repositorio, token) if (
        verificar_ramas and _necesita_ramas(contenidos, default_branch)) else None

    resultado = particionar(arbol, registro, contenidos, default_branch,
                            registro_autoritativo=(rama == default_branch),
                            ramas=ramas)
    resultado["sujeto"] = repositorio
    resultado["ref"] = rama
    return resultado


def auditar_disco(directorio: str, ruta_registro=None, rama_default="main",
                  ramas=None) -> dict:
    import pathlib

    raiz = pathlib.Path(directorio)
    if not raiz.is_dir():
        raise ErrorDeLectura("%s no es un directorio" % directorio)
    base = raiz / ".github" / "workflows"
    arbol, contenidos = [], {}
    if base.is_dir():
        for archivo in sorted(base.iterdir()):
            if archivo.is_file() and archivo.name.endswith(EXTENSIONES):
                ruta = PREFIJO + archivo.name
                arbol.append(ruta)
                contenidos[ruta] = archivo.read_text(encoding="utf-8", errors="replace")

    if not ruta_registro:
        # Sin registro no hay conciliacion: el arbol solo no dice si un workflow
        # esta apagado. Inventar un verde aqui seria el defecto que se audita.
        raise ErrorDeLectura("replay sin registro: hace falta --registro con el JSON "
                             "de /repos/<owner>/<repo>/actions/workflows")
    registro = []
    if ruta_registro:
        try:
            registro = json.loads(pathlib.Path(ruta_registro).read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ErrorDeLectura("registro ilegible: %s" % error)
        if isinstance(registro, dict):
            registro = registro.get("workflows") or []

    resultado = particionar(arbol, registro, contenidos, rama_default, ramas=ramas)
    resultado["sujeto"] = str(raiz)
    resultado["ref"] = rama_default
    return resultado


# --------------------------------------------------------------------------
# Salida
# --------------------------------------------------------------------------


def publicar(resultado: dict, como_json=False) -> None:
    if como_json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2, sort_keys=True))
        return
    print("SUJETO: %s @ %s" % (resultado.get("sujeto"), resultado.get("ref")))
    particion = resultado["particion"]
    print("UNIVERSO: %d archivos en el arbol · %d entradas en el registro"
          % (resultado["universo"]["arbol"], resultado["universo"]["registro"]))
    print("PARTICION: ACTIVO=%d · APAGADO=%d · SIN_REGISTRO=%d"
          % (particion[ACTIVO], particion[APAGADO], particion[SIN_REGISTRO]))
    por_causa = resultado["apagados_por_causa"]
    print("APAGADOS POR CAUSA: A_MANO=%d · POR_INACTIVIDAD=%d"
          % (por_causa[C_APAGADO_MANUAL], por_causa[C_APAGADO_INACTIVIDAD]))
    ramas_medidas = resultado.get("ramas_medidas")
    print("RAMAS: %s" % ("no consultadas" if ramas_medidas is None
                         else "%d vivas" % ramas_medidas))
    for fila in resultado["workflows"]:
        if not fila["silencioso"]:
            continue
        print("  %-10s %-20s %s"
              % (fila["clase"], fila["causa"] or "-", fila["path"]))
        if fila["detalle"]:
            print("             %s" % fila["detalle"])
    fuera_del_tronco = resultado.get("fuera_del_tronco") or []
    if fuera_del_tronco:
        print("FUERA_DEL_TRONCO (disparan en otra rama del filtro; no votan): %d"
              % len(fuera_del_tronco))
        for ruta in fuera_del_tronco:
            print("  %s" % ruta)
    no_verificadas = resultado.get("no_verificadas") or []
    if no_verificadas:
        print("NO_VERIFICADAS (filtro de rama sin lista viva contra la que medir): %d"
              % len(no_verificadas))
        for ruta in no_verificadas:
            print("  %s" % ruta)
    fuera = resultado["fuera_de_la_ref"]
    if fuera:
        print("FUERA_DE_LA_REF (registro con historial, ausentes del arbol de `%s`; no votan): %d"
              % (resultado["ref"], len(fuera)))
        for ruta in fuera:
            print("  %s" % ruta)
    print("VEREDICTO: %s · silenciosos=%d · no_medidos=%d"
          % (resultado["veredicto"], resultado["silenciosos"], resultado["no_medidos"]))


# --------------------------------------------------------------------------
# Canarios
# --------------------------------------------------------------------------


def self_test() -> int:
    fallos = []

    def check(condicion, mensaje):
        if not condicion:
            fallos.append(mensaje)

    # Formas reales del bloque `on:`.
    uno = leer_disparadores("on: push\n")
    check(list(uno) == ["push"], "forma escalar")
    lista = leer_disparadores("on: [push, pull_request]\n")
    check(sorted(lista) == ["pull_request", "push"], "forma de lista en linea")
    anidado = leer_disparadores(
        "on:\n  push:\n    branches: [main, 'rel/**']\n  pull_request:\n")
    check(sorted(anidado) == ["pull_request", "push"], "forma anidada")
    check(anidado["push"]["branches"] == ["main", "rel/**"], "lista de ramas en linea")
    bloque = leer_disparadores(
        "on:\n  push:\n    branches:\n      - main\n      - dev\n")
    check(bloque["push"]["branches"] == ["main", "dev"], "lista de ramas en bloque")
    check("pull_request" not in leer_disparadores("on:\n  workflow_dispatch:\n"),
          "solo dispatch no da pull_request")
    secuencia = leer_disparadores("name: Label PRs\n\non:\n  - pull_request_target\n  - push\n")
    check(sorted(secuencia) == ["pull_request_target", "push"],
          "forma de secuencia: `on:` y una lista de eventos")

    # Un bloque ausente no es un bloque vacio: es NO_MEDIDO.
    check(leer_disparadores("name: x\n") == {}, "sin `on:` no hay disparadores")

    # Clasificacion.
    check(clasificar_disparador("on: push\n", "main")["trigger"] == ALCANZABLE, "push es alcanzable")
    check(clasificar_disparador("on:\n  workflow_dispatch:\n", "main")["causa"] == C_SIN_DISPARADOR,
          "solo dispatch es inalcanzable")
    master = clasificar_disparador("on:\n  push:\n    branches: [master]\n", "main")
    check(master["trigger"] == NO_MEDIDO, "sin lista de ramas el filtro no se firma")
    check(master["causa"] == C_RAMA_NO_VERIFICADA, "y se nombra como no verificada")
    con_lista = clasificar_disparador("on:\n  push:\n    branches: [master]\n", "main",
                                      ramas=["main", "master"])
    check(con_lista["trigger"] == OTRA_RAMA, "master viva es diseno, no silencio")
    check(con_lista["causa"] == C_SOLO_EN_OTRA_RAMA, "y la causa lo dice")
    fantasma = clasificar_disparador("on:\n  push:\n    branches: [master]\n", "main",
                                     ramas=["main", "dev"])
    check(fantasma["trigger"] == INALCANZABLE, "master inexistente no dispara nunca")
    check(fantasma["causa"] == C_RAMA_FANTASMA, "y la causa es fantasma")
    regular = clasificar_disparador(
        "on:\n  push:\n    branches: ['v[0-9]+-[0-9]+-test']\n", "main",
        ramas=["main", "v1-2-test"])
    check(regular["causa"] == C_SOLO_EN_OTRA_RAMA, "el `+` de GitHub no se lee literal")
    comodin = clasificar_disparador("on:\n  push:\n    branches: ['*']\n", "main")
    check(comodin["trigger"] == ALCANZABLE, "el comodin cubre main")
    ignorada = clasificar_disparador("on:\n  push:\n    branches-ignore: [main]\n", "main")
    check(ignorada["trigger"] == OTRA_RAMA, "excluir el tronco no apaga las demas ramas")
    check(ignorada["causa"] == C_EXCLUYE_TRONCO, "y la causa lo dice")
    otra = clasificar_disparador("on:\n  push:\n    branches-ignore: [gh-pages]\n", "main")
    check(otra["trigger"] == ALCANZABLE, "ignorar otra rama no apaga main")
    plan = clasificar_disparador("on:\n  schedule:\n    - cron: '0 0 * * *'\n", "main")
    check(plan["trigger"] == ALCANZABLE, "schedule es automatico")

    # Particion.
    registro = [
        {"path": ".github/workflows/a.yml", "state": "active"},
        {"path": ".github/workflows/b.yml", "state": "disabled_manually"},
        {"path": ".github/workflows/c.yml", "state": "active"},
        {"path": ".github/workflows/z.yml", "state": "active"},
        {"path": "dynamic/pages/pages-build-deployment", "state": "active"},
    ]
    arbol = [".github/workflows/a.yml", ".github/workflows/b.yml", ".github/workflows/c.yml"]
    contenidos = {".github/workflows/a.yml": "on: push\n",
                  ".github/workflows/c.yml": "on:\n  workflow_dispatch:\n"}
    salida = particionar(arbol, registro, contenidos, "main")
    check(salida["particion"] == {ACTIVO: 2, APAGADO: 1, SIN_REGISTRO: 0}, "particion de tres clases")
    check(salida["universo"] == {"arbol": 3, "registro": 4}, "el ausente del arbol esta en el registro")
    check(salida["fuera_de_la_ref"] == [".github/workflows/z.yml"], "el ausente del arbol se nombra")
    check(salida["veredicto"] == "SILENCIO", "un apagado no es sano")
    check(salida["rc"] == RC_SILENCIO, "el rc acompana al veredicto")
    check(salida["apagados_por_causa"] == {C_APAGADO_MANUAL: 1, C_APAGADO_INACTIVIDAD: 0},
          "el apagado a mano y el de inactividad se cuentan por separado")

    # Una rama viva no vota; un fantasma si. Mismo archivo, distinta lista.
    registro_ramas = [{"path": ".github/workflows/d.yml", "state": "active"}]
    arbol_ramas = [".github/workflows/d.yml"]
    filtro = {".github/workflows/d.yml": "on:\n  push:\n    branches: [release]\n"}
    viva = particionar(arbol_ramas, registro_ramas, filtro, "main", ramas=["main", "release"])
    check(viva["veredicto"] == "SANO", "una rama viva no es silencio")
    check(viva["fuera_del_tronco"] == [".github/workflows/d.yml"], "pero se informa")
    muerta = particionar(arbol_ramas, registro_ramas, filtro, "main", ramas=["main"])
    check(muerta["veredicto"] == "SILENCIO", "un fantasma si vota")
    sin_lista = particionar(arbol_ramas, registro_ramas, filtro, "main")
    check(sin_lista["veredicto"] == "PARCIAL", "sin lista de ramas no se firma la salud")
    check(sin_lista["no_verificadas"] == [".github/workflows/d.yml"], "y se nombra el hueco")

    # Direccion peligrosa: la ausencia de lectura nunca es verde.
    vacio = particionar([], [], {}, "main")
    check(vacio["rc"] == RC_NO_MEDIDO, "universo vacio no es sano")
    check(vacio["veredicto"] == "UNIVERSO_VACIO", "y se nombra")
    sin_contenido = particionar([".github/workflows/a.yml"], [{"path": ".github/workflows/a.yml",
                                                             "state": "active"}], {}, "main")
    check(sin_contenido["workflows"][0]["trigger"] == NO_MEDIDO,
          "sin contenido el trigger es NO_MEDIDO")

    # Un estado que no se sabe leer no es ACTIVO.
    raro = particionar([".github/workflows/a.yml"],
                       [{"path": ".github/workflows/a.yml", "state": "que_es_esto"}], {}, "main")
    check(raro["workflows"][0]["clase"] == SIN_REGISTRO, "estado ilegible no es activo")

    # Un workflow que solo vive en subcarpeta no entra al universo.
    check(not _ruta_workflow(".github/workflows/x/y.yml"), "subcarpeta no es workflow de primer nivel")

    print(("FALLOS %d: %s" % (len(fallos), " | ".join(fallos))) if fallos else
          "SELF-TEST OK · 2 fuentes · 3 clases de estado · %d veredictos de trigger · 3 codigos de salida" % len(VEREDICTOS_TRIGGER))
    return RC_SANO if not fallos else RC_NO_MEDIDO


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="ci-silence-audit",
        description="Detecta workflows declarados que no pueden votar: apagados o con trigger inalcanzable.")
    parser.add_argument("repositorio", nargs="?", help="owner/repo a auditar")
    parser.add_argument("--ref", default=None, help="rama a auditar (por defecto la default del repo)")
    parser.add_argument("--arbol-dir", default=None, help="auditar un checkout local en vez de la API")
    parser.add_argument("--registro", default=None, help="JSON con el registro de workflows (replay)")
    parser.add_argument("--rama-default", default="main", help="rama por defecto para el replay local")
    parser.add_argument("--ramas", default=None,
                        help="JSON con la lista de ramas vivas (replay); sin el, un filtro "
                             "que no cubre el tronco queda NO_MEDIDO")
    parser.add_argument("--sin-ramas", action="store_true",
                        help="no consultar la lista de ramas: publica RAMA_NO_VERIFICADA")
    parser.add_argument("--json", action="store_true", help="recibo completo en JSON")
    parser.add_argument("--token", default=None, help="token de GitHub (o GITHUB_TOKEN/GH_TOKEN)")
    parser.add_argument("--self-test", action="store_true", help="canarios del lector")
    parser.add_argument("--version", action="version", version="ci-silence-audit " + __version__)
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    try:
        ramas_replay = None
        if args.ramas:
            try:
                with open(args.ramas, encoding="utf-8") as archivo:
                    ramas_replay = json.load(archivo)
            except (OSError, ValueError) as error:
                raise ErrorDeLectura("lista de ramas ilegible: %s" % error)
            if not isinstance(ramas_replay, list) or not all(
                    isinstance(rama, str) for rama in ramas_replay):
                raise ErrorDeLectura("--ramas espera un JSON con una lista de nombres")
        if args.arbol_dir:
            resultado = auditar_disco(args.arbol_dir, args.registro, args.rama_default,
                                      ramas=ramas_replay)
        elif args.repositorio:
            resultado = auditar_vivo(args.repositorio, args.ref, args.token,
                                     verificar_ramas=not args.sin_ramas)
        else:
            parser.print_usage(sys.stderr)
            print("error: se espera owner/repo o --arbol-dir", file=sys.stderr)
            return RC_NO_MEDIDO
    except ErrorDeLectura as error:
        print("NO_MEDIDO: %s" % error, file=sys.stderr)
        if args.json:
            print(json.dumps({"veredicto": "NO_MEDIDO", "rc": RC_NO_MEDIDO,
                              "error": str(error)}, ensure_ascii=False, indent=2))
        return RC_NO_MEDIDO

    publicar(resultado, args.json)
    return resultado["rc"]


if __name__ == "__main__":
    sys.exit(main())
