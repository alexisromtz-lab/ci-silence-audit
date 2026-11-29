# Reporte de silencio en CI — plantilla de entrega

**Sujeto:** `<owner/repo>` · **rama auditada:** `<ref>` · **fecha:** `<AAAA-MM-DD>`
**Comando de verificación (el cliente lo corre, sin darnos acceso):**

```bash
GITHUB_TOKEN=<token con actions: read> \
uvx --from git+https://github.com/alexisromtz-lab/ci-silence-audit \
  ci-silence-audit <owner/repo> --json > recibo.json
```

Todo número de este reporte se reproduce con ese comando. Si un número no sale
igual, el reporte se anula: el sujeto manda sobre la copia.

## 1. Resumen en una frase

`<N>` de `<M>` workflows declarados en `<rama>` el `<fecha>` no pueden ejecutarse
solas: `<A>` apagados a mano, `<B>` sólo manuales, `<C>` con filtro de rama que no
cubre `<rama>`. Veredicto: `<SANO|SILENCIO|SOLO_MANUAL|PARCIAL>`, RC `<0|1|2>`.

## 2. La tabla

| # | workflow | estado en el registro | causa | por qué no corre |
|---|---|---|---|---|
| 1 | `<ruta>` | `<active|disabled_manually|disabled_inactivity|ausente>` | `<causa>` | `<detalle medido>` |

## 3. Las tres preguntas que este reporte no contesta

1. **¿Debía estar encendido?** Lo sabe el dueño. El registro dice qué pasa, no qué querías.
2. **¿Los que corren pasan?** Aquí se mide alcance, no resultado verde.
3. **¿Cuánto cuesta?** Un workflow apagado no gasta minutos; gasta confianza.

## 4. Qué NO es un hallazgo

- Un workflow `workflow_dispatch` a propósito (herramienta manual): se nombra `SOLO_MANUAL`.
- Una entrada del registro que ya no está en la rama (`FUERA_DE_LA_REF`): no vota.
- Un estado ilegible: se publica `NO_MEDIDO` y el veredicto baja a `PARCIAL`.

## 5. Alcance de la entrega

- Duración: 1 hora de operación, sin acceso de escritura al repositorio.
- Entrega: este reporte + `recibo.json` (el JSON completo, sin recortes).
- Precio: **USD 200–400 por repositorio**, según tamaño del árbol de workflows.
- Qué se necesita del cliente: un token de lectura (`actions: read`, `contents: read`)
  o una copia del JSON de `GET /repos/{owner}/{repo}/actions/workflows`.

## 6. Verificación de la entrega

El cliente reproduce el comando del encabezado y compara fila por fila. Cualquier
discrepancia se resuelve contra el `recibo.json` de la fecha declarada, no contra
el estado de hoy: un workflow encendido después de la auditoría no invalida el
hallazgo, lo fecha.
