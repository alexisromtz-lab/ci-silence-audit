"""Caza reproducible de vectores CI/CD: un recibo por repositorio.

Llama a `auditar_seguridad_vivo` una vez por sujeto y sella el recibo con la
huella del instrumento, para que un dossier privado se pueda reproducir contra
el binario exacto que lo produjo. Solo lee: no abre issues, ni PRs, ni envia
nada a nadie.

    GITHUB_TOKEN=... python3 tools/caza_seguridad_ci.py --salida evidencia/caza -- \
        huggingface/transformers grafana/grafana
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import ci_silence_audit as csa  # noqa: E402


def _ahora():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def auditar(repositorio, token, commit, maximo):
    try:
        recibo = csa.auditar_seguridad_vivo(repositorio, None, token, maximo=maximo)
    except Exception as error:  # noqa: BLE001 - un sujeto caido no puede borrar su fila
        recibo = {"sujeto": repositorio, "rc": csa.RC_NO_MEDIDO,
                  "error": "%s: %s" % (type(error).__name__, error)}
    recibo["instrumento"] = {"nombre": "ci-silence-audit", "modo": "seguridad-ci",
                             "version": csa.__version__, "commit": commit}
    recibo["generado_utc"] = _ahora()
    return recibo


def fila(recibo):
    universo = recibo.get("universo") or {}
    politica = recibo.get("politica") or {}
    por_regla = recibo.get("por_regla") or {}
    higiene = recibo.get("higiene") or {}
    return "\t".join(str(valor) for valor in (
        recibo.get("sujeto") or "-",
        recibo.get("ref") or "-",
        universo.get("arbol", "-"),
        universo.get("activos", "-"),
        recibo.get("workflows", "-"),
        len(recibo.get("vectores") or []),
        recibo.get("explotables", "-"),
        por_regla.get(csa.V_CHECKOUT_PR, "-"),
        por_regla.get(csa.V_WORKFLOW_RUN, "-"),
        por_regla.get(csa.V_REF_MUTABLE, "-"),
        por_regla.get(csa.V_GUARDA_SILENCIADA, "-"),
        por_regla.get(csa.V_PERMISOS, "-"),
        por_regla.get(csa.V_SECRETS, "-"),
        higiene.get("sin_permissions", "-"),
        higiene.get("con_permissions", "-"),
        higiene.get("secrets_inherit", "-"),
        higiene.get("secrets_inherit_ajenos", "-"),
        politica.get("ruta") or "SIN_POLITICA",
        (politica.get("canales") or ["-"])[0],
        recibo.get("rc", csa.RC_NO_MEDIDO),
    ))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="caza_seguridad_ci")
    parser.add_argument("--salida", required=True)
    parser.add_argument("--commit", default=None)
    parser.add_argument("--maximo", type=int, default=80)
    parser.add_argument("--paralelo", type=int, default=1)
    parser.add_argument("repositorios", nargs="+")
    args = parser.parse_args(argv)

    token = csa._token()
    if not token:
        print("NO_MEDIDO: falta GITHUB_TOKEN o GH_TOKEN (25 sujetos sin token son 60 "
              "peticiones/hora)", file=sys.stderr)
        return csa.RC_NO_MEDIDO

    destino = pathlib.Path(args.salida)
    destino.mkdir(parents=True, exist_ok=True)

    def una_vez(repositorio):
        recibo = auditar(repositorio, token, args.commit, args.maximo)
        (destino / (repositorio.replace("/", "__") + ".json")).write_text(
            json.dumps(recibo, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
        return recibo

    print("sujeto\tref\tarbol\tactivos\tleidos\tvectores\texplotables\t"
          "checkout_pr\tworkflow_run\tref_mutable\tguarda\tpermisos\tsecretos\t"
          "sin_permissions\tcon_permissions\tsecrets_inherit\tinherited_ajenos\t"
          "politica\tcanal\trc")
    no_medidos = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.paralelo)) as pool:
        for recibo in pool.map(una_vez, args.repositorios):
            print(fila(recibo))
            no_medidos += recibo.get("rc") == csa.RC_NO_MEDIDO
    return csa.RC_NO_MEDIDO if no_medidos else csa.RC_SANO


if __name__ == "__main__":
    sys.exit(main())
