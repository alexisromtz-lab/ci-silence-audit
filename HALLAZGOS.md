# Hallazgos medidos

Dos corridas, sólo lectura, sobre la rama por defecto de cada repositorio.

| corrida | fecha (UTC) | instrumento | sujetos |
|---|---|---|---|
| A | 2026-11-29 | `ci-silence-audit 0.1.0` | 6 |
| B | 2026-11-30T02:26Z | `ci-silence-audit 0.1.1` @ `e69c6b2` | 25 |

Cualquiera reproduce una fila con el comando de la cabecera.

```bash
uvx --from git+https://github.com/alexisromtz-lab/ci-silence-audit ci-silence-audit <owner/repo>
```

## Corrida B — 25 repositorios, instrumento 0.1.1

Los 25 recibos están en [`evidencia/barrido_25_20261129/`](evidencia/barrido_25_20261129/), uno por
sujeto, con la versión, el commit del instrumento y la hora UTC dentro del archivo. El barrido se
reproduce entero con:

```bash
GITHUB_TOKEN=... python3 tools/barrido.py --salida evidencia/barrido_25_20261129 \
  --commit "$(git rev-parse --short HEAD)" --paralelo 4 <owner/repo>...
```

Ordenada por severidad: primero los que tienen apagados a mano, luego por workflows que no pueden
correr, luego por tamaño del árbol.

| repositorio | rama | workflows en el árbol | activos | apagados a mano | por inactividad | sólo `workflow_dispatch` | rama inalcanzable | veredicto | RC |
|---|---|---|---|---|---|---|---|---|---|
| apache/airflow | main | 67 | 65 | **2** | 0 | 7 | 2 | SILENCIO | 1 |
| biomejs/biome | main | 28 | 26 | **2** | 0 | 3 | 0 | SILENCIO | 1 |
| colinhacks/zod | main | 8 | 7 | **1** | 0 | 2 | 0 | SILENCIO | 1 |
| vercel/next.js | canary | 29 | 28 | **1** | 0 | 2 | 0 | SILENCIO | 1 |
| gradio-app/gradio | main | 25 | 25 | 0 | 0 | 0 | 1 | SILENCIO | 1 |
| prisma/prisma | main | 18 | 18 | 0 | 0 | 7 | 0 | SOLO_MANUAL | 1 |
| streamlit/streamlit | develop | 47 | 47 | 0 | 0 | 7 | 0 | SOLO_MANUAL | 1 |
| astral-sh/uv | main | 47 | 47 | 0 | 0 | 6 | 0 | SOLO_MANUAL | 1 |
| astral-sh/ruff | main | 27 | 27 | 0 | 0 | 4 | 0 | SOLO_MANUAL | 1 |
| langfuse/langfuse | main | 40 | 40 | 0 | 0 | 3 | 0 | SOLO_MANUAL | 1 |
| supabase/supabase | master | 60 | 60 | 0 | 0 | 3 | 0 | SOLO_MANUAL | 1 |
| drizzle-team/drizzle-orm | main | 6 | 6 | 0 | 0 | 2 | 0 | SOLO_MANUAL | 1 |
| pytest-dev/pytest | main | 6 | 6 | 0 | 0 | 2 | 0 | SOLO_MANUAL | 1 |
| django/django | main | 18 | 18 | 0 | 0 | 1 | 0 | SOLO_MANUAL | 1 |
| langchain-ai/langchain | master | 27 | 27 | 0 | 0 | 1 | 0 | SOLO_MANUAL | 1 |
| run-llama/llama_index | main | 16 | 16 | 0 | 0 | 1 | 0 | SOLO_MANUAL | 1 |
| scikit-learn/scikit-learn | main | 25 | 25 | 0 | 0 | 1 | 0 | SOLO_MANUAL | 1 |
| vitejs/vite | main | 13 | 13 | 0 | 0 | 1 | 0 | SOLO_MANUAL | 1 |
| bentoml/BentoML | main | 5 | 5 | 0 | 0 | 0 | 0 | SANO | 0 |
| celery/celery | main | 8 | 8 | 0 | 0 | 0 | 0 | SANO | 0 |
| open-webui/open-webui | main | 6 | 6 | 0 | 0 | 0 | 0 | SANO | 0 |
| pallets/flask | main | 5 | 5 | 0 | 0 | 0 | 0 | SANO | 0 |
| pandas-dev/pandas | main | 14 | 14 | 0 | 0 | 0 | 0 | SANO | 0 |
| psf/requests | main | 8 | 8 | 0 | 0 | 0 | 0 | SANO | 0 |
| trpc/trpc | main | 10 | 10 | 0 | 0 | 0 | 0 | SANO | 0 |

Totales de la corrida B: **563** workflows declarados en el árbol, **705** entradas en el registro,
**62** que no pueden correr sobre el tronco (11,0 %), de los cuales **6** están apagados a mano,
**53** sólo admiten `workflow_dispatch` y **3** filtran una rama que no es la del tronco. Cero
`SIN_REGISTRO`, cero `PARCIAL`: los 25 sujetos quedaron medidos, ninguno cayó a `NO_MEDIDO`.

### Veredicto de la hipótesis H_com-ci

La predicción pre-registrada tenía dos cláusulas unidas por una disyunción, y hay que leerlas por
separado porque una se cumple y la otra no:

| cláusula | umbral | medido | veredicto |
|---|---|---|---|
| silencio real (`disabled_manually > 0` **o** `disabled_inactivity > 0`) | ≥ 5/25 (20 %) | **4/25 = 16 %** | **no alcanza por un repositorio** |
| fricción estructural (`SOLO_MANUAL` **o** rama inalcanzable) | ≥ 5/25 (20 %) | **18/25 = 72 %** | se cumple |
| falsador: los 25 devuelven `SANO` | 25/25 | **7/25** | **refutado** |

La disyunción se cumple con holgura (72 % ≥ 20 %); la cláusula de silencio real se queda a un
repositorio del umbral. Lo que **no** ocurrió es el falsador: el silencio de CI no es un fenómeno
exclusivo de mega-monorepos de hardware. tt-metal (162 de 221) sigue siendo un caso extremo, pero
no es el único: airflow, biome, next.js y zod apagan guardas a mano en la rama por defecto hoy.

### El hallazgo que la hipótesis no pedía: la inactividad no aparece

`disabled_inactivity = 0` en los 25 sujetos. GitHub no pausó sola ninguna guarda en esta muestra:
los 6 apagados fueron decisiones de un operador que no se revirtieron. La historia comercial del
producto no es «GitHub te apagó el cron» —esa no se midió ni una vez—, es «alguien apagó una guarda
rota y nadie volvió a encenderla». Cambia el argumento de venta, no el instrumento.

## Corrida A — 6 repositorios, instrumento 0.1.0 (29 de noviembre de 2026)

Se conserva como línea base: la primera vez que el instrumento se corrió contra terceros.

| repositorio | rama | workflows en el árbol | activos | apagados a mano | veredicto | RC |
|---|---|---|---|---|---|---|
| tenstorrent/tt-metal | main | 221 | 59 | **162** | SILENCIO | 1 |
| tiangolo/fastapi | master | 18 | 18 | 0 | SOLO_MANUAL | 1 |
| pydantic/pydantic | main | 10 | 10 | 0 | SANO | 0 |
| huggingface/smolagents | main | 7 | 7 | 0 | SANO | 0 |
| vllm-project/vllm-omni | main | 4 | 4 | 0 | SANO | 0 |
| encode/httpx | master | 2 | 2 | 0 | SANO | 0 |

## Acumulado sobre 31 repositorios (A + B)

Sobre los 31 sujetos medidos hasta hoy: **6 SILENCIO** (tt-metal, airflow, biome, zod, next.js,
gradio) · **14 SOLO_MANUAL** · **11 SANO**. La tasa de repositorios con fricción declarada es
**20/31 = 65 %**; la de silencio real (apagados a mano) es **5/31 = 16 %**.

## Lo que mide la tabla

- **tt-metal**: 162 de 221 workflows del árbol de `main` están `disabled_manually` y otros 5 sólo
  admiten `workflow_dispatch`. El 74 % del CI declarado no puede correr. No es un juicio sobre el
  equipo: es lo que dice la API de Actions el 29 de noviembre de 2026, y cualquiera lo verifica con
  una llamada.
- **airflow**: `ci-image-build.yml` y `prod-image-build.yml` apagados a mano; `refresh-image-registry-cache.yml`
  filtra `v[0-9]+-[0-9]+-test` y `providers-*/v[0-9]+-[0-9]+`, y `update-constraints-on-push-stable.yml`
  filtra `v[0-9]+-[0-9]+-stable`: ninguno cubre `main`. 11 de 67 no votan.
- **biome**: `release_cli.yml` y `release_js_api.yml` apagados a mano; tres más sólo se disparan a
  mano.
- **next.js**: `turbopack-benchmark.yml` apagado en `canary`.
- **zod**: `claude-code-review.yml` apagado en `main`.
- **fastapi y los 13 `SOLO_MANUAL` de la corrida B**: correr sólo a mano puede ser una decisión de
  diseño (una herramienta de release, por ejemplo). El instrumento lo nombra y no lo declara
  defecto; el RC 1 dice «hay algo que medir», no «hay un error».
- **Los sanos importan tanto como el hallazgo**: un detector que encuentra silencio en todas partes
  no mide nada. `requests`, `flask`, `pandas`, `celery`, `BentoML`, `open-webui` y `trpc` tienen todo
  su CI declarado vivo.

## Lo que la tabla no mide

- Si un workflow apagado **debía** estar encendido. Eso lo sabe el dueño, no el registro.
- Si los que corren **pasan**. Aquí se mide alcance, no resultado.
- **Si la rama que un filtro nombra existe.** `RAMA_INALCANZABLE` publica el hecho —«el filtro de
  `push` no cubre el tronco»—, no la causa: en los 3 casos de esta muestra (`airflow` ×2 contra
  `v*-stable`/`v*-test`, `gradio` contra `changeset-release/main`) la rama nombrada existe por
  diseño. Se publica como límite, no se reclama como defecto.
- Repositorios privados: requieren `GITHUB_TOKEN` con `actions: read`. Sin token, RC 2.

## Nota sobre `FUERA_DE_LA_REF`

El registro de Actions conserva entradas de workflows que ya no están en la rama (existen en otras
ramas o en el historial). Se publican aparte y **no votan** en el veredicto: contarlos como
huérfanos inflaría el hallazgo con archivos que nadie declaró. En la corrida B son 142 de 705
entradas; en tt-metal, 90 de 311.

## Lo que el barrido le hizo al instrumento

Dos defectos propios aparecieron al medir terceros, y se arreglaron antes de publicar cualquier
número:

1. **`on:` en forma de secuencia** (`on:` + `- pull_request_target`, la forma que usan
   `biomejs/biome` y `trpc/trpc` en `main`): el lector publicaba `NO_MEDIDO` sobre un archivo
   legible. Corregido en `1d3a5a6`; con el lector arreglado, `trpc` pasa de `PARCIAL` a `SANO`.
2. **Un corte de red perdía al sujeto**: `_api` sólo atrapaba `URLError`, así que un
   `RemoteDisconnected` mató un barrido entero y, después, dejó 5 de 25 sujetos en `NO_MEDIDO`.
   Corregido en `a8fd858` y `e69c6b2`: un corte se reintenta y, si no cede, es `NO_MEDIDO` del
   sujeto, nunca una excepción suelta ni un cero.
