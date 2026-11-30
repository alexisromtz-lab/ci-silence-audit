# 31 repositorios de primer nivel, 168 guardas apagadas a mano y ninguna pausada por GitHub

*Medición fechada: `2026-11-30T03:56:46Z` · instrumento `ci-silence-audit 0.1.2` · commit `39e8dd5`*

## El dato

Sobre 31 repositorios públicos activos (Python, JS/TS e infraestructura), el registro de GitHub
Actions suma **1 066 workflows**. De ellos, **168 están apagados a mano** (`disabled_manually`) y
**0 han sido pausados por inactividad** (`disabled_inactivity`). Cero. En 1 066.

Ese cero es el hallazgo incómodo: la historia que casi todo el mundo espera oír —«GitHub te pausó
los cron»— no aparece ni una vez en la muestra. El silencio de CI nunca fue un automatismo: fue una
mano humana que apagó una guarda rota y no volvió.

**19 de 31 repositorios (61 %) tienen fricción estructural** en sus guardas: o una guarda apagada a
mano, o un check crítico que sólo corre cuando alguien se acuerda de dispararlo
(`workflow_dispatch`), o un filtro de rama que apunta a una rama que ya no existe.

| repositorio | veredicto | apagados a mano | workflows que votan silencio | workflows registrados | releases 12 m |
|---|---|---:|---:|---:|---:|
| tenstorrent/tt-metal | SILENCIO | 162 | 167 | 311 | NO_MEDIDO |
| apache/airflow | SILENCIO | 2 | 9 | 77 | 23 |
| biomejs/biome | SILENCIO | 2 | 5 | 40 | NO_MEDIDO |
| colinhacks/zod | SILENCIO | 1 | 3 | 9 | 26 |
| vercel/next.js | SILENCIO | 1 | 3 | 41 | 420* |
| prisma/prisma | SOLO_MANUAL | 0 | 7 | 26 | 43 |
| streamlit/streamlit | SOLO_MANUAL | 0 | 7 | 54 | 23 |
| astral-sh/uv | SOLO_MANUAL | 0 | 6 | 63 | NO_MEDIDO |
| astral-sh/ruff | SOLO_MANUAL | 0 | 4 | 43 | NO_MEDIDO |
| langfuse/langfuse | SOLO_MANUAL | 0 | 3 | 49 | 237 |
| supabase/supabase | SOLO_MANUAL | 0 | 3 | 74 | 8 |
| drizzle-team/drizzle-orm | SOLO_MANUAL | 0 | 2 | 13 | 35 |
| pytest-dev/pytest | SOLO_MANUAL | 0 | 2 | 8 | 5 |
| django/django | SOLO_MANUAL | 0 | 1 | 21 | 0** |
| langchain-ai/langchain | SOLO_MANUAL | 0 | 1 | 30 | 359 |
| run-llama/llama_index | SOLO_MANUAL | 0 | 1 | 16 | 16 |
| scikit-learn/scikit-learn | SOLO_MANUAL | 0 | 1 | 27 | 3 |
| tiangolo/fastapi | SOLO_MANUAL | 0 | 1 | 20 | 128 |
| vitejs/vite | SOLO_MANUAL | 0 | 1 | 16 | 116 |
| gradio-app/gradio | SANO | 0 | 0 | 28 | 420* |
| bentoml/BentoML | SANO | 0 | 0 | 5 | 10 |
| celery/celery | SANO | 0 | 0 | 9 | 8 |
| encode/httpx | SANO | 0 | 0 | 2 | 1 |
| huggingface/smolagents | SANO | 0 | 0 | 8 | 3 |
| open-webui/open-webui | SANO | 0 | 0 | 8 | NO_MEDIDO |
| pallets/flask | SANO | 0 | 0 | 6 | 1 |
| pandas-dev/pandas | SANO | 0 | 0 | 15 | 13 |
| psf/requests | SANO | 0 | 0 | 8 | 5 |
| pydantic/pydantic | SANO | 0 | 0 | 10 | 20 |
| trpc/trpc | SANO | 0 | 0 | 19 | 62 |
| vllm-project/vllm-omni | SANO | 0 | 0 | 10 | NO_MEDIDO |

\* truncado en el tope de 400 releases de la paginación. \*\* `django` publica por etiquetas de git,
no por releases: el cero es del instrumento, y se publica como cero.

## Seis NO_MEDIDO que no se rellenan

Seis repositorios no devolvieron cadencia medible (`astral-sh/ruff`, `astral-sh/uv`,
`biomejs/biome`, `tenstorrent/tt-metal`, `open-webui/open-webui`, `vllm-project/vllm-omni`). Cuatro
de ellos pertenecen al grupo con fricción y publican rápido, así que **excluirlos debilita el
hallazgo en vez de salvarlo**. Un `NO_MEDIDO` no es un cero.

## La defensa que el prospecto suele usar, ya medida

La fricción estructural tiene una explicación benigna: «publicamos a mano por diseño». Se midió.
Sobre los 25 sujetos con cadencia disponible: mediana de **26 releases anuales** en el grupo con
fricción contra **9** en los sanos; 11/15 del grupo con fricción publican al menos mensualmente,
contra 4/10 de los sanos. **AUC 0,313**, cociente de medianas **0,35**. El signo va al revés: los
repositorios con automatización manual publican casi el triple. La explicación benigna no se
sostiene, y el falsador que la habría sostenido (AUC ≥ 0,70) no se cumple.

## Un comando, sin acceso al repositorio

```bash
uvx --from git+https://github.com/alexisromtz-lab/ci-silence-audit@v0.1.2 ci-silence-audit owner/repo
```

Sólo lectura sobre la API pública. No clona, no pide credenciales del repositorio auditado, no
escribe nada en el sujeto. Añade `--json` para un recibo reproducible con `generado_utc`, commit del
instrumento, `apagados_por_causa` y la partición completa de workflows.

## Los cuatro falsadores que este instrumento ya se aplicó a sí mismo

Antes de publicar cualquier veredicto se retiraron cuatro rojos falsos: `workflow_run` y
`pull_request_target` contados como «sin disparador», comparación contra una rama distinta de
`default_branch`, «registro no cubre la ref» confundido con «workflow ausente», y paginación corta
en `total_count`. El quinto, `RAMA_INALCANZABLE`, se partió en `SOLO_EN_OTRA_RAMA` (diseño
intencional, no vota), `RAMA_FANTASMA` (404 sobre el filtro, sí vota) y `RAMA_NO_VERIFICADA` (sin
red, nunca se inventa un 200). **Un detector que grita donde no hay nada no mide el sistema: mide
su propio ruido.**

## Evidencia

`evidencia/barrido_31_20261129_v012/` — un recibo `--json` por repositorio, `cadencia_31.json` con
la corrida de cadencia, `TOP3_PROSPECTOS.md` con las fichas. Binario verificable:
`SHA256SUMS.txt` en el release `v0.1.2`.

## Publicada

- dev.to · `2026-11-30T04:42:00Z` · postId `cmx2s82s7003fmt77x71eshew` ·
  <https://dev.to/alexisromtz7/31-repositorios-de-primer-nivel-168-guardas-apagadas-a-mano-y-ninguna-pausada-por-github-6eh>
  · verificado `HTTP 200` con el texto servido. Sin etiquetas: el canal dev.to exige ids
  numéricos y Postiz no expone su catálogo (RC 23, se publica sin ellas).
