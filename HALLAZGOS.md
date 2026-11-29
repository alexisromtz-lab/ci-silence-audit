# Hallazgos medidos

Corrida del 29 de noviembre de 2026 con `ci-silence-audit 0.1.0`, sólo lectura, sobre la rama por
defecto de cada repositorio. Cualquiera puede reproducir una fila con el comando de la cabecera.

```bash
uvx --from git+https://github.com/alexisromtz-lab/ci-silence-audit ci-silence-audit <owner/repo>
```

| repositorio | rama | workflows en el árbol | activos | apagados a mano | veredicto | RC |
|---|---|---|---|---|---|---|
| tenstorrent/tt-metal | main | 221 | 59 | **162** | SILENCIO | 1 |
| tiangolo/fastapi | master | 18 | 18 | 0 | SOLO_MANUAL | 1 |
| pydantic/pydantic | main | 10 | 10 | 0 | SANO | 0 |
| huggingface/smolagents | main | 7 | 7 | 0 | SANO | 0 |
| vllm-project/vllm-omni | main | 4 | 4 | 0 | SANO | 0 |
| encode/httpx | master | 2 | 2 | 0 | SANO | 0 |

## Lo que mide la tabla

- **tt-metal**: 162 de 221 workflows del árbol de `main` están `disabled_manually` y otros 5 sólo
  admiten `workflow_dispatch`. El 74 % del CI declarado no puede correr. No es un juicio sobre el
  equipo: es lo que dice la API de Actions el 29 de noviembre de 2026, y cualquiera lo verifica con
  una llamada.
- **fastapi**: `prepare-release.yml` sólo se dispara a mano. Puede ser intencional por diseño; el
  instrumento lo nombra `SOLO_MANUAL` en lugar de declararlo defecto.
- **Los cuatro sanos** importan tanto como el hallazgo: un detector que encuentra silencio en todas
  partes no mide nada. httpx tiene dos workflows y los dos corren.

## Lo que la tabla no mide

- Si un workflow apagado **debía** estar encendido. Eso lo sabe el dueño, no el registro.
- Si los que corren **pasan**. Aquí se mide alcance, no resultado.
- Repositorios privados: requieren `GITHUB_TOKEN` con `actions: read`. Sin token, RC 2.

## Nota sobre `FUERA_DE_LA_REF`

El registro de Actions conserva entradas de workflows que ya no están en la rama (existen en otras
ramas o en el historial). Se publican aparte y **no votan** en el veredicto: contarlos como
huérfanos inflaría el hallazgo con archivos que nadie declaró. En tt-metal son 90 de 311 entradas.
