"""Pruebas del instrumento. Cubren las fronteras que deciden un veredicto."""

import json
import http.client
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import ci_silence_audit as csa  # noqa: E402


class LectorDeDisparadores(unittest.TestCase):
    def test_escalar(self):
        self.assertEqual(list(csa.leer_disparadores("on: push\njobs:\n  a:\n")), ["push"])

    def test_lista_en_linea(self):
        leidos = csa.leer_disparadores("on: [push, pull_request]\n")
        self.assertEqual(sorted(leidos), ["pull_request", "push"])

    def test_clave_citada(self):
        self.assertEqual(list(csa.leer_disparadores('"on": push\n')), ["push"])

    def test_bloque_con_filtro(self):
        texto = (
            "on:\n"
            "  push:\n"
            "    branches:\n"
            "      - main\n"
            "      - 'releases/**'\n"
            "    paths-ignore:\n"
            "      - 'docs/**'\n"
            "  schedule:\n"
            "    - cron: '0 3 * * *'\n"
            "jobs:\n"
            "  a:\n"
            "    runs-on: ubuntu-latest\n"
        )
        leidos = csa.leer_disparadores(texto)
        self.assertEqual(sorted(leidos), ["push", "schedule"])
        self.assertEqual(leidos["push"]["branches"], ["main", "releases/**"])
        self.assertIsNone(leidos["schedule"]["branches"])

    def test_evento_sin_filtro_es_none_no_vacio(self):
        leidos = csa.leer_disparadores("on:\n  pull_request:\n  push:\n    branches: [main]\n")
        self.assertIsNone(leidos["pull_request"]["branches"])
        self.assertEqual(leidos["push"]["branches"], ["main"])

    def test_sin_bloque_on(self):
        self.assertEqual(csa.leer_disparadores("jobs:\n  a:\n    runs-on: ubuntu-latest\n"), {})

    def test_forma_de_secuencia(self):
        # `on:` + lista de eventos. biomejs/biome y trpc/trpc la usan en main.
        texto = ("# Automatically labels PRs\nname: Label PRs\n\non:\n"
                 "  - pull_request_target\n\njobs:\n  triage:\n    runs-on: ubuntu-latest\n")
        self.assertEqual(list(csa.leer_disparadores(texto)), ["pull_request_target"])

    def test_forma_de_secuencia_con_varios_eventos(self):
        leidos = csa.leer_disparadores("on:\n  - push\n  - pull_request\njobs:\n  a:\n")
        self.assertEqual(sorted(leidos), ["pull_request", "push"])
        self.assertIsNone(leidos["push"]["branches"])


class VeredictoDeTrigger(unittest.TestCase):
    def clasificar(self, texto, rama="main", ramas=None):
        return csa.clasificar_disparador(texto, rama, ramas)

    def test_sano(self):
        salida = self.clasificar("on: push\n")
        self.assertEqual(salida["trigger"], csa.ALCANZABLE)
        self.assertIsNone(salida["causa"])

    def test_master_sin_lista_de_ramas_no_se_firma(self):
        # v0.1.1 afirmaba RAMA_INALCANZABLE aqui: un hecho que no habia medido.
        salida = self.clasificar("on:\n  push:\n    branches: [master]\n")
        self.assertEqual(salida["trigger"], csa.NO_MEDIDO)
        self.assertEqual(salida["causa"], csa.C_RAMA_NO_VERIFICADA)

    def test_master_viva_es_otra_rama(self):
        salida = self.clasificar("on:\n  push:\n    branches: [master]\n",
                                 ramas=["main", "master"])
        self.assertEqual(salida["trigger"], csa.OTRA_RAMA)
        self.assertEqual(salida["causa"], csa.C_SOLO_EN_OTRA_RAMA)

    def test_master_inexistente_es_fantasma(self):
        salida = self.clasificar("on:\n  push:\n    branches: [master]\n",
                                 ramas=["main", "dev"])
        self.assertEqual(salida["trigger"], csa.INALCANZABLE)
        self.assertEqual(salida["causa"], csa.C_RAMA_FANTASMA)

    def test_patron_con_mas_no_se_lee_literal(self):
        # `fnmatch` no entiende el `+` de GitHub: leia el patron como literal.
        texto = "on:\n  push:\n    branches: ['v[0-9]+-[0-9]+-test']\n"
        self.assertEqual(self.clasificar(texto, ramas=["main", "v1-2-test"])["causa"],
                         csa.C_SOLO_EN_OTRA_RAMA)
        self.assertEqual(self.clasificar(texto, ramas=["main"])["causa"],
                         csa.C_RAMA_FANTASMA)

    def test_lista_de_ramas_vacia_no_es_fantasma_de_ramas(self):
        # Una lista vacia de ramas vivas no es una lista ausente: es un cero.
        salida = self.clasificar("on:\n  push:\n    branches: [master]\n", ramas=[])
        self.assertEqual(salida["causa"], csa.C_RAMA_FANTASMA)

    def test_un_evento_que_alcanza_salva_al_workflow(self):
        # El defecto que este instrumento no puede cometer: falso rojo.
        texto = "on:\n  push:\n    branches: [master]\n  pull_request:\n"
        self.assertEqual(self.clasificar(texto)["trigger"], csa.ALCANZABLE)

    def test_comodin_de_subrama(self):
        texto = "on:\n  push:\n    branches: ['releases/**']\n"
        self.assertEqual(self.clasificar(texto, "releases/1.x")["trigger"], csa.ALCANZABLE)
        self.assertEqual(self.clasificar(texto, "main")["trigger"], csa.NO_MEDIDO)

    def test_comodin_de_prefijo(self):
        texto = "on:\n  push:\n    branches: ['ma*']\n"
        self.assertEqual(self.clasificar(texto)["trigger"], csa.ALCANZABLE)

    def test_branches_ignore_excluye_la_default(self):
        texto = "on:\n  push:\n    branches-ignore: [main]\n"
        salida = self.clasificar(texto)
        self.assertEqual(salida["trigger"], csa.OTRA_RAMA)
        self.assertEqual(salida["causa"], csa.C_EXCLUYE_TRONCO)
        self.assertIn("branches-ignore", salida["detalle"])

    def test_branches_ignore_de_otra_rama_no_afecta(self):
        texto = "on:\n  push:\n    branches-ignore: ['releases/**']\n"
        self.assertEqual(self.clasificar(texto)["trigger"], csa.ALCANZABLE)

    def test_branches_vacio_es_inalcanzable(self):
        texto = "on:\n  push:\n    branches: []\n"
        self.assertEqual(self.clasificar(texto)["trigger"], csa.INALCANZABLE)

    def test_solo_manual(self):
        salida = self.clasificar("on: workflow_dispatch\n")
        self.assertEqual(salida["trigger"], csa.INALCANZABLE)
        self.assertEqual(salida["causa"], csa.C_SIN_DISPARADOR)

    def test_reutilizable_no_es_silencio(self):
        salida = self.clasificar("on:\n  workflow_call:\n    inputs:\n      x:\n        type: string\n")
        self.assertEqual(salida["trigger"], csa.REUTILIZABLE)
        self.assertEqual(salida["causa"], csa.C_REUTILIZABLE)

    def test_manual_mas_reutilizable(self):
        salida = self.clasificar("on: [workflow_dispatch, workflow_call]\n")
        self.assertEqual(salida["trigger"], csa.REUTILIZABLE)

    def test_evento_fuera_de_la_lista_no_se_asume_vivo(self):
        salida = self.clasificar("on: eventos_del_futuro\n")
        self.assertEqual(salida["trigger"], csa.NO_MEDIDO)
        self.assertEqual(salida["causa"], csa.C_EVENTO_NO_RECONOCIDO)

    def test_evento_desconocido_junto_a_uno_conocido(self):
        salida = self.clasificar("on: [push, eventos_del_futuro]\n")
        self.assertEqual(salida["trigger"], csa.ALCANZABLE)

    def test_workflow_run_no_filtra_por_rama(self):
        salida = self.clasificar("on:\n  workflow_run:\n    workflows: [ci]\n    types: [completed]\n")
        self.assertEqual(salida["trigger"], csa.ALCANZABLE)

    def test_sin_on_es_no_medido(self):
        self.assertEqual(self.clasificar("jobs:\n  a:\n    runs-on: ubuntu-latest\n")["trigger"],
                         csa.NO_MEDIDO)


class Particion(unittest.TestCase):
    def registro(self, *pares):
        return [{"path": ruta, "state": estado} for ruta, estado in pares]

    def test_tres_clases(self):
        salida = csa.particionar(
            [".github/workflows/a.yml", ".github/workflows/b.yml", ".github/workflows/c.yml"],
            self.registro((".github/workflows/a.yml", "active"),
                          (".github/workflows/b.yml", "disabled_manually"),
                          (".github/workflows/c.yml", "disabled_inactivity")),
            {".github/workflows/a.yml": "on: push\n"}, "main")
        self.assertEqual(salida["particion"],
                         {csa.ACTIVO: 1, csa.APAGADO: 2, csa.SIN_REGISTRO: 0})
        self.assertEqual(salida["veredicto"], "SILENCIO")
        self.assertEqual(salida["rc"], csa.RC_SILENCIO)
        causas = {f["path"]: f["causa"] for f in salida["workflows"]}
        self.assertEqual(causas[".github/workflows/b.yml"], csa.C_APAGADO_MANUAL)
        self.assertEqual(causas[".github/workflows/c.yml"], csa.C_APAGADO_INACTIVIDAD)
        self.assertEqual(salida["apagados_por_causa"],
                         {csa.C_APAGADO_MANUAL: 1, csa.C_APAGADO_INACTIVIDAD: 1})

    def test_el_agregado_de_causas_separa_las_dos_historias(self):
        # Un cron que GitHub pauso solo no es una guarda que alguien apago: si el
        # agregado las suma, el recibo no permite distinguir la venta.
        salida = csa.particionar(
            [".github/workflows/a.yml", ".github/workflows/b.yml"],
            self.registro((".github/workflows/a.yml", "disabled_inactivity"),
                          (".github/workflows/b.yml", "disabled_inactivity")),
            {}, "main")
        self.assertEqual(salida["apagados_por_causa"],
                         {csa.C_APAGADO_MANUAL: 0, csa.C_APAGADO_INACTIVIDAD: 2})

    def test_sin_apagados_las_dos_causas_se_publican_en_cero(self):
        salida = csa.particionar([".github/workflows/a.yml"],
                                 self.registro((".github/workflows/a.yml", "active")),
                                 {".github/workflows/a.yml": "on: push\n"}, "main")
        self.assertEqual(salida["apagados_por_causa"],
                         {csa.C_APAGADO_MANUAL: 0, csa.C_APAGADO_INACTIVIDAD: 0})

    def test_sano(self):
        salida = csa.particionar([".github/workflows/a.yml"],
                                 self.registro((".github/workflows/a.yml", "active")),
                                 {".github/workflows/a.yml": "on: push\n"}, "main")
        self.assertEqual((salida["veredicto"], salida["rc"]), ("SANO", csa.RC_SANO))

    def test_estado_ilegible_no_es_activo(self):
        salida = csa.particionar([".github/workflows/a.yml"],
                                 self.registro((".github/workflows/a.yml", "borrado")),
                                 {".github/workflows/a.yml": "on: push\n"}, "main")
        self.assertEqual(salida["workflows"][0]["clase"], csa.SIN_REGISTRO)
        self.assertEqual(salida["rc"], csa.RC_SILENCIO)

    def test_sin_contenido_no_es_sano(self):
        salida = csa.particionar([".github/workflows/a.yml"],
                                 self.registro((".github/workflows/a.yml", "active")),
                                 {}, "main")
        self.assertEqual(salida["workflows"][0]["trigger"], csa.NO_MEDIDO)
        self.assertEqual((salida["veredicto"], salida["rc"]), ("PARCIAL", csa.RC_NO_MEDIDO))

    def test_universo_vacio_es_rc_2(self):
        salida = csa.particionar([], [], {}, "main")
        self.assertEqual((salida["veredicto"], salida["rc"]), ("UNIVERSO_VACIO", csa.RC_NO_MEDIDO))

    def test_ausente_del_arbol_se_nombra_y_no_vota(self):
        salida = csa.particionar([".github/workflows/a.yml"],
                                 self.registro((".github/workflows/a.yml", "active"),
                                               (".github/workflows/z.yml", "active")),
                                 {".github/workflows/a.yml": "on: push\n"}, "main")
        self.assertEqual(salida["fuera_de_la_ref"], [".github/workflows/z.yml"])
        self.assertEqual(salida["particion"][csa.ACTIVO], 1)
        self.assertEqual(salida["veredicto"], "SANO")

    def test_solo_manuales_se_nombran_como_tales(self):
        salida = csa.particionar([".github/workflows/a.yml"],
                                 self.registro((".github/workflows/a.yml", "active")),
                                 {".github/workflows/a.yml": "on: workflow_dispatch\n"}, "main")
        self.assertEqual((salida["veredicto"], salida["rc"]), ("SOLO_MANUAL", csa.RC_SILENCIO))

    def test_manual_mas_apagado_es_silencio(self):
        salida = csa.particionar(
            [".github/workflows/a.yml", ".github/workflows/b.yml"],
            self.registro((".github/workflows/a.yml", "active"),
                          (".github/workflows/b.yml", "disabled_manually")),
            {".github/workflows/a.yml": "on: workflow_dispatch\n"}, "main")
        self.assertEqual(salida["veredicto"], "SILENCIO")

    def test_registro_que_no_cubre_la_ref_no_es_silencio(self):
        salida = csa.particionar([".github/workflows/viejo.yml"], [],
                                 {".github/workflows/viejo.yml": "on: push\n"},
                                 "main", registro_autoritativo=False)
        self.assertEqual(salida["silenciosos"], 0)
        self.assertEqual(salida["workflows"][0]["causa"], csa.C_REGISTRO_NO_CUBRE)
        self.assertEqual((salida["veredicto"], salida["rc"]), ("PARCIAL", csa.RC_NO_MEDIDO))

    def test_en_la_rama_por_defecto_si_es_silencio(self):
        salida = csa.particionar([".github/workflows/a.yml"], [],
                                 {".github/workflows/a.yml": "on: push\n"}, "main")
        self.assertEqual(salida["veredicto"], "SILENCIO")

    def test_dinamicos_y_subcarpetas_no_entran(self):
        salida = csa.particionar(
            [".github/workflows/sub/anidado.yml", ".github/workflows/notas.txt",
             ".github/workflows/a.yml"],
            self.registro(("dynamic/dependabot/update-graph", "active"),
                          (".github/workflows/a.yml", "active")),
            {".github/workflows/a.yml": "on: push\n"}, "main")
        self.assertEqual(salida["universo"], {"arbol": 1, "registro": 1})

    def filtro_de_rama(self, ramas):
        return csa.particionar(
            [".github/workflows/a.yml"],
            self.registro((".github/workflows/a.yml", "active")),
            {".github/workflows/a.yml": "on:\n  push:\n    branches: [release]\n"},
            "main", ramas=ramas)

    def test_rama_viva_informa_y_no_vota(self):
        # El falso rojo que v0.1.1 publicaba: un filtro sobre la rama de release.
        salida = self.filtro_de_rama(["main", "release"])
        self.assertEqual((salida["veredicto"], salida["rc"]), ("SANO", csa.RC_SANO))
        self.assertEqual(salida["fuera_del_tronco"], [".github/workflows/a.yml"])
        self.assertEqual(salida["silenciosos"], 0)

    def test_rama_inexistente_vota_silencio(self):
        salida = self.filtro_de_rama(["main", "dev"])
        self.assertEqual(salida["veredicto"], "SILENCIO")
        self.assertEqual(salida["workflows"][0]["causa"], csa.C_RAMA_FANTASMA)

    def test_sin_lista_de_ramas_el_hueco_es_parcial(self):
        salida = self.filtro_de_rama(None)
        self.assertEqual((salida["veredicto"], salida["rc"]), ("PARCIAL", csa.RC_NO_MEDIDO))
        self.assertEqual(salida["no_verificadas"], [".github/workflows/a.yml"])
        self.assertIsNone(salida["ramas_medidas"])


class Replay(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = pathlib.Path(self.tmp.name)
        flujos = self.raiz / ".github" / "workflows"
        flujos.mkdir(parents=True)
        (flujos / "sano.yml").write_text("on: push\n", encoding="utf-8")
        (flujos / "muerto.yml").write_text(
            "on:\n  push:\n    branches: [master]\n", encoding="utf-8")
        self.registro = self.raiz / "registro.json"
        self.registro.write_text(json.dumps({"total_count": 2, "workflows": [
            {"path": ".github/workflows/sano.yml", "state": "active"},
            {"path": ".github/workflows/muerto.yml", "state": "active"},
        ]}), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_replay_por_cli(self):
        ramas = self.raiz / "ramas.json"
        ramas.write_text(json.dumps(["main", "dev"]), encoding="utf-8")
        rc = csa.main(["--arbol-dir", str(self.raiz), "--registro", str(self.registro),
                       "--rama-default", "main", "--ramas", str(ramas), "--json"])
        self.assertEqual(rc, csa.RC_SILENCIO)

    def test_replay_sin_ramas_no_inventa_el_fantasma(self):
        # Sin lista de ramas el filtro no se puede juzgar: NO_MEDIDO, no rojo.
        rc = csa.main(["--arbol-dir", str(self.raiz), "--registro", str(self.registro),
                       "--rama-default", "main", "--json"])
        self.assertEqual(rc, csa.RC_NO_MEDIDO)

    def test_replay_con_ramas_ilegibles_es_no_medido(self):
        ramas = self.raiz / "ramas.json"
        ramas.write_text('{"no": "es una lista"}', encoding="utf-8")
        rc = csa.main(["--arbol-dir", str(self.raiz), "--registro", str(self.registro),
                       "--ramas", str(ramas)])
        self.assertEqual(rc, csa.RC_NO_MEDIDO)

    def test_replay_sin_registro_es_no_medido(self):
        with self.assertRaises(csa.ErrorDeLectura):
            csa.auditar_disco(str(self.raiz), None, "main")

    def test_replay_sano(self):
        (self.raiz / ".github" / "workflows" / "muerto.yml").unlink()
        self.registro.write_text(json.dumps({"workflows": [
            {"path": ".github/workflows/sano.yml", "state": "active"}]}), encoding="utf-8")
        self.assertEqual(csa.main(["--arbol-dir", str(self.raiz),
                                   "--registro", str(self.registro)]), csa.RC_SANO)

    def test_cli_sin_argumentos(self):
        self.assertEqual(csa.main([]), csa.RC_NO_MEDIDO)

    def test_owner_repo_mal_formado(self):
        with self.assertRaises(csa.ErrorDeLectura):
            csa.auditar_vivo("sin-barra", None, None)

    def test_directorio_inexistente(self):
        with self.assertRaises(csa.ErrorDeLectura):
            csa.auditar_disco(str(self.raiz / "no-existe"), str(self.registro))


class RedRota(unittest.TestCase):
    """Un corte de red es falta de medicion, nunca un veredicto ni una excepcion suelta."""

    def setUp(self):
        self.original = csa.urllib.request.urlopen
        self.pausa = csa.PAUSA_REINTENTO
        csa.PAUSA_REINTENTO = 0

    def tearDown(self):
        csa.urllib.request.urlopen = self.original
        csa.PAUSA_REINTENTO = self.pausa

    def test_corte_a_media_respuesta_es_no_medido(self):
        def rompe(*args, **kwargs):
            raise http.client.RemoteDisconnected("Remote end closed connection without response")

        csa.urllib.request.urlopen = rompe
        with self.assertRaises(csa.ErrorDeLectura):
            csa._api("/repos/a/b", "token")

    def test_el_corte_pasajero_se_reintenta(self):
        class Respuesta:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return b'{"total_count": 1}'

        llamadas = []

        def falla_una_vez(*args, **kwargs):
            llamadas.append(1)
            if len(llamadas) == 1:
                raise ConnectionResetError("Connection reset by peer")
            return Respuesta()

        csa.urllib.request.urlopen = falla_una_vez
        self.assertEqual(csa._api("/repos/a/b", "token"), {"total_count": 1})
        self.assertEqual(len(llamadas), 2)

    def test_respuesta_ilegible_es_no_medido(self):
        class Respuesta:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return b"<html>502 Bad Gateway</html>"

        csa.urllib.request.urlopen = lambda *a, **k: Respuesta()
        with self.assertRaises(csa.ErrorDeLectura):
            csa._api("/repos/a/b", "token")


class RamasVivas(unittest.TestCase):
    """La lista de ramas es una medicion: si no se lee, no hay veredicto."""

    def setUp(self):
        self.original = csa._api

    def tearDown(self):
        csa._api = self.original

    def test_sin_red_devuelve_none_y_no_una_lista_vacia(self):
        # Una lista vacia afirmaria que el repo no tiene ramas: todo filtro
        # saldria fantasma. None es la direccion honesta.
        def rompe(*args, **kwargs):
            raise csa.ErrorDeLectura("sin red")

        csa._api = rompe
        self.assertIsNone(csa.ramas_del_repositorio("a/b", "token"))

    def test_pagina_hasta_la_ultima(self):
        paginas = {1: [{"name": "rama%03d" % i} for i in range(100)],
                   2: [{"name": "main"}]}

        def api(ruta, token=None):
            return paginas.get(int(ruta.rsplit("page=", 1)[1]), [])

        csa._api = api
        ramas = csa.ramas_del_repositorio("a/b", "token")
        self.assertEqual(len(ramas), 101)
        self.assertIn("main", ramas)

    def test_solo_se_pide_si_algun_filtro_la_necesita(self):
        self.assertFalse(csa._necesita_ramas({".github/workflows/a.yml": "on: push\n"}, "main"))
        self.assertTrue(csa._necesita_ramas(
            {".github/workflows/a.yml": "on:\n  push:\n    branches: [release]\n"}, "main"))


class Barrido(unittest.TestCase):
    def test_la_fila_del_barrido_separa_las_dos_causas(self):
        sys.path.insert(0, str(pathlib.Path(csa.__file__).resolve().parent / "tools"))
        import barrido

        recibo = {"sujeto": "a/b", "ref": "main", "universo": {"arbol": 2},
                  "particion": {csa.ACTIVO: 0}, "veredicto": "SILENCIO",
                  "rc": csa.RC_SILENCIO,
                  "apagados_por_causa": {csa.C_APAGADO_MANUAL: 1,
                                         csa.C_APAGADO_INACTIVIDAD: 3}}
        self.assertEqual(barrido.fila(recibo).split("\t"),
                         ["a/b", "main", "2", "0", "1", "3", "SILENCIO", "1"])

    def test_un_recibo_no_medido_no_inventa_conteos(self):
        sys.path.insert(0, str(pathlib.Path(csa.__file__).resolve().parent / "tools"))
        import barrido

        fila = barrido.fila({"sujeto": "a/b", "veredicto": "NO_MEDIDO", "rc": 2}).split("\t")
        self.assertEqual(fila[4:6], ["-", "-"])


class Contrato(unittest.TestCase):
    def test_canarios(self):
        self.assertEqual(csa.self_test(), csa.RC_SANO)

    def test_codigos_de_salida_distintos(self):
        self.assertEqual({csa.RC_SANO, csa.RC_SILENCIO, csa.RC_NO_MEDIDO}, {0, 1, 2})

    def test_todo_evento_automatico_es_conocido(self):
        for evento in csa.EVENTOS_AUTOMATICOS:
            self.assertNotIn(evento, (csa.EVENTO_MANUAL, csa.EVENTO_REUTILIZABLE))

    def test_los_que_filtran_por_rama_son_automaticos(self):
        for evento in csa.EVENTOS_CON_FILTRO_DE_RAMA:
            self.assertIn(evento, csa.EVENTOS_AUTOMATICOS)

    def test_sin_dependencias_externas(self):
        texto = pathlib.Path(csa.__file__).read_text(encoding="utf-8")
        for modulo in ("yaml", "requests", "click", "httpx"):
            self.assertNotIn("import %s" % modulo, texto)


if __name__ == "__main__":
    unittest.main()
