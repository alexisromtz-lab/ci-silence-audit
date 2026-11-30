"""Barrido reproducible: audita una lista de repositorios y deja un recibo por sujeto.

No inventa nada nuevo: llama a `auditar_vivo` una vez por repositorio y sella cada
recibo con la huella del instrumento (version y commit) y la hora UTC, para que una
fila de la tabla se pueda reproducir contra el binario exacto que la produjo.

    GITHUB_TOKEN=... python3 tools/barrido.py --salida evidencia/barrido -- \
        psf/requests pallets/flask
"""

import argparse
import concurrent.futures
import datetime
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import ci_silence_audit as csa  # noqa: E402


def _nombre_archivo(repositorio):
    return repositorio.replace("/", "__") + ".json"


def _ahora():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def auditar(repositorio, token, commit):
    try:
        recibo = csa.auditar_vivo(repositorio, None, token)
    except Exception as error:  # noqa: BLE001 - un sujeto caido no puede borrar su fila
        recibo = {"sujeto": repositorio, "veredicto": "NO_MEDIDO",
                  "rc": csa.RC_NO_MEDIDO,
                  "error": "%s: %s" % (type(error).__name__, error)}
    recibo["instrumento"] = {"nombre": "ci-silence-audit",
                             "version": csa.__version__, "commit": commit}
    recibo["generado_utc"] = _ahora()
    return recibo


def fila(recibo):
    causa = recibo.get("apagados_por_causa") or {}
    return "\t".join(str(valor) for valor in (
        recibo.get("sujeto") or "-",
        recibo.get("ref") or "-",
        (recibo.get("universo") or {}).get("arbol", "-"),
        (recibo.get("particion") or {}).get(csa.ACTIVO, "-"),
        causa.get(csa.C_APAGADO_MANUAL, "-"),
        causa.get(csa.C_APAGADO_INACTIVIDAD, "-"),
        recibo.get("veredicto") or "NO_MEDIDO",
        recibo.get("rc", csa.RC_NO_MEDIDO),
    ))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="barrido")
    parser.add_argument("--salida", required=True,
                        help="directorio donde se guarda un recibo por sujeto")
    parser.add_argument("--commit", default=None,
                        help="commit del instrumento que se sella en cada recibo")
    parser.add_argument("--paralelo", type=int, default=1,
                        help="sujetos auditados a la vez (cada uno escribe su propio recibo)")
    parser.add_argument("repositorios", nargs="+", help="owner/repo, uno o varios")
    args = parser.parse_args(argv)

    token = csa._token()
    if not token:
        print("NO_MEDIDO: falta GITHUB_TOKEN o GH_TOKEN (el barrido hace muchas llamadas)",
              file=sys.stderr)
        return csa.RC_NO_MEDIDO

    destino = pathlib.Path(args.salida)
    destino.mkdir(parents=True, exist_ok=True)

    def una_vez(repositorio):
        recibo = auditar(repositorio, token, args.commit)
        (destino / _nombre_archivo(repositorio)).write_text(
            json.dumps(recibo, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
        return recibo

    print("sujeto\tref\tarbol\tactivos\ta_mano\tinactividad\tveredicto\trc")
    no_medidos = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.paralelo)) as pool:
        # `map` conserva el orden de entrada: la tabla no depende de quien acabe antes.
        for recibo in pool.map(una_vez, args.repositorios):
            print(fila(recibo))
            no_medidos += recibo["veredicto"] == "NO_MEDIDO"
    return csa.RC_NO_MEDIDO if no_medidos else csa.RC_SANO


if __name__ == "__main__":
    sys.exit(main())
