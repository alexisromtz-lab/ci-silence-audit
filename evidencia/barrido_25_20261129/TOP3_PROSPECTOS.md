# Tres fichas ejecutivas — barrido del 30 de noviembre de 2026

Tres sujetos de la corrida B, elegidos por contundencia del hallazgo y no por tamaño del repo:
`apache/airflow` (11 de 67 workflows que no pueden correr solos), `biomejs/biome` (5 de 28, dos de
ellos apagados a mano) y `vercel/next.js` (3 de 29 en `canary`).

Cada ficha sigue [`../../PLANTILLA_REPORTE.md`](../../PLANTILLA_REPORTE.md) y se sostiene con su
recibo: `apache__airflow.json`, `biomejs__biome.json`, `vercel__next.js.json`, en esta misma carpeta.
Ninguna ficha pide acceso al repositorio del prospecto: el diagnóstico se reproduce en un comando.

---

# Reporte de silencio en CI — `apache/airflow`

**Sujeto:** `apache/airflow` · **rama auditada:** `main` · **fecha:** 2026-11-30 (UTC)
**Recibo:** [`apache__airflow.json`](apache__airflow.json) · instrumento `ci-silence-audit 0.1.1` @ `e69c6b2`

**Comando de verificación (lo corre el cliente, sin darnos acceso):**

```bash
GITHUB_TOKEN=<token con actions: read> \
uvx --from git+https://github.com/alexisromtz-lab/ci-silence-audit \
  ci-silence-audit apache/airflow --json > recibo.json
```

## 1. Resumen en una frase

**11** de **67** workflows declarados en `main` no pueden ejecutarse solos: **2** apagados a mano,
**7** sólo manuales y **2** con filtro de rama que no cubre `main`. Veredicto: `SILENCIO`, RC `1`.

## 2. La tabla

| # | workflow | estado en el registro | causa | por qué no corre |
|---|---|---|---|---|
| 1 | `.github/workflows/ci-image-build.yml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 2 | `.github/workflows/prod-image-build.yml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 3 | `.github/workflows/refresh-image-registry-cache.yml` | `active` | `RAMA_INALCANZABLE` | `push[branches]` filtra `v[0-9]+-[0-9]+-test` y `providers-*/v[0-9]+-[0-9]+`, no `main` |
| 4 | `.github/workflows/update-constraints-on-push-stable.yml` | `active` | `RAMA_INALCANZABLE` | `push[branches]` filtra `v[0-9]+-[0-9]+-stable`, no `main` |
| 5 | `.github/workflows/java-sdk-dependabot-verification-metadata.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 6 | `.github/workflows/publish-docs-to-s3.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 7 | `.github/workflows/refresh-constraints.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 8 | `.github/workflows/registry-backfill.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 9 | `.github/workflows/release-constraints.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 10 | `.github/workflows/release_dockerhub_image.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 11 | `.github/workflows/ts-sdk-release.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |

Las filas 1 y 2 son las que muerden: `ci-image-build` y `prod-image-build` construyen las imágenes
de CI y de producción. Están apagadas a mano en `main`, y el registro de Actions guarda ese estado
sin fecha de caducidad.

## 3. Las tres preguntas que este reporte no contesta

1. **¿Debía estar encendido?** Lo sabe el dueño. El registro dice qué pasa, no qué querías.
2. **¿Los que corren pasan?** Aquí se mide alcance, no resultado verde.
3. **¿Cuánto cuesta?** Un workflow apagado no gasta minutos; gasta confianza.

## 4. Qué NO es un hallazgo

- `ci.yml` y otros 10 archivos que aparecen en el registro pero ya no están en `main`
  (`FUERA_DE_LA_REF`, 10 en este sujeto): no votan en el veredicto.
- Los 7 workflows "sólo manuales" pueden ser herramientas de release a propósito: se nombran, no se
  declaran defecto.
- Las filas 3 y 4 filtran ramas de release que existen por diseño; el hallazgo es que **no corren
  en `main`**, no que la rama esté rota.

## 5. Alcance de la entrega

- Duración: 1 hora de operación, sin acceso de escritura al repositorio.
- Entrega: este reporte + `recibo.json` (el JSON completo, sin recortes).
- Precio: **USD 200–400 por repositorio**, según tamaño del árbol de workflows.
- Qué se necesita del cliente: un token de lectura (`actions: read`, `contents: read`) o una copia
  del JSON de `GET /repos/apache/airflow/actions/workflows`.

## 6. Verificación de la entrega

El cliente reproduce el comando del encabezado y compara fila por fila. Cualquier discrepancia se
resuelve contra el `recibo.json` de la fecha declarada, no contra el estado de hoy: un workflow
encendido después de la auditoría no invalida el hallazgo, lo fecha.

---

# Reporte de silencio en CI — `biomejs/biome`

**Sujeto:** `biomejs/biome` · **rama auditada:** `main` · **fecha:** 2026-11-30 (UTC)
**Recibo:** [`biomejs__biome.json`](biomejs__biome.json) · instrumento `ci-silence-audit 0.1.1` @ `e69c6b2`

**Comando de verificación (lo corre el cliente, sin darnos acceso):**

```bash
GITHUB_TOKEN=<token con actions: read> \
uvx --from git+https://github.com/alexisromtz-lab/ci-silence-audit \
  ci-silence-audit biomejs/biome --json > recibo.json
```

## 1. Resumen en una frase

**5** de **28** workflows declarados en `main` no pueden ejecutarse solos: **2** apagados a mano,
**3** sólo manuales, **0** con filtro de rama fuera de `main`. Veredicto: `SILENCIO`, RC `1`.

## 2. La tabla

| # | workflow | estado en el registro | causa | por qué no corre |
|---|---|---|---|---|
| 1 | `.github/workflows/release_cli.yml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 2 | `.github/workflows/release_js_api.yml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 3 | `.github/workflows/beta.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 4 | `.github/workflows/beta_js_api.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 5 | `.github/workflows/verify-crates.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |

Las dos filas apagadas son los dos caminos de release —CLI y API de JS— del mismo producto. Un
release que se hace a mano no deja huella de que se haya hecho.

## 3. Las tres preguntas que este reporte no contesta

1. **¿Debía estar encendido?** Lo sabe el dueño. El registro dice qué pasa, no qué querías.
2. **¿Los que corren pasan?** Aquí se mide alcance, no resultado verde.
3. **¿Cuánto cuesta?** Un workflow apagado no gasta minutos; gasta confianza.

## 4. Qué NO es un hallazgo

- Las 12 entradas del registro que ya no están en `main` (`FUERA_DE_LA_REF`, 40 entradas de
  registro contra 28 archivos en el árbol): no votan.
- `beta.yml` y `beta_js_api.yml` disparados a mano pueden ser el diseño correcto para un pre-release.

## 5. Alcance de la entrega

- Duración: 1 hora de operación, sin acceso de escritura al repositorio.
- Entrega: este reporte + `recibo.json` (el JSON completo, sin recortes).
- Precio: **USD 200–400 por repositorio**, según tamaño del árbol de workflows.
- Qué se necesita del cliente: un token de lectura (`actions: read`, `contents: read`) o una copia
  del JSON de `GET /repos/biomejs/biome/actions/workflows`.

## 6. Verificación de la entrega

El cliente reproduce el comando del encabezado y compara fila por fila. Cualquier discrepancia se
resuelve contra el `recibo.json` de la fecha declarada, no contra el estado de hoy: un workflow
encendido después de la auditoría no invalida el hallazgo, lo fecha.

---

# Reporte de silencio en CI — `vercel/next.js`

**Sujeto:** `vercel/next.js` · **rama auditada:** `canary` · **fecha:** 2026-11-30 (UTC)
**Recibo:** [`vercel__next.js.json`](vercel__next.js.json) · instrumento `ci-silence-audit 0.1.1` @ `e69c6b2`

**Comando de verificación (lo corre el cliente, sin darnos acceso):**

```bash
GITHUB_TOKEN=<token con actions: read> \
uvx --from git+https://github.com/alexisromtz-lab/ci-silence-audit \
  ci-silence-audit vercel/next.js --json > recibo.json
```

## 1. Resumen en una frase

**3** de **29** workflows declarados en `canary` no pueden ejecutarse solos: **1** apagado a mano,
**2** sólo manuales, **0** con filtro de rama fuera de `canary`. Veredicto: `SILENCIO`, RC `1`.

## 2. La tabla

| # | workflow | estado en el registro | causa | por qué no corre |
|---|---|---|---|---|
| 1 | `.github/workflows/turbopack-benchmark.yml` | `disabled_manually` | `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| 2 | `.github/workflows/create_release_branch.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |
| 3 | `.github/workflows/release-next-rspack.yml` | `active` | `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch` |

Este sujeto es la prueba de que el instrumento no infla: 26 de 29 workflows corren solos en `canary`
y sólo uno está apagado. El hallazgo es pequeño y por eso es creíble.

## 3. Las tres preguntas que este reporte no contesta

1. **¿Debía estar encendido?** Lo sabe el dueño. El registro dice qué pasa, no qué querías.
2. **¿Los que corren pasan?** Aquí se mide alcance, no resultado verde.
3. **¿Cuánto cuesta?** Un workflow apagado no gasta minutos; gasta confianza.

## 4. Qué NO es un hallazgo

- Las 12 entradas del registro que ya no están en `canary` (`FUERA_DE_LA_REF`, 41 entradas contra 29
  archivos): no votan.
- `create_release_branch.yml` disparado a mano es probablemente el diseño correcto.

## 5. Alcance de la entrega

- Duración: 1 hora de operación, sin acceso de escritura al repositorio.
- Entrega: este reporte + `recibo.json` (el JSON completo, sin recortes).
- Precio: **USD 200–400 por repositorio**, según tamaño del árbol de workflows.
- Qué se necesita del cliente: un token de lectura (`actions: read`, `contents: read`) o una copia
  del JSON de `GET /repos/vercel/next.js/actions/workflows`.

## 6. Verificación de la entrega

El cliente reproduce el comando del encabezado y compara fila por fila. Cualquier discrepancia se
resuelve contra el `recibo.json` de la fecha declarada, no contra el estado de hoy: un workflow
encendido después de la auditoría no invalida el hallazgo, lo fecha.
