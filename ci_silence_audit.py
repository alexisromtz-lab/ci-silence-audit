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

__version__ = "0.1.4"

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
# Auditoria de seguridad de CI/CD (`--seguridad-ci`)
# --------------------------------------------------------------------------
#
# No mide el mismo objeto que el silencio. El silencio pregunta si una guarda
# puede votar; esto pregunta si un workflow privilegiado ejecuta contenido que
# escribio un tercero. Una regla solo dispara si se cumplen *todas* sus
# condiciones: un falso positivo en un reporte privado se paga con la
# credibilidad del instrumento, y un vector marcado en un workflow apagado se
# publica latente, nunca explotable.

V_CHECKOUT_PR = "PWN_REQUEST_CHECKOUT"
V_WORKFLOW_RUN = "WORKFLOW_RUN_ESCALATION"
V_REF_MUTABLE = "MUTABLE_ACTION_REF"
V_GUARDA_SILENCIADA = "SILENT_SECURITY_GATE"
V_PERMISOS = "PERMISSIONS_AUSENTE"
V_SECRETS = "SECRETS_HEREDADOS"
VECTORES = (V_CHECKOUT_PR, V_WORKFLOW_RUN, V_REF_MUTABLE, V_GUARDA_SILENCIADA,
            V_PERMISOS, V_SECRETS)
SEVERIDAD = {V_CHECKOUT_PR: "CRITICA", V_WORKFLOW_RUN: "CRITICA",
             V_REF_MUTABLE: "ALTA", V_GUARDA_SILENCIADA: "MEDIA",
             V_PERMISOS: "MEDIA", V_SECRETS: "ALTA"}

# Eventos cuyo payload escribe un tercero y que corren con el token y los
# secretos de la base. `pull_request` queda fuera a proposito: el PR de un fork
# recibe un token de solo lectura y ningun secreto, que es justo lo que lo hace
# seguro por construccion.
DISPARADORES_DE_TERCEROS = frozenset((
    "pull_request_target", "workflow_run", "issue_comment", "issues",
    "discussion", "discussion_comment", "pull_request_review",
    "pull_request_review_comment",
))

# Nombres de paso que declaran una guarda. Cerrado a proposito: `check` queda
# fuera porque `actions/checkout` lo contiene y marcaria cada paso de clonado,
# y porque `Check conclusion of required job` decide si otro paso corre, no
# verifica nada.
# La guarda vive en el nombre o en el `uses`, nunca en el cuerpo: medido en
# grafana/grafana, `cat /tmp/release-verify-deb.log || true` y `kill -9 ... || true`
# se marcaban porque la ruta del registro dice `verify`. Un `|| true` de limpieza
# no descarta una guarda: descarta un error de limpieza.
GUARDAS = frozenset((
    "test", "tests", "pytest", "unittest", "lint", "eslint", "stylelint",
    "pylint", "ruff", "flake8", "mypy", "pyright", "typecheck", "sast",
    "codeql", "trivy", "gitleaks", "semgrep", "bandit", "scan", "scanner",
    "audit", "vuln", "vulns", "security", "snyk", "verify", "verificar",
    "gofmt", "gofumpt", "goimports", "golangci", "vet", "prettier", "sonar",
    "sonarqube",
))

SHA40 = re.compile(r"^[0-9a-fA-F]{40}$")
# `v3.0.0`, `vale-action/v2` y `get-vault-secrets/v2.0.0`: etiquetas de version,
# que es como se ancla una accion de terceros cuando no se ancla a un SHA.
VERSION = re.compile(r"^(?:[A-Za-z0-9._-]+/)?v?\d+(\.\d+)*(?:[-+][A-Za-z0-9.-]+)?$")
USO_REPOSITORIO = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)/([A-Za-z0-9_.-]+)(/[^@\s]+)?@(.+)$")

_RE_BLOQUE = re.compile(r":[ \t]*[|>][+-]?\d*[ \t]*$")
_RE_USO = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)", re.MULTILINE)
_RE_NOMBRE = re.compile(r"^\s*-?\s*name:\s*(.+)$", re.MULTILINE)
_RE_RUN = re.compile(r"^\s*-?\s*run:", re.MULTILINE)
_RE_REF = re.compile(r"^\s*ref:\s*(.+)$", re.MULTILINE)
_RE_REF_EN_LINEA = re.compile(r"[{,]\s*ref:\s*([^,}]+)")
_RE_CONTINUE = re.compile(r"^\s*-?\s*continue-on-error:\s*['\"]?true['\"]?\s*$",
                          re.MULTILINE | re.IGNORECASE)
_RE_O_TRUE = re.compile(r"\|\|\s*true\b")
_RE_ESCRITURA = re.compile(r":\s*write\s*$")
_RE_PERMISOS = re.compile(r"^[\"']?permissions[\"']?\s*:")
_RE_SECRETS_INHERIT = re.compile(r"^\s*(?:-\s*)?[\"']?secrets[\"']?\s*:\s*inherit\s*$",
                                 re.MULTILINE)
_RE_EVENTO_ON = re.compile(r"^[\"']?on[\"']?\s*:")


def _lineas_de_yaml(texto):
    """`(numero, sangria, contenido)` sin comentarios ni cuerpo de escalares de bloque.

    Un cuerpo `|` puede contener `uses:` o `continue-on-error:` dentro de un
    script: leidos como estructura inventarian un paso que no existe.
    """
    salida, sangria_bloque = [], None
    for numero, cruda in enumerate(texto.splitlines(), 1):
        linea = cruda.rstrip()
        if not linea.strip():
            continue
        sangria = _indentacion(linea)
        if sangria_bloque is not None:
            if sangria > sangria_bloque:
                continue
            sangria_bloque = None
        contenido = linea.strip()
        if contenido.startswith("#"):
            continue
        marca = contenido.find(" #")
        if marca > 0:
            contenido = contenido[:marca].rstrip()
        if _RE_BLOQUE.search(contenido):
            # El cuerpo empieza en la linea siguiente: se salta hasta desangrar.
            sangria_bloque = sangria
        salida.append((numero, sangria, contenido))
    return salida


def _paso(crudo: str, linea: int) -> dict:
    uso = _RE_USO.search(crudo)
    nombre = _RE_NOMBRE.search(crudo)
    ref = _RE_REF.search(crudo)
    if ref is None:
        en_linea = _RE_REF_EN_LINEA.search(crudo)
        ref = en_linea
    return {
        "linea": linea,
        "uso": _limpia(uso.group(1)) if uso else None,
        "nombre": _limpia(nombre.group(1)) if nombre else None,
        "ref": _limpia(ref.group(1)) if ref else None,
        "tiene_run": bool(_RE_RUN.search(crudo)),
        "continue_on_error": bool(_RE_CONTINUE.search(crudo)),
        "crudo": crudo,
    }


def pasos_del_workflow(texto: str) -> list:
    """Pasos de `jobs.*.steps`, con la linea donde empiezan y su texto crudo.

    La estructura se lee por indentacion (un `steps:` cuyo primer hijo con
    guion fija la columna de los hermanos); el contenido se corta del texto
    original, para que un `run: |` conserve su cuerpo.
    """
    crudas = texto.splitlines()
    lineas = _lineas_de_yaml(texto)
    pasos = []
    for indice, (_, sangria, contenido) in enumerate(lineas):
        if contenido != "steps:":
            continue
        bloque, fin_bloque = [], len(crudas)
        for numero, sangria_hija, hija in lineas[indice + 1:]:
            if sangria_hija <= sangria:
                # El bloque termina aqui, pero el ultimo paso puede tener un
                # `run: |` cuyo cuerpo el tokenizador no devuelve: el corte se
                # toma del texto original, no de la ultima linea de estructura.
                fin_bloque = numero - 1
                break
            bloque.append((numero, sangria_hija, hija))
        guiones = [sangria_hija for _, sangria_hija, hija in bloque if hija.startswith("-")]
        if not guiones:
            continue
        base = min(guiones)
        inicio = None
        for numero, sangria_hija, hija in bloque:
            if sangria_hija == base and hija.startswith("-"):
                if inicio is not None:
                    pasos.append(_paso("\n".join(crudas[inicio - 1:numero - 1]), inicio))
                inicio = numero
        if inicio is not None:
            pasos.append(_paso("\n".join(crudas[inicio - 1:fin_bloque]), inicio))
    return pasos


def permisos_de_escritura(texto: str) -> bool:
    """True si algun ambito declara `write` (o `permissions: write-all`).

    Ausencia de bloque no es escritura: el default de GitHub es lectura, asi
    que un `@main` sin permisos ni secretos no dispara la regla.
    """
    lineas = _lineas_de_yaml(texto)
    for indice, (_, sangria, contenido) in enumerate(lineas):
        if not contenido.startswith("permissions:"):
            continue
        resto = _limpia(contenido.split(":", 1)[1])
        if resto:
            return resto.lower() == "write-all" or ": write" in resto.lower()
        for _, sangria_hija, hija in lineas[indice + 1:]:
            if sangria_hija <= sangria:
                break
            if _RE_ESCRITURA.search(hija):
                return True
    return False


# Verbos de arranque que no verifican nada por si mismos: `go test`, `npm run
# lint`. El segundo token decide y se compara entero, para que una ruta como
# `/tmp/release-verify-deb.log` no se lea como la guarda `verify`.
LANZADORES = frozenset((
    "go", "npm", "yarn", "pnpm", "bun", "uv", "poetry", "pdm", "hatch", "tox",
    "cargo", "make", "npx", "gradle", "gradlew", "mvn", "mvnw", "python",
    "python3", "node", "deno", "run",
))

# Primer token de un nombre de paso que limpia, espera o mira: no es una
# guarda aunque su nombre mencione una, y su `|| true` es tolerancia de
# limpieza.
AYUDANTES = frozenset((
    "cleanup", "clean", "collect", "wait", "start", "stop", "kill", "remove",
    "delete", "upload", "download", "log", "logs", "comment", "notify",
    "retry", "cache", "restore", "save", "print", "echo", "show", "list",
    "dump", "checkout", "install", "setup", "fetch", "resolve", "send",
))

# Un paso que mueve artefactos no es una guarda aunque su nombre diga `test`:
# medido en pytorch/pytorch, `Configure AWS credentials for in-run test-result
# upload` salia como guarda silenciada y lo que se pierde al fallar es un
# registro, no una verificacion.
CONTEXTO_DE_ARTEFACTO = frozenset((
    "upload", "uploads", "download", "downloads", "report", "reports",
    "artifact", "artifacts", "cache", "dashboard", "preview", "result",
    "results", "snapshot", "snapshots", "log", "logs", "comment", "issue",
))

_RE_TRAMO = re.compile(r"&&|\|\||;|\|")
_RE_ENVOLTORIO = frozenset((
    "sudo", "env", "if", "!", "then", "time", "command", "-", "run:", "run",
    "bash:", "sh:", "shell:",
))


def _guarda(valor: str) -> bool:
    """True si algun token entero del nombre nombra una guarda.

    Por subcadena no sirve: `mlinter-findings` contiene `lint` y marcaria la
    descarga de un artefacto como si fuera un test silenciado.
    """
    trozos = [t for t in re.split(r"[^a-z0-9]+", (valor or "").lower()) if t]
    if not trozos or trozos[0] in AYUDANTES:
        return False
    # Un paso que decide si otro corre es una condicion, no una guarda: su
    # salida se consume en un `if:` y la ausencia de salida cierra la puerta,
    # no la abre. Medido en grafana/grafana issue-opened.yml.
    if trozos[0] == "check" and len(trozos) > 1 and trozos[1] in ("if", "whether"):
        return False
    if set(trozos) & CONTEXTO_DE_ARTEFACTO:
        return False
    return bool(set(trozos) & GUARDAS)


def _verbo_de_guarda(orden: str) -> bool:
    """True si algun tramo de la orden arranca con una guarda.

    Un `|| true` solo descarta una verificacion si cuelga de la orden que
    verifica. Mirar el texto entero marcaba `kill -9 ... || true` porque la
    ruta del pid dice `release-verify-deb`.
    """
    for tramo in _RE_TRAMO.split(orden):
        palabras = [p for p in tramo.replace("\"", " ").replace("'", " ").split()
                    if p not in ("(", ")")]
        while palabras and palabras[0] in _RE_ENVOLTORIO:
            palabras.pop(0)
        if not palabras:
            continue
        verbo = palabras[0].rsplit("/", 1)[-1].lower()
        if verbo in GUARDAS:
            return True
        if verbo in LANZADORES and len(palabras) > 1:
            if palabras[1].lower().rstrip(":") in GUARDAS:
                return True
    return False


def _linea_silenciada(crudo: str):
    """Linea (relativa al paso) del primer `|| true` que cuelga de una guarda."""
    for indice, linea in enumerate((crudo or "").splitlines()):
        encontrado = _RE_O_TRUE.search(linea)
        if encontrado and _verbo_de_guarda(linea[:encontrado.start()]):
            return indice
    return None


def _regla_ref_mutable(uso: str, repositorio=None) -> bool:
    """`@main`, `@master` o cualquier ref que no sea SHA ni version.

    `docker://`, rutas locales y reutilizables del propio repo no se juzgan:
    no son acciones de terceros ancladas a una rama. Medido en
    pytorch/pytorch: `pytorch/pytorch/.github/actions/checkout-pytorch@main`
    es una accion compuesta del mismo commit que la llama — mas confiable que
    el workflow, no menos —, y marcarla inflaba el recibo en 47 vectores.
    """
    if not uso or uso.startswith(("docker://", "./", ".github/", "../")):
        return False
    if repositorio and uso.lower().startswith(repositorio.lower() + "/"):
        return False
    partes = USO_REPOSITORIO.match(uso)
    if not partes:
        return False
    referencia = partes.group(4).strip()
    if SHA40.match(referencia) or VERSION.match(referencia):
        return False
    return True


def _declara_permisos(texto: str) -> bool:
    """True si el workflow acota el token, en la raiz o en cualquier job.

    Se lee la estructura, no el texto: un `permissions:` dentro de un `run: |`
    es un `echo` del script, no una declaracion.
    """
    return any(_RE_PERMISOS.match(contenido) for _, _, contenido in _lineas_de_yaml(texto))


def _linea_de_disparadores(texto: str) -> int:
    """Linea del bloque `on:`, que es donde vive el disparador que dispara la regla."""
    for numero, _, contenido in _lineas_de_yaml(texto):
        if _RE_EVENTO_ON.match(contenido):
            return numero
    return 1


def _trabajos(texto: str) -> list:
    """`(linea_inicial, texto_del_bloque)` de cada hijo de `jobs:`.

    Hace falta porque `secrets: inherit` cuelga del job, no del paso: emparejarlo
    con un `uses:` leido del archivo entero atribuiria el secreto al workflow
    equivocado.
    """
    crudas = texto.splitlines()
    lineas = _lineas_de_yaml(texto)
    for indice, (_, sangria, contenido) in enumerate(lineas):
        if contenido != "jobs:":
            continue
        hijos = [(numero, hija_sangria) for numero, hija_sangria, _ in lineas[indice + 1:]
                 if hija_sangria > sangria]
        if not hijos:
            return []
        base = min(sangria_hija for _, sangria_hija in hijos)
        cortes = [numero for numero, sangria_hija in hijos if sangria_hija == base]
        bloques = []
        for posicion, inicio in enumerate(cortes):
            fin = cortes[posicion + 1] - 1 if posicion + 1 < len(cortes) else len(crudas)
            bloques.append((inicio, "\n".join(crudas[inicio - 1:fin])))
        return bloques
    return []


def _reusable_ajeno(uso: str, repositorio=None) -> bool:
    """True si el `uses:` llama a un workflow reutilizable de OTRO repositorio.

    El del propio repo no se juzga: `secrets: inherit` entre workflows del mismo
    monorepo es el contrato interno de quien los escribio, y lo revisa quien
    puede cambiarlo. Cruzar de repositorio es entregar el llavero a un contrato
    que no se edita aqui.
    """
    if not uso or "@" not in uso:
        return False
    objetivo = uso.rsplit("@", 1)[0]
    if not re.search(r"\.ya?ml$", objetivo) or "/.github/workflows/" not in objetivo:
        return False
    if objetivo.startswith("./"):
        return False
    if repositorio and objetivo.lower().startswith(repositorio.lower() + "/"):
        return False
    return True


def _paso_sintetico(uso: str, linea: int) -> dict:
    """Paso para una regla que no vive en `steps:` pero necesita la misma forma."""
    return {"linea": linea, "uso": uso or None, "nombre": None, "ref": None,
            "tiene_run": False, "continue_on_error": False, "crudo": ""}


def auditar_seguridad(contenidos: dict, estados=None, repositorio=None) -> dict:
    """Vectores por workflow. `estados` es `{ruta: state}` del registro.

    Un vector en un workflow `active` es explotable; en uno apagado es latente
    (no corre hoy, y volveria a correr si alguien lo enciende). `estados=None`
    significa que no se consulto el registro: el vector se publica con
    `explotable: None`, que no es verdadero ni falso.
    """
    vectores = []
    higiene = {"sin_permissions": 0, "con_permissions": 0,
               "secrets_inherit": 0, "secrets_inherit_ajenos": 0}
    for ruta in sorted(contenidos):
        texto = contenidos[ruta]
        estado = None if estados is None else estados.get(ruta)
        explotable = None if estado is None else (estado == "active")
        disparadores = leer_disparadores(texto)
        pasos = pasos_del_workflow(texto)
        privilegiado = permisos_de_escritura(texto) or "secrets." in texto

        def añade(regla, paso, detalle, linea=None):
            vectores.append({
                "regla": regla,
                "severidad": SEVERIDAD[regla],
                "workflow": ruta,
                "linea": paso["linea"] if linea is None else linea,
                "estado": estado or "DESCONOCIDO",
                "paso": paso["nombre"] or paso["uso"] or "",
                "uso": paso["uso"],
                "explotable": explotable,
                "privilegiado": privilegiado,
                "detalle": detalle,
            })

        if "pull_request_target" in disparadores:
            for paso in pasos:
                ref = paso["ref"] or ""
                if ((paso["uso"] or "").startswith("actions/checkout")
                        and "pull_request.head" in ref):
                    añade(V_CHECKOUT_PR, paso,
                          "checkout de %s bajo pull_request_target (codigo del PR "
                          "con el token y los secretos de la base)" % ref)

        if "workflow_run" in disparadores:
            descarga = [paso for paso in pasos
                        if "download-artifact" in (paso["uso"] or "")
                        or (paso["tiene_run"] and "gh run download" in paso["crudo"])]
            if descarga and any(paso["tiene_run"] for paso in pasos):
                añade(V_WORKFLOW_RUN, descarga[0],
                      "workflow_run privilegiado que consume artefactos del run "
                      "disparador y ejecuta scripts: el artefacto lo escribe un PR")

        for paso in pasos:
            if privilegiado and _regla_ref_mutable(paso["uso"] or "", repositorio):
                añade(V_REF_MUTABLE, paso,
                      "accion de terceros anclada a `%s` en un workflow con "
                      "escritura o secretos" % (paso["uso"] or "").rsplit("@", 1)[-1])

        for paso in pasos:
            # El proposito lo declara el nombre. La ruta del `uses` no: medido
            # en pytorch/pytorch, `pytorch/test-infra/.github/actions/setup-ssh`
            # aportaba el token `test` a un paso que abre un SSH.
            if paso["continue_on_error"] and _guarda(paso["nombre"] or paso["uso"] or ""):
                añade(V_GUARDA_SILENCIADA, paso,
                      "`continue-on-error: true` sobre una guarda: el paso puede "
                      "fallar y el workflow queda verde")
            elif _linea_silenciada(paso["crudo"]) is not None:
                añade(V_GUARDA_SILENCIADA, paso,
                      "`|| true` sobre una guarda: el codigo de salida se descarta",
                      paso["linea"] + _linea_silenciada(paso["crudo"]))

        # El universo de la regla no es la regla: contar los workflows sin
        # `permissions:` da la poblacion, no los hallazgos. Un `permissions:`
        # ausente delega el alcance del token en el default del repositorio, que
        # el archivo no revela; solo tiene radio de dano cuando el mismo archivo
        # lleva un secreto o corre bajo un payload de terceros.
        if _declara_permisos(texto):
            higiene["con_permissions"] += 1
        else:
            higiene["sin_permissions"] += 1
            de_terceros = sorted(set(disparadores) & DISPARADORES_DE_TERCEROS)
            lleva_secreto = "secrets." in texto
            if lleva_secreto or de_terceros:
                motivo = ("el payload es de terceros (%s)" % ", ".join(de_terceros)
                          if de_terceros else "el workflow lee secretos")
                añade(V_PERMISOS, _paso_sintetico(None, _linea_de_disparadores(texto)),
                      "no declara `permissions:` y %s: el token queda con el "
                      "alcance por defecto del repositorio" % motivo)

        for inicio, bloque in _trabajos(texto):
            heredados = list(_RE_SECRETS_INHERIT.finditer(bloque))
            if not heredados:
                continue
            higiene["secrets_inherit"] += len(heredados)
            ajenos = [_limpia(uso.group(1)) for uso in _RE_USO.finditer(bloque)
                      if _reusable_ajeno(_limpia(uso.group(1)), repositorio)]
            if not ajenos:
                continue
            higiene["secrets_inherit_ajenos"] += len(heredados)
            linea = inicio + bloque[:heredados[0].start()].count("\n")
            añade(V_SECRETS, _paso_sintetico(ajenos[0], linea),
                  "`secrets: inherit` hacia %s: el flujo llamado recibe todos los "
                  "secretos del repositorio, no los que el contrato declara"
                  % ajenos[0])
    return {
        "vectores": vectores,
        "por_regla": {regla: sum(1 for v in vectores if v["regla"] == regla)
                      for regla in VECTORES},
        "explotables": sum(1 for v in vectores if v["explotable"] is True),
        "latencias": sum(1 for v in vectores if v["explotable"] is False),
        "higiene": higiene,
        "workflows": len(contenidos),
    }


def _registro_de_workflows(repositorio: str, token):
    registro, total, pagina = [], None, 1
    while True:
        trozo = _api("/repos/%s/actions/workflows?per_page=100&page=%d"
                     % (repositorio, pagina), token)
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
        raise ErrorDeLectura("registro truncado: total_count=%d, leidos=%d"
                             % (total, len(registro)))
    return registro


def auditar_seguridad_vivo(repositorio: str, ref=None, token=None, maximo=80) -> dict:
    if "/" not in repositorio:
        raise ErrorDeLectura("se espera owner/repo, llego %r" % repositorio)
    token = token if token is not None else _token()
    info = _api("/repos/" + repositorio, token)
    default_branch = info.get("default_branch") or "main"
    rama = ref or default_branch

    lista = _api("/repos/%s/contents/.github/workflows?ref=%s" % (repositorio, rama),
                 token, aceptar_404=True)
    if lista is None:
        raise ErrorDeLectura("%s no publica .github/workflows en `%s`" % (repositorio, rama))
    arbol = [entrada.get("path") or "" for entrada in lista
             if entrada.get("type") == "file" and _ruta_workflow(entrada.get("path") or "")]

    registro = _registro_de_workflows(repositorio, token)
    estados = {(entrada.get("path") or ""): (entrada.get("state") or "").strip()
               for entrada in registro}

    contenidos, no_leidos = {}, []
    for ruta in arbol[:maximo]:
        detalle = _api("/repos/%s/contents/%s?ref=%s" % (repositorio, ruta, rama),
                       token, aceptar_404=True)
        if detalle and detalle.get("content"):
            contenidos[ruta] = _decodificar(detalle)
        else:
            no_leidos.append(ruta)

    resultado = auditar_seguridad(contenidos, estados, repositorio)
    resultado.update({
        "sujeto": repositorio,
        "ref": rama,
        "rama_default": default_branch,
        "universo": {"arbol": len(arbol), "registro": len(registro),
                     "activos": sum(1 for ruta in arbol if estados.get(ruta) == "active")},
        "no_leidos": no_leidos + arbol[maximo:],
        "politica": buscar_politica_de_seguridad(repositorio, rama, token),
        "rc": RC_SILENCIO if resultado["vectores"] else RC_SANO,
    })
    return resultado


RUTAS_DE_POLITICA = ("SECURITY.md", ".github/SECURITY.md", "docs/SECURITY.md",
                     ".github/security.md", "SECURITY.rst")

_RE_URL = re.compile(r"https?://[^\s)>\]\"']+")


def buscar_politica_de_seguridad(repositorio: str, rama: str, token=None) -> dict:
    """Ruta y canal de divulgacion de la politica, o `NO_MEDIDO` si no hay.

    Sin canal privado no hay a quien reportar: el hallazgo no se puede entregar
    y se publica como tal en vez de inventar un buzon.
    """
    token = token if token is not None else _token()
    for ruta in RUTAS_DE_POLITICA:
        try:
            detalle = _api("/repos/%s/contents/%s?ref=%s" % (repositorio, ruta, rama),
                           token, aceptar_404=True)
        except ErrorDeLectura:
            # Un corte de red en la politica no borra los vectores ya leidos:
            # se publica NO_MEDIDO en vez de «no tiene politica».
            return {"ruta": None, "encontrada": None, "canales": [], "correos": [],
                    "privado": None}
        if not detalle or not detalle.get("content"):
            continue
        texto = _decodificar(detalle)
        canales = []
        for url in _RE_URL.findall(texto):
            if any(clave in url for clave in ("hackerone", "bugcrowd", "yeswehack",
                                              "security/advisories", "responsibledisclosure",
                                              "intigriti", "huntr", "openbugbounty")):
                canales.append(url)
        correos = re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", texto)
        return {"ruta": ruta, "encontrada": True,
                "canales": canales[:5], "correos": sorted(set(correos))[:5],
                "privado": bool(canales or correos)}
    return {"ruta": None, "encontrada": False, "canales": [], "correos": [],
            "privado": False}


def publicar_seguridad(resultado: dict, como_json=False) -> None:
    if como_json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2, sort_keys=True))
        return
    universo = resultado["universo"]
    print("SUJETO: %s @ %s" % (resultado.get("sujeto"), resultado.get("ref")))
    print("UNIVERSO: %d workflows en el arbol · %d activos · %d en el registro · "
          "%d leidos" % (universo["arbol"], universo["activos"], universo["registro"],
                         resultado["workflows"]))
    politica = resultado.get("politica") or {}
    print("POLITICA: %s" % (politica.get("ruta") if politica.get("encontrada")
                            else "NO_MEDIDO (sin SECURITY.md en la ref)"))
    for vector in resultado["vectores"]:
        print("  %-24s %-8s %-48s linea %-4d %s"
              % (vector["regla"], vector["severidad"], vector["workflow"],
                 vector["linea"],
                 "EXPLOTABLE" if vector["explotable"] else
                 ("LATENTE" if vector["explotable"] is False else "SIN_REGISTRO")))
        print("      %s" % vector["detalle"])
    print("VECTORES: %d · explotables=%d · latentes=%d"
          % (len(resultado["vectores"]), resultado["explotables"], resultado["latencias"]))
    higiene = resultado.get("higiene") or {}
    if higiene:
        print("HIGIENE: sin `permissions:`=%d de %d · `secrets: inherit`=%d (%d hacia "
              "otros repositorios)" % (higiene["sin_permissions"],
                                       higiene["sin_permissions"] + higiene["con_permissions"],
                                       higiene["secrets_inherit"],
                                       higiene["secrets_inherit_ajenos"]))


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

    # Reglas v0.1.4: el universo se cuenta, el hallazgo se discrimina.
    callado = "jobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hola\n"
    con_secreto = callado.replace("      - run: echo hola\n",
                                  "      - run: gh release create v1\n        env:\n"
                                  "          T: ${{ secrets.T }}\n")
    check(auditar_seguridad({".github/workflows/a.yml": callado})["vectores"] == [],
          "sin permissions y sin radio de dano es poblacion, no vector")
    check(auditar_seguridad({".github/workflows/a.yml": callado})["higiene"]["sin_permissions"] == 1,
          "y se cuenta como poblacion")
    check([v["regla"] for v in auditar_seguridad(
        {".github/workflows/a.yml": con_secreto})["vectores"]] == [V_PERMISOS],
        "secreto sin permissions acotados es vector")
    acotado = "permissions:\n  contents: read\n" + con_secreto
    check(auditar_seguridad({".github/workflows/a.yml": acotado})["vectores"] == [],
          "un permissions explicito cierra la regla")
    ajeno = ("permissions:\n  contents: read\njobs:\n  t:\n    runs-on: ubuntu-latest\n"
             "    uses: o/r/.github/workflows/x.yml@main\n    secrets: inherit\n")
    check([v["regla"] for v in auditar_seguridad(
        {".github/workflows/a.yml": ajeno})["vectores"]] == [V_SECRETS],
        "secrets inherit hacia otro repo es vector")
    check(auditar_seguridad({".github/workflows/a.yml": ajeno.replace(
        "o/r/.github/workflows/x.yml@main", "./.github/workflows/x.yml")})["vectores"] == [],
        "secrets inherit del propio repo no se juzga")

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
    parser.add_argument("--seguridad-ci", action="store_true",
                        help="audita vectores de seguridad en los workflows "
                             "(pull_request_target, workflow_run, @main, guardas "
                             "silenciadas, permisos sin acotar, secretos heredados)")
    parser.add_argument("--maximo", type=int, default=80,
                        help="workflows leidos por sujeto en --seguridad-ci")
    parser.add_argument("--json", action="store_true", help="recibo completo en JSON")
    parser.add_argument("--token", default=None, help="token de GitHub (o GITHUB_TOKEN/GH_TOKEN)")
    parser.add_argument("--self-test", action="store_true", help="canarios del lector")
    parser.add_argument("--version", action="version", version="ci-silence-audit " + __version__)
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    if args.seguridad_ci:
        try:
            if args.arbol_dir:
                import pathlib
                base = pathlib.Path(args.arbol_dir) / ".github" / "workflows"
                contenidos = {}
                for archivo in sorted(base.iterdir()) if base.is_dir() else []:
                    if archivo.is_file() and archivo.name.endswith(EXTENSIONES):
                        contenidos[PREFIJO + archivo.name] = archivo.read_text(
                            encoding="utf-8", errors="replace")
                resultado = auditar_seguridad(contenidos)
                resultado.update({"sujeto": str(args.arbol_dir), "ref": "(disco)",
                                  "rama_default": args.rama_default,
                                  "universo": {"arbol": len(contenidos),
                                               "activos": 0, "registro": 0},
                                  "no_leidos": [],
                                  "politica": {"ruta": None, "encontrada": None,
                                               "canales": [], "correos": [],
                                               "privado": None},
                                  "rc": RC_SILENCIO if resultado["vectores"] else RC_SANO})
            elif args.repositorio:
                resultado = auditar_seguridad_vivo(args.repositorio, args.ref,
                                                   args.token, maximo=args.maximo)
            else:
                parser.print_usage(sys.stderr)
                print("error: --seguridad-ci espera owner/repo o --arbol-dir", file=sys.stderr)
                return RC_NO_MEDIDO
        except (ErrorDeLectura, OSError) as error:
            print("NO_MEDIDO: %s" % error, file=sys.stderr)
            if args.json:
                print(json.dumps({"veredicto": "NO_MEDIDO", "rc": RC_NO_MEDIDO,
                                  "seguridad": True, "error": str(error)},
                                 ensure_ascii=False, indent=2))
            return RC_NO_MEDIDO
        publicar_seguridad(resultado, args.json)
        return resultado["rc"]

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
