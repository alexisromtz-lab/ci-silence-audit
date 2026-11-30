# Cuatro fichas ejecutivas — barrido del 30 de noviembre de 2026 (instrumento 0.1.2)

Cuatro sujetos de la corrida C, elegidos por contundencia del hallazgo y no por tamaño del repo:
`tenstorrent/tt-metal` (167 de 221 workflows que no pueden correr solos), `apache/airflow` (9 de 67,
dos de ellos apagados a mano) y, en la categoría que resultó ser el mercado real, `streamlit/streamlit`
y `prisma/prisma` (7 workflows cada uno, todos manuales, en el camino de release).

Cada ficha sigue [`../../PLANTILLA_REPORTE.md`](../../PLANTILLA_REPORTE.md) y se sostiene con su
recibo: `tenstorrent__tt-metal.json`, `apache__airflow.json`, `streamlit__streamlit.json`,
`prisma__prisma.json`, en esta misma carpeta. Ninguna ficha pide acceso al repositorio del prospecto:
el diagnóstico se reproduce en un comando.

---

# Reporte de silencio en CI — `tenstorrent/tt-metal`

**Sujeto:** `tenstorrent/tt-metal` · **rama auditada:** `main` · **fecha:** 2026-11-30 (UTC)
**Recibo:** [`tenstorrent__tt-metal.json`](tenstorrent__tt-metal.json) · instrumento `ci-silence-audit 0.1.2` @ `db84813`
**Cadencia de release:** `NO_MEDIDO` — la respuesta de `GET /releases` se corta (`socket.timeout`) incluso con páginas de 30; el sujeto no se excluye de la ficha, se declara el hueco. Ver [`cadencia_31.json`](cadencia_31.json).

**Comando de verificación (lo corre el cliente, sin darnos acceso):**

```bash
GITHUB_TOKEN=<token con actions: read> \
uvx --from git+https://github.com/alexisromtz-lab/ci-silence-audit@v0.1.2 \
  ci-silence-audit tenstorrent/tt-metal --json > recibo.json
```

## 1. Resumen en una frase

**167** de **221** workflows declarados en `main` no pueden ejecutarse solos: **162** apagados a mano
y **5** sólo manuales. Veredicto: `SILENCIO`, RC `1`.

## 2. La tabla (extracto de 7 de 167)

| # | workflow | estado en el registro | causa | por qué no corre |
|---|---|---|---|---|
| 1 | `.github/workflows/_unit-tests-infra.yaml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 2 | `.github/workflows/_test-wheels-impl.yaml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 3 | `.github/workflows/_auto-retry-post-commit.yaml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 4 | `.github/workflows/auto-approve.yaml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 5 | `.github/workflows/aggregate-workflow-data.yaml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 6 | `.github/workflows/all-model-tests.yaml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 7 | `.github/workflows/llk-pr-review.yaml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |

Los 162 apagados incluyen las suites unitarias de infraestructura, la construcción de wheels y el
auto-reintento del post-commit. El registro guarda ese estado sin fecha de caducidad: nada distingue
«lo apagué el martes para desbloquear un PR» de «esto lleva seis meses muerto».

## 3. Las tres preguntas que este reporte no contesta

1. **¿Debía estar encendido?** Lo sabe el dueño. El registro dice qué pasa, no qué querías.
2. **¿Los que corren pasan?** Aquí se mide alcance, no resultado verde.
3. **¿Cuánto cuesta?** Un workflow apagado no gasta minutos; gasta confianza.

## 4. Qué NO es un hallazgo

- 90 entradas del registro ya no están en `main` (`FUERA_DE_LA_REF`): se publican y no votan.
- Los 54 workflows activos que sí pueden correr solos: no se cuentan como hallazgo.

## 5. Alcance de la entrega

- Duración: 1 hora de operación, sin acceso de escritura al repositorio.
- Entrega: este reporte + `recibo.json` (el JSON completo, sin recortes).
- Precio: **USD 400** (árbol de 221 workflows, el mayor de la muestra).
- Qué se necesita del cliente: un token de lectura (`actions: read`, `contents: read`).

## 6. Verificación de la entrega

El cliente reproduce el comando del encabezado y compara fila por fila. Cualquier discrepancia se
resuelve contra el `recibo.json` de la fecha declarada, no contra el estado de hoy.

---

# Reporte de silencio en CI — `apache/airflow`

**Sujeto:** `apache/airflow` · **rama auditada:** `main` · **fecha:** 2026-11-30 (UTC)
**Recibo:** [`apache__airflow.json`](apache__airflow.json) · instrumento `ci-silence-audit 0.1.2` @ `db84813`
**Cadencia de release:** **23** releases en los últimos 12 meses (una cada **11** días), con **9** workflows que sólo corren a mano. Ver [`cadencia_31.json`](cadencia_31.json).

## 1. Resumen en una frase

**9** de **67** workflows declarados en `main` no pueden ejecutarse solos: **2** apagados a mano y
**7** sólo manuales. Otros **2** corren fuera del tronco por diseño y se listan sin contarse.
Veredicto: `SILENCIO`, RC `1`.

## 2. La tabla (las 9 que votan)

| # | workflow | estado en el registro | causa | por qué no corre |
|---|---|---|---|---|
| 1 | `.github/workflows/ci-image-build.yml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 2 | `.github/workflows/prod-image-build.yml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 3 | `.github/workflows/java-sdk-dependabot-verification-metadata.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 4 | `.github/workflows/publish-docs-to-s3.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 5 | `.github/workflows/refresh-constraints.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 6 | `.github/workflows/registry-backfill.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 7 | `.github/workflows/release-constraints.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 8 | `.github/workflows/release_dockerhub_image.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 9 | `.github/workflows/ts-sdk-release.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |

Las filas 1 y 2 son las que muerden: `ci-image-build` y `prod-image-build` construyen las imágenes de
CI y de producción. Están apagadas a mano en `main`.

**Y dos que este instrumento ya no cuenta** (0.1.1 las publicaba como `RAMA_INALCANZABLE`):
`refresh-image-registry-cache.yml` y `update-constraints-on-push-stable.yml` filtran
`v[0-9]+-[0-9]+-test` / `v*-stable`, y esas ramas **existen** —se leyeron 252— así que corren allí a
propósito. Se informan como `SOLO_EN_OTRA_RAMA` y no se cobran.

## 3. Las tres preguntas que este reporte no contesta

1. **¿Debía estar encendido?** Lo sabe el dueño. El registro dice qué pasa, no qué querías.
2. **¿Los que corren pasan?** Aquí se mide alcance, no resultado verde.
3. **¿Cuánto cuesta?** Un workflow apagado no gasta minutos; gasta confianza.

## 4. Qué NO es un hallazgo

- Los 2 filtros de versión que apuntan a ramas vivas (`FUERA_DEL_TRONCO`): no votan.
- 10 entradas del registro que ya no están en `main` (`FUERA_DE_LA_REF`): no votan.

## 5. Alcance de la entrega

- Precio: **USD 300** (árbol de 67 workflows).
- Qué se necesita del cliente: un token de lectura (`actions: read`, `contents: read`).

## 6. Verificación de la entrega

Idéntica a la ficha anterior: se reproduce el comando y se compara fila por fila.

---

# Reporte de automatización manual en CI — `streamlit/streamlit`

**Sujeto:** `streamlit/streamlit` · **rama auditada:** `develop` · **fecha:** 2026-11-30 (UTC)
**Recibo:** [`streamlit__streamlit.json`](streamlit__streamlit.json) · instrumento `ci-silence-audit 0.1.2` @ `db84813`
**Cadencia de release:** **23** releases en los últimos 12 meses (una cada **13** días), y sus **7** workflows silenciosos son todos manuales. Ver [`cadencia_31.json`](cadencia_31.json).

## 1. Resumen en una frase

**7** de **47** workflows declarados en `develop` no pueden ejecutarse solos, y ninguno está apagado:
los 7 sólo admiten `workflow_dispatch`. Son la cadena de release completa. Veredicto: `SOLO_MANUAL`,
RC `1`.

## 2. La tabla

| # | workflow | estado en el registro | causa | por qué no corre |
|---|---|---|---|---|
| 1 | `.github/workflows/release.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 2 | `.github/workflows/release-branch-creation.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 3 | `.github/workflows/release-tag-and-pr-creation.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 4 | `.github/workflows/patch-release-branch-creation.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 5 | `.github/workflows/cherry-pick-to-release-branch.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 6 | `.github/workflows/publish-component-v2-lib.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 7 | `.github/workflows/bump-component-v2-lib.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |

Esta es la categoría que el barrido reveló como mercado: no hay ninguna guarda muerta, hay **siete
pasos de release que dependen de que una persona se acuerde del orden**. El coste no es el workflow
apagado, es el release que se salta un paso y nadie lo nota hasta el hotfix.

## 3. Las tres preguntas que este reporte no contesta

1. **¿Debía estar encendido?** Lo sabe el dueño. Un release manual puede ser política.
2. **¿Los que corren pasan?** Aquí se mide alcance, no resultado verde.
3. **¿Cuánto cuesta?** Un paso manual no gasta minutos; gasta un release distinto cada vez.

## 4. Qué NO es un hallazgo

- 7 entradas del registro que ya no están en `develop` (`FUERA_DE_LA_REF`): no votan.
- Los 40 workflows que sí corren solos: no se cuentan.

## 5. Alcance de la entrega

- Precio: **USD 250** (árbol de 47 workflows, hallazgo de proceso y no de guarda muerta).
- Qué se necesita del cliente: un token de lectura (`actions: read`, `contents: read`).

## 6. Verificación de la entrega

Idéntica a las anteriores.

---

# Reporte de automatización manual en CI — `prisma/prisma`

**Sujeto:** `prisma/prisma` · **rama auditada:** `main` · **fecha:** 2026-11-30 (UTC)
**Recibo:** [`prisma__prisma.json`](prisma__prisma.json) · instrumento `ci-silence-audit 0.1.2` @ `db84813`
**Cadencia de release:** **43** releases en los últimos 12 meses (una cada **2** días), y sus **7** workflows silenciosos son todos manuales. Ver [`cadencia_31.json`](cadencia_31.json).

## 1. Resumen en una frase

**7 de 18** workflows declarados en `main` —el **39 %** del árbol— sólo admiten `workflow_dispatch`, y
ninguno está apagado. Veredicto: `SOLO_MANUAL`, RC `1`.

## 2. La tabla

| # | workflow | estado en el registro | causa | por qué no corre |
|---|---|---|---|---|
| 1 | `.github/workflows/integration.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 2 | `.github/workflows/record-cli.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 3 | `.github/workflows/v7-daily-buildpulse.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 4 | `.github/workflows/v7-daily-test.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 5 | `.github/workflows/v7-manage-dist-tag.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 6 | `.github/workflows/v7-update-engines-version.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 7 | `.github/workflows/v7-update-studio-version.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |

Dos de ellos llevan `daily` en el nombre y no tienen cron: `v7-daily-buildpulse` y `v7-daily-test`
sólo se disparan a mano. El nombre promete una cadencia que el `on:` no implementa, y eso no lo
detecta un revisor leyendo un diff.

## 3. Las tres preguntas que este reporte no contesta

1. **¿Debía estar encendido?** Lo sabe el dueño.
2. **¿Los que corren pasan?** Aquí se mide alcance, no resultado verde.
3. **¿Cuánto cuesta?** Un `daily` manual no es diario: es cuando alguien se acuerda.

## 4. Qué NO es un hallazgo

- 8 entradas del registro que ya no están en `main` (`FUERA_DE_LA_REF`): no votan.

## 5. Alcance de la entrega

- Precio: **USD 200** (árbol de 18 workflows).
- Qué se necesita del cliente: un token de lectura (`actions: read`, `contents: read`).

## 6. Verificación de la entrega

Idéntica a las anteriores.
