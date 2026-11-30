# Hallazgos medidos

Tres corridas, sólo lectura, sobre la rama por defecto de cada repositorio.

| corrida | fecha (UTC) | instrumento | sujetos | evidencia |
|---|---|---|---|---|
| A | 2026-11-29 | `ci-silence-audit 0.1.0` | 6 | sin directorio propio: sus 6 sujetos se re-midieron en C |
| B | 2026-11-30T02:26Z | `ci-silence-audit 0.1.1` @ `e69c6b2` | 25 | [`evidencia/barrido_25_20261129/`](evidencia/barrido_25_20261129/) |
| C | 2026-11-30T03:05Z | `ci-silence-audit 0.1.2` @ `db84813` | **31** | [`evidencia/barrido_31_20261129_v012/`](evidencia/barrido_31_20261129_v012/) |

La corrida C **re-mide los mismos 31 sujetos que A y B juntos** con el instrumento que resuelve
filtros de rama, y es la que manda: donde C discrepa de B, C es el número y B queda como historia.
Los recibos de A y B no se tocaron: cada uno cita la versión con la que se produjo.

Cualquiera reproduce una fila con el comando de la cabecera:

```bash
uvx --from git+https://github.com/alexisromtz-lab/ci-silence-audit@v0.1.2 ci-silence-audit owner/repo
```

## Corrida C — 31 repositorios, instrumento 0.1.2

Los 31 recibos están en [`evidencia/barrido_31_20261129_v012/`](evidencia/barrido_31_20261129_v012/),
uno por sujeto, con la versión, el commit del instrumento, la hora UTC y el número de ramas leídas
dentro del archivo. El barrido entero se reproduce con:

```bash
GITHUB_TOKEN=... python3 tools/barrido.py --salida evidencia/barrido_31_20261129_v012 \
  --commit "$(git rev-parse --short HEAD)" --paralelo 6 <owner/repo>...
```

Ordenada por severidad: primero los apagados a mano, luego los que dependen de memoria humana, luego
los que sólo informan, y al final por tamaño del árbol.

| repositorio | rama | árbol | registro | activos | apagados a mano | sólo manuales | fuera del tronco | fantasma | veredicto | RC |
|---|---|---|---|---|---|---|---|---|---|---|
| tenstorrent/tt-metal | main | 221 | 311 | 59 | **162** | 5 | 0 | 0 | SILENCIO | 1 |
| apache/airflow | main | 67 | 77 | 65 | **2** | 7 | 2 | 0 | SILENCIO | 1 |
| biomejs/biome | main | 28 | 40 | 26 | **2** | 3 | 0 | 0 | SILENCIO | 1 |
| vercel/next.js | canary | 29 | 41 | 28 | **1** | 2 | 0 | 0 | SILENCIO | 1 |
| colinhacks/zod | main | 8 | 9 | 7 | **1** | 2 | 0 | 0 | SILENCIO | 1 |
| streamlit/streamlit | develop | 47 | 54 | 47 | 0 | 7 | 0 | 0 | SOLO_MANUAL | 1 |
| prisma/prisma | main | 18 | 26 | 18 | 0 | 7 | 0 | 0 | SOLO_MANUAL | 1 |
| astral-sh/uv | main | 47 | 63 | 47 | 0 | 6 | 0 | 0 | SOLO_MANUAL | 1 |
| astral-sh/ruff | main | 27 | 43 | 27 | 0 | 4 | 0 | 0 | SOLO_MANUAL | 1 |
| supabase/supabase | master | 60 | 74 | 60 | 0 | 3 | 0 | 0 | SOLO_MANUAL | 1 |
| langfuse/langfuse | main | 40 | 49 | 40 | 0 | 3 | 0 | 0 | SOLO_MANUAL | 1 |
| pytest-dev/pytest | main | 6 | 8 | 6 | 0 | 2 | 0 | 0 | SOLO_MANUAL | 1 |
| drizzle-team/drizzle-orm | main | 6 | 13 | 6 | 0 | 2 | 0 | 0 | SOLO_MANUAL | 1 |
| langchain-ai/langchain | master | 27 | 30 | 27 | 0 | 1 | 0 | 0 | SOLO_MANUAL | 1 |
| scikit-learn/scikit-learn | main | 25 | 27 | 25 | 0 | 1 | 0 | 0 | SOLO_MANUAL | 1 |
| tiangolo/fastapi | master | 18 | 20 | 18 | 0 | 1 | 0 | 0 | SOLO_MANUAL | 1 |
| django/django | main | 18 | 21 | 18 | 0 | 1 | 0 | 0 | SOLO_MANUAL | 1 |
| run-llama/llama_index | main | 16 | 16 | 16 | 0 | 1 | 0 | 0 | SOLO_MANUAL | 1 |
| vitejs/vite | main | 13 | 16 | 13 | 0 | 1 | 0 | 0 | SOLO_MANUAL | 1 |
| gradio-app/gradio | main | 25 | 28 | 25 | 0 | 0 | **1** | 0 | SANO | 0 |
| pandas-dev/pandas | main | 14 | 15 | 14 | 0 | 0 | 0 | 0 | SANO | 0 |
| pydantic/pydantic | main | 10 | 10 | 10 | 0 | 0 | 0 | 0 | SANO | 0 |
| trpc/trpc | main | 10 | 19 | 10 | 0 | 0 | 0 | 0 | SANO | 0 |
| celery/celery | main | 8 | 9 | 8 | 0 | 0 | 0 | 0 | SANO | 0 |
| psf/requests | main | 8 | 8 | 8 | 0 | 0 | 0 | 0 | SANO | 0 |
| huggingface/smolagents | main | 7 | 8 | 7 | 0 | 0 | 0 | 0 | SANO | 0 |
| open-webui/open-webui | main | 6 | 8 | 6 | 0 | 0 | 0 | 0 | SANO | 0 |
| bentoml/BentoML | main | 5 | 5 | 5 | 0 | 0 | 0 | 0 | SANO | 0 |
| pallets/flask | main | 5 | 6 | 5 | 0 | 0 | 0 | 0 | SANO | 0 |
| vllm-project/vllm-omni | main | 4 | 10 | 4 | 0 | 0 | 0 | 0 | SANO | 0 |
| encode/httpx | master | 2 | 2 | 2 | 0 | 0 | 0 | 0 | SANO | 0 |

Totales de la corrida C: **825** workflows declarados en el árbol, **1 066** entradas en el registro,
**657** activos, **168** apagados a mano, **227** que no pueden correr solos sobre el tronco
(**27,5 %** del árbol), **241** entradas del registro que ya no están en la rama. Cero
`SIN_REGISTRO`, cero `RAMA_FANTASMA`, cero `RAMAS_NO_VERIFICADAS`, **cero sujetos en `NO_MEDIDO`**:
los 31 quedaron medidos, ninguno cayó a un hueco.

Desglose de los 227 que no corren solos, por causa que vota:

| causa | workflows | qué significa |
|---|---|---|
| `APAGADO_A_MANO` | **168** | alguien apagó la guarda y no la volvió a encender |
| `SIN_DISPARADOR_AUTOMATICO` | **59** | sólo `workflow_dispatch`: depende de que alguien se acuerde |
| `RAMA_FANTASMA` | **0** | el filtro nombra ramas que el repositorio no tiene |
| `APAGADO_POR_INACTIVIDAD` | **0** | GitHub no pausó nada solo en estos 31 sujetos |

Y **3** más informan sin votar: `SOLO_EN_OTRA_RAMA` (airflow ×2, gradio ×1). Ver abajo.

### Veredicto de la hipótesis H_com-ci

La predicción pre-registrada tenía dos cláusulas unidas por una disyunción, y hay que leerlas por
separado porque una se cumple y la otra no:

| cláusula | umbral | medido (C, sobre los 25 de la corrida B) | veredicto |
|---|---|---|---|
| silencio real (`disabled_manually > 0` **o** `disabled_inactivity > 0`) | ≥ 5/25 (20 %) | **4/25 = 16 %** | **no alcanza, por un repositorio** |
| fricción estructural (`SOLO_MANUAL` **o** rama fantasma) | ≥ 5/25 (20 %) | **17/25 = 68 %** | se cumple con holgura |
| falsador: los 25 devuelven `SANO` | 25/25 | **8/25** | **refutado** |

Sobre los 31 acumulados: **5 SILENCIO** (tt-metal, airflow, biome, next.js, zod) · **14 SOLO_MANUAL**
· **12 SANO**. Fricción declarada **19/31 = 61 %**; silencio duro **5/31 = 16 %**.

Lo que **no** ocurrió es el falsador: el silencio de CI no es un fenómeno exclusivo de mega-monorepos
de hardware. tt-metal (162 de 221) sigue siendo un caso extremo, pero no es el único.

La consecuencia comercial es la que importa: por cada repositorio con una guarda apagada a mano hay
**más de tres** cuya automatización crítica existe y sólo corre si una persona se acuerda. El mercado
direccionable no es «limpieza de workflows muertos», es **automatización manual en el camino crítico**.

### El falso rojo que la corrida C retiró

En 0.1.1, tres workflows de la muestra se publicaban como `RAMA_INALCANZABLE`: que el filtro no
cubriera el tronco es un hecho medido, pero la etiqueta se leía como «esta guarda está muerta», y eso
**no** se había medido. En 0.1.2 el filtro se resuelve contra las ramas vivas del repositorio:

| sujeto | workflow | en 0.1.1 | en 0.1.2 |
|---|---|---|---|
| gradio-app/gradio | `sync-frontend.yml` | `RAMA_INALCANZABLE` → veredicto `SILENCIO` RC 1 | `SOLO_EN_OTRA_RAMA` (410 ramas leídas) → veredicto `SANO` RC 0 |
| apache/airflow | `refresh-image-registry-cache.yml` | `RAMA_INALCANZABLE` | `SOLO_EN_OTRA_RAMA` (252 ramas leídas) |
| apache/airflow | `update-constraints-on-push-stable.yml` | `RAMA_INALCANZABLE` | `SOLO_EN_OTRA_RAMA` |

Airflow sigue en `SILENCIO`, pero por las razones que sí se midieron: 2 apagados a mano y 7 sólo
manuales; sus silenciosos bajan de **11 a 9**. Gradio deja de ser un falso rojo y pasa a `SANO`. El
`RAMA_INALCANZABLE` no se «suavizó»: se sustituyó por tres estados mutuamente excluyentes, y el
falsador que lo prueba es determinista y sin red (`VeredictoDeTrigger`, `Particion`,
`Replay.test_replay_sin_ramas_no_inventa_el_fantasma`).

Coste marginal medido: de los 31 sujetos, **sólo 2** necesitaron leer la lista de ramas. En los otros
29 ningún workflow filtra por rama y el instrumento no hizo ni una petición extra. La precisión no se
paga por sujeto, se paga por sujeto que la necesita.

### El hallazgo que la hipótesis no pedía: la inactividad no aparece

`disabled_inactivity = 0` en los 31 sujetos. GitHub no pausó sola ninguna guarda en esta muestra: los
168 apagados fueron decisiones de un operador que no se revirtieron. La historia comercial del
producto no es «GitHub te apagó el cron» —esa no se midió ni una vez—, es «alguien apagó una guarda
rota y nadie volvió a encenderla». Cambia el argumento de venta, no el instrumento.

## Corrida D — la cadencia de release no explica la fricción

`SOLO_MANUAL` tenía una explicación alternativa legítima antes de venderlo: *el repositorio publica a
mano porque así lo diseñó, y sus guardas manuales son la consecuencia*. Si esa explicación se
sostuviera, el 61 % sería una descripción y no un defecto, y la ficha comercial sería un falso rojo.

Se midió con [`../tools/medir_cadencia.py`](../tools/medir_cadencia.py) sobre los 31 recibos de la
corrida C: releases publicadas por el sujeto en los últimos 365 días (`GET /repos/{o}/{r}/releases`,
paginado hasta cruzar el año) y mediana de días entre releases consecutivos.

**Predicción pre-registrada antes de la primera corrida (29-Nov-2026):** la cadencia **no** separa a
los sujetos con fricción de los sanos — AUC < 0,70 y cociente de medianas < 2 — porque los sujetos con
más fricción (uv, ruff, streamlit, prisma) son justamente proyectos de release frecuente.

| grupo | n medidos | mediana releases/12 m | ≥ 1 release/mes |
|---|---:|---:|---:|
| con fricción (`SILENCIO` o `SOLO_MANUAL`) | 15 | **26** | **11/15 = 73 %** |
| `SANO` | 10 | **9** | 4/10 = 40 % |

**AUC 0,313** · cociente de medianas **0,35** · veredicto del instrumento: **`CADENCIA_NO_EXPLICA`**
(RC 0). El falsador que habría tumbado la oferta —AUC ≥ 0,70 y sanos publicando ≥ 2× más seguido— **no
se cumple, y el signo va al revés**: los repositorios cuya automatización crítica es manual publican
**2,9 veces más seguido** que los sanos. Un equipo que corta 26 releases al año no puede estar
publicando a mano por diseño: está publicando a mano porque sus guardas no llegan.

Reproducción: `GITHUB_TOKEN=… python3 tools/medir_cadencia.py --recibos evidencia/barrido_31_20261129_v012 --salida evidencia/barrido_31_20261129_v012/cadencia_31.json`
(7 min de reloj con `--paralelo 12`; el JSON guarda sujeto, veredicto, `releases_12m`, `p50_dias_entre_releases` y `dias_desde_ultimo_release`).

**Lo que esta corrida no mide, y se publica con ella:**

- **6 sujetos `NO_MEDIDO`** (`astral-sh/ruff`, `astral-sh/uv`, `biomejs/biome`, `tenstorrent/tt-metal`,
  `open-webui/open-webui`, `vllm-project/vllm-omni`): la respuesta se cortó a mitad (`IncompleteRead`,
  `Unterminated string` a 386 231 caracteres en uv, `socket.timeout` en tt-metal) incluso con páginas
  de 30 y degradación a 10. Cuatro de los seis son del grupo con fricción y publican rápido, así que
  excluirlos **debilita** el hallazgo: la mediana real sería igual o mayor.
- **2 sujetos truncados** en el tope de 400 releases (`vercel/next.js`, `gradio-app/gradio`, ambos
  `420`): su cuenta es una cota inferior.
- **`django/django` mide 0** releases en 12 meses: es un cero del instrumento (publica por tags de git
  sin Release), no un cero del sujeto. Se publica como `0`, no como `NO_MEDIDO`, y la diferencia
  importa.
- No mide **causalidad**: mide que la explicación benigna no se sostiene y que la correlación corre en
  la dirección contraria.

## Corrida E — 25 repositorios, vectores de CI/CD (instrumento 0.1.3)

Modo `--seguridad-ci`. Recibos en `evidencia/caza_25_20261130/`, uno por sujeto, con hora UTC y
commit del instrumento. **Documento privado**: los dossiers por repositorio viven en
`~/lanzamiento-corpus/seguridad-ci-supply-chain/` y no se envían sin pedido del dueño.

- **24 de 25 medidos**, 804 workflows leídos uno por uno. `kubernetes/kubernetes` salió `NO_MEDIDO`:
  no publica `.github/workflows` en su rama por defecto. Se declara, no se cuenta como cero.
- **85 vectores en 9 repositorios (37,5 % de 24)**: 63 anclas movibles, 11 ejecuciones
  privilegiadas de artefactos de otro run, 11 pasos que pueden fallar sin romper el workflow.
- **`pull_request_target` con checkout del head del PR: 0 de 24.** El patrón más citado de la
  literatura no aparece ni una vez en la muestra; lo que aparece es la acción de un segundo
  repositorio anclada a `@main` dentro de workflows con secretos.

| repositorio | workflows | vectores | de qué |
|---|---:|---:|---|
| `pytorch/pytorch` | 161 | 39 | 35 anclas a `pytorch/test-infra@main` en pasos con credenciales de AWS, SSH y push de imágenes; 4 ejecuciones privilegiadas |
| `grafana/grafana` | 104 | 33 | 26 anclas a `grafana/shared-workflows@main`, 8 de ellas en `get-vault-secrets`; 3 ejecuciones privilegiadas |
| `strapi/strapi` | 31 | 5 | 4 suites E2E y la compuerta de SonarQube con `continue-on-error`: el CI se ve verde y la suite no corrió |
| `apache/airflow` | 67 | 3 | 2 suites Go silenciadas; 1 ejecución privilegiada |
| `huggingface/transformers`, `mlflow/mlflow`, `vercel/next.js` | 60 / 72 / 29 | 1 cada uno | ejecución privilegiada de artefactos de otro run |
| `stripe/stripe-python` y `stripe/stripe-node` | 5 / 5 | 1 cada uno | la misma acción (`stripe/openapi/actions/notify-release`) anclada a `@main`, en los dos repositorios |

### Y el instrumento se volvió a corregir cuatro veces

La corrida no fue limpia: la primera pasada infló `pytorch` a 105 vectores y `grafana` a 33. Cuatro
clases de falso positivo, todas con test de regresión en `tests/test_seguridad_ci.py`:

1. `pytorch/pytorch/.github/actions/checkout-pytorch@main` es una acción compuesta del **mismo**
   commit que la llama: 47 vectores inventados.
2. La ruta del `uses` aportaba la guarda: `pytorch/test-infra/...` daba el token `test` a un paso que
   abre un SSH.
3. `Configure AWS credentials for in-run test-result upload` mueve un registro, no verifica nada.
4. `Check conclusion of required job` decide si otro paso corre: `check` fuera del vocabulario.

Efecto: `pytorch` 105 → 39, `grafana` 33 → 32, `next.js` 4 → 1. La corrida que se publica es la
segunda, y el recibo dice qué versión la produjo.

## Corrida F — el eco de la publicación

`tools/leer_eco_devto.py` lee, sin llaves nuevas, el estado de la pieza publicada: reacciones y
comentarios de dev.to, y el tráfico del repositorio de GitHub. Umbrales declarados **antes** de
mirar: 72 horas de ventana mínima y 10 visitas al repositorio como `ECO_VIVO`.

- Primera lectura, 10,7 h después de publicar: **0 interacciones, 0 visitas al repositorio, 47 clones
  (18 únicos)**. Veredicto `MUY_TEMPRANO`. Las visitas de dev.to salen `NO_MEDIDO`: la API pública
  devuelve `page_views_count: null` sin llave de autor, y una llave inventada no es una medición.
- Serie append-only en `~/lanzamiento-corpus/leads-ci/eco_devto_cmx2s82s.jsonl`. La lectura que
  decide es la del 7 de diciembre de 2026; antes de esa fecha el veredicto no se interpreta.

## Corridas A y B — historia

Se conservan como línea base y como evidencia citada con su propia versión.

- **Corrida A** (0.1.0, 6 sujetos, 29-Nov-2026): tt-metal 162/221 `disabled_manually` · fastapi
  `SOLO_MANUAL` · pydantic, smolagents, vllm-omni y httpx `SANO`. La primera vez que el instrumento se
  corrió contra terceros.
- **Corrida B** (0.1.1, 25 sujetos, 30-Nov-2026T02:26Z): 563 workflows en el árbol, 705 en el registro,
  62 sin poder correr sobre el tronco, 6 apagados a mano, 0 por inactividad. Veredictos: 5 `SILENCIO`
  · 13 `SOLO_MANUAL` · 7 `SANO`. La tabla fila por fila vive en los recibos de
  [`evidencia/barrido_25_20261129/`](evidencia/barrido_25_20261129/); no se copia aquí porque C la
  re-mide entera y una copia envejece sin lector. La diferencia que importa: en B, **gradio** aparecía
  como `SILENCIO` por el `RAMA_INALCANZABLE` que C retiró.

## Lo que mide la tabla

- **tt-metal**: 162 de 221 workflows del árbol de `main` están `disabled_manually` y otros 5 sólo
  admiten `workflow_dispatch`. El 76 % del CI declarado no puede correr. No es un juicio sobre el
  equipo: es lo que dice la API de Actions el 30 de noviembre de 2026, y cualquiera lo verifica con
  una llamada.
- **airflow**: `ci-image-build.yml` y `prod-image-build.yml` apagados a mano; 7 más sólo se disparan a
  mano. Sus dos filtros de versión (`v*-test`, `v*-stable`) apuntan a ramas que **sí** existen: se
  informan como `FUERA_DEL_TRONCO` y no se cobran como hallazgo.
- **biome**: `release_cli.yml` y `release_js_api.yml` apagados a mano; tres más sólo se disparan a
  mano.
- **next.js**: `turbopack-benchmark.yml` apagado en `canary`; dos más sólo manuales.
- **zod**: `claude-code-review.yml` apagado en `main`; dos más sólo manuales.
- **Los 14 `SOLO_MANUAL`**: correr sólo a mano puede ser una decisión de diseño (una herramienta de
  release, por ejemplo). El instrumento lo nombra y no lo declara defecto; el RC 1 dice «hay algo que
  medir», no «hay un error».
- **Los 12 sanos importan tanto como el hallazgo**: un detector que encuentra silencio en todas partes
  no mide nada. Y uno que lo encuentra también donde no lo hay cobra una vez y no vuelve.

## Lo que la tabla no mide

- Si un workflow apagado **debía** estar encendido. Eso lo sabe el dueño, no el registro.
- Si los que corren **pasan**. Aquí se mide alcance, no resultado.
- Si un `SOLO_POR_LLAMADA` tiene quien lo llame: se marca `REUTILIZABLE` y no se cruzan las llamadas.
- Repositorios privados: requieren `GITHUB_TOKEN` con `actions: read`. Sin token, RC 2.

Desde 0.1.2 **sí** se mide si la rama que un filtro nombra existe, y se distingue «existe» (informa)
de «no existe» (vota) de «no se pudo leer» (`NO_MEDIDO`, el veredicto baja a `PARCIAL`).

## Nota sobre `FUERA_DE_LA_REF`

El registro de Actions conserva entradas de workflows que ya no están en la rama (existen en otras
ramas o en el historial). Se publican aparte y **no votan** en el veredicto: contarlos como huérfanos
inflaría el hallazgo con archivos que nadie declaró. En la corrida C son 241 de 1 066 entradas
(22,6 %); en tt-metal, 90 de 311.

## Lo que el barrido le hizo al instrumento

Cuatro defectos propios aparecieron al medir terceros, y se arreglaron antes de publicar cualquier
número:

1. **`on:` en forma de secuencia** (`on:` + `- pull_request_target`, la forma que usan
   `biomejs/biome` y `trpc/trpc` en `main`): el lector publicaba `NO_MEDIDO` sobre un archivo
   legible. Corregido en `1d3a5a6`; con el lector arreglado, `trpc` pasa de `PARCIAL` a `SANO`.
2. **Un corte de red perdía al sujeto**: `_api` sólo atrapaba `URLError`, así que un
   `RemoteDisconnected` mató un barrido entero y, después, dejó 5 de 25 sujetos en `NO_MEDIDO`.
   Corregido en `a8fd858` y `e69c6b2`.
3. **`fnmatch` no habla la sintaxis de GitHub** (`0.1.2`, `db84813`): un filtro como
   `v[0-9]+-[0-9]+-stable` se comparaba como literal —`fnmatch` no entiende `+` como cuantificador—
   y toda rama de release que sí existía quedaba fuera. Se sustituyó por una traducción glob → regex
   con `*`, `**`, `?`, `[...]` y `+`, con canarios deterministas para cada forma.
4. **`RAMA_INALCANZABLE` afirmaba un hecho no medido**: que la rama no existe. Se partió en
   `SOLO_EN_OTRA_RAMA` (informa), `RAMA_FANTASMA` (vota) y `RAMA_NO_VERIFICADA` (`NO_MEDIDO`), y
   `EXCLUYE_EL_TRONCO` para `branches-ignore`, que es lo contrario de un silencio.

El patrón de los cuatro es el mismo y es el que sostiene el precio: **cada vez que el instrumento
acusó, la acusación se pudo refutar con una medición.** Un detector que no distingue «no pude leerlo»
de «está muerto» no vende auditorías: vende la primera llamada.
