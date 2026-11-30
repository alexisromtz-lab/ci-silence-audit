"""Falsadores de las cuatro reglas de `--seguridad-ci`.

Cada regla se prueba por sus dos lados: el patron que debe dispararla y el
patron casi identico que no debe. El segundo lado es el que decide si el
instrumento sirve para un reporte privado: un falso positivo se paga con la
credibilidad del que lo firma.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import ci_silence_audit as csa  # noqa: E402


def _yaml(cuerpo: str) -> str:
    return "jobs:\n  trabajo:\n    runs-on: ubuntu-latest\n    steps:\n" + cuerpo


def _reglas(contenidos, estados=None, repositorio=None):
    return [vector["regla"]
            for vector in csa.auditar_seguridad(contenidos, estados, repositorio)["vectores"]]


def test_checkout_del_head_bajo_pull_request_target_dispara():
    texto = ("on:\n  pull_request_target:\n" + _yaml(
        "      - uses: actions/checkout@v4\n"
        "        with:\n"
        "          ref: ${{ github.event.pull_request.head.sha }}\n"))
    assert _reglas({".github/workflows/a.yml": texto}) == [csa.V_CHECKOUT_PR]


def test_pull_request_normal_no_dispara_aunque_clone_el_head():
    # La unica diferencia con el caso anterior es el evento, y es la que decide
    # si el token del PR es de solo lectura o de escritura sobre la base.
    texto = ("on:\n  pull_request:\n" + _yaml(
        "      - uses: actions/checkout@v4\n"
        "        with:\n"
        "          ref: ${{ github.event.pull_request.head.sha }}\n"))
    assert csa.V_CHECKOUT_PR not in _reglas({".github/workflows/a.yml": texto})


def test_checkout_sin_ref_bajo_pull_request_target_no_dispara():
    texto = ("on:\n  pull_request_target:\n"
             + _yaml("      - uses: actions/checkout@v4\n"))
    assert csa.V_CHECKOUT_PR not in _reglas({".github/workflows/a.yml": texto})


def test_accion_anclada_a_sha_de_40_hex_no_dispara_mutable():
    texto = ("permissions:\n  contents: write\n" + _yaml(
        "      - uses: some/action@" + "a" * 40 + "\n"))
    assert csa.V_REF_MUTABLE not in _reglas({".github/workflows/a.yml": texto})


def test_accion_anclada_a_version_no_dispara_mutable():
    texto = ("permissions: write-all\n" + _yaml(
        "      - uses: actions/checkout@v4\n"
        "      - uses: some/action@v2.3.1\n"))
    assert csa.V_REF_MUTABLE not in _reglas({".github/workflows/a.yml": texto})


def test_accion_anclada_a_rama_solo_dispara_si_el_workflow_es_privilegiado():
    mutable = _yaml("      - uses: some/action@main\n")
    con_permisos = "permissions:\n  contents: write\n" + mutable
    con_secretos = _yaml("      - uses: some/action@main\n"
                         "        with:\n"
                         "          token: ${{ secrets.TOKEN }}\n")
    sin_privilegio = _yaml("      - uses: some/action@main\n")
    assert _reglas({".github/workflows/a.yml": con_permisos}) == [csa.V_REF_MUTABLE]
    assert _reglas({".github/workflows/b.yml": con_secretos}) == [csa.V_REF_MUTABLE]
    assert _reglas({".github/workflows/c.yml": sin_privilegio}) == []


def test_continue_on_error_silencia_la_guarda_pero_no_el_upload():
    texto = _yaml(
        "      - name: Upload coverage\n"
        "        continue-on-error: true\n"
        "        run: echo subir\n"
        "      - name: Run security scan\n"
        "        continue-on-error: true\n"
        "        run: trivy fs .\n")
    vectores = csa.auditar_seguridad({".github/workflows/a.yml": texto})["vectores"]
    assert [v["regla"] for v in vectores] == [csa.V_GUARDA_SILENCIADA]
    assert vectores[0]["paso"] == "Run security scan"


def test_o_true_solo_cuenta_cuando_la_orden_es_una_guarda():
    texto = _yaml(
        "      - run: |\n"
        "          rm -rf /tmp/x || true\n"
        "          pytest -q || true\n")
    vectores = csa.auditar_seguridad({".github/workflows/a.yml": texto})["vectores"]
    assert [v["regla"] for v in vectores] == [csa.V_GUARDA_SILENCIADA]


def test_workflow_run_necesita_artefacto_y_ejecucion():
    solo_artefacto = ("on:\n  workflow_run:\n    types: [completed]\n" + _yaml(
        "      - uses: actions/download-artifact@v4\n"))
    con_ejecucion = solo_artefacto + "      - run: python artefacto/run.py\n"
    assert csa.V_WORKFLOW_RUN not in _reglas({".github/workflows/a.yml": solo_artefacto})
    assert _reglas({".github/workflows/b.yml": con_ejecucion}) == [csa.V_WORKFLOW_RUN]


def test_un_vector_en_workflow_apagado_es_latente_y_no_explotable():
    texto = ("on:\n  pull_request_target:\n" + _yaml(
        "      - uses: actions/checkout@v4\n"
        "        with:\n"
        "          ref: ${{ github.event.pull_request.head.sha }}\n"))
    ruta = ".github/workflows/a.yml"
    apagado = csa.auditar_seguridad({ruta: texto}, {ruta: "disabled_manually"})
    activo = csa.auditar_seguridad({ruta: texto}, {ruta: "active"})
    sin_registro = csa.auditar_seguridad({ruta: texto})
    assert (apagado["explotables"], apagado["latencias"]) == (0, 1)
    assert (activo["explotables"], activo["latencias"]) == (1, 0)
    # `None` no es falso: sin registro el vector no se publica como explotable.
    assert (sin_registro["explotables"], sin_registro["latencias"]) == (0, 0)
    assert sin_registro["vectores"][0]["explotable"] is None


def test_el_cuerpo_de_un_escalar_de_bloque_no_es_estructura():
    # `uses:` y `continue-on-error:` dentro de un `run: |` son texto del script:
    # leerlos como pasos inventaria vectores que no existen.
    texto = _yaml(
        "      - name: publicar\n"
        "        run: |\n"
        "          echo 'uses: some/action@main'\n"
        "          echo 'continue-on-error: true'\n")
    resultado = csa.auditar_seguridad(
        {".github/workflows/a.yml": "permissions: write-all\n" + texto})
    assert resultado["vectores"] == []


def test_la_cli_publica_el_recibo_de_seguridad_en_json(tmp_path):
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "a.yml").write_text(
        "on:\n  pull_request_target:\n"
        + _yaml("      - uses: actions/checkout@v4\n"
                "        with:\n"
                "          ref: ${{ github.event.pull_request.head.sha }}\n"),
        encoding="utf-8")
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "ci_silence_audit.py"), "--arbol-dir", str(tmp_path),
         "--seguridad-ci", "--json"],
        capture_output=True, text=True, check=False)
    recibo = json.loads(proceso.stdout)
    assert proceso.returncode == csa.RC_SILENCIO
    assert recibo["por_regla"][csa.V_CHECKOUT_PR] == 1
    assert recibo["vectores"][0]["explotable"] is None


def test_una_palabra_que_contiene_la_guarda_no_es_la_guarda():
    # Medido en huggingface/transformers: `mlinter-findings` contiene `lint`.
    texto = _yaml(
        "      - name: Download mlinter findings artifact\n"
        "        continue-on-error: true\n"
        "        uses: actions/download-artifact@" + "d" * 40 + "\n")
    assert _reglas({".github/workflows/a.yml": texto}) == []


def test_etiqueta_de_version_con_prefijo_de_accion_no_es_rama():
    # Medido en grafana/shared-workflows: la etiqueta se llama
    # `get-vault-secrets/v2.0.0`, no `v2.0.0`.
    texto = ("permissions:\n  contents: write\n" + _yaml(
        "      - uses: grafana/shared-workflows/actions/get-vault-secrets"
        "@get-vault-secrets/v2.0.0\n"
        "      - uses: errata-ai/vale-action@vale-action/v2\n"
        "      - uses: grafana/shared-workflows/actions/cleanup-branches@main\n"))
    assert _reglas({".github/workflows/a.yml": texto}) == [csa.V_REF_MUTABLE]


def test_el_true_de_limpieza_no_descarta_una_guarda():
    # Medido en grafana/grafana release-verify-packages.yml: la ruta del registro
    # dice `verify`, pero el paso limpia un proceso.
    texto = _yaml(
        "      - name: Cleanup verify process\n"
        "        if: always()\n"
        "        run: |\n"
        "          kill -9 \"$(cat /tmp/release-verify-deb.pid)\" || true\n"
        "      - name: Collect server logs\n"
        "        run: cat /tmp/release-verify-deb.log || true\n")
    assert _reglas({".github/workflows/a.yml": texto}) == []


def test_el_true_sobre_una_guarda_del_nombre_si_cuenta():
    texto = _yaml(
        "      - name: Run gofmt\n"
        "        run: gofmt -l . | tee /tmp/f || true\n")
    assert _reglas({".github/workflows/a.yml": texto}) == [csa.V_GUARDA_SILENCIADA]


def test_un_paso_que_decide_si_otro_corre_no_es_una_guarda():
    texto = _yaml(
        "      - name: Check if member of org\n"
        "        id: member\n"
        "        continue-on-error: true\n"
        "        uses: actions/github-script@" + "a" * 40 + "\n")
    assert _reglas({".github/workflows/a.yml": texto}) == []


def test_el_vector_publica_el_uses_no_solo_el_nombre():
    texto = ("permissions:\n  contents: write\n" + _yaml(
        "      - name: Get vault secrets\n"
        "        uses: o/r/actions/get-vault-secrets@main\n"))
    vector = csa.auditar_seguridad({".github/workflows/a.yml": texto})["vectores"][0]
    assert vector["paso"] == "Get vault secrets"
    assert vector["uso"] == "o/r/actions/get-vault-secrets@main"


def test_una_accion_compuesta_del_mismo_repo_no_es_de_terceros():
    texto = ("permissions:\n  contents: write\n" + _yaml(
        "      - uses: pytorch/pytorch/.github/actions/checkout-pytorch@main\n"))
    assert _reglas({".github/workflows/a.yml": texto}, repositorio="pytorch/pytorch") == []
    assert _reglas({".github/workflows/a.yml": texto},
                   repositorio="otro/repo") == [csa.V_REF_MUTABLE]


def test_un_upload_de_resultados_de_test_no_es_una_guarda():
    # Medido en pytorch/pytorch: el paso sube un registro; si falla se pierde
    # el registro, no la verificacion.
    texto = _yaml(
        "      - name: Configure AWS credentials for in-run test-result upload\n"
        "        continue-on-error: true\n"
        "        uses: aws-actions/configure-aws-credentials@" + "c" * 40 + "\n")
    assert _reglas({".github/workflows/a.yml": texto}) == []


def test_la_ruta_del_uses_no_aporta_la_guarda():
    # Medido en pytorch/pytorch: `pytorch/test-infra/...` aporta el token `test`.
    texto = _yaml(
        "      - name: Enable SSH for debugging\n"
        "        continue-on-error: true\n"
        "        uses: pytorch/test-infra/.github/actions/setup-ssh@main\n")
    assert _reglas({".github/workflows/a.yml": texto},
                   repositorio="pytorch/pytorch") == []
