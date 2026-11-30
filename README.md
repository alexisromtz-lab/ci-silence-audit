# ci-silence-audit

Detecta workflows de GitHub Actions que **están declarados pero no pueden ejecutarse**.

Un workflow no siempre calla porque alguien lo apagó. Calla también cuando su disparador
nunca ocurre: un `push` filtrado a `master` en un repositorio cuyo tronco es `main`, un `on:`
que sólo admite `workflow_dispatch`, o un estado que la API devuelve pero el árbol ya no tiene.
En los tres casos el archivo existe, la insignia está verde y nadie mide nada.

Este programa concilia dos fuentes y publica la diferencia:

- **el árbol** — qué `.github/workflows/*.{yml,yaml}` existen en la rama auditada;
- **el registro** — qué dice la API de Actions sobre cada uno (`active`, `disabled_manually`,
  `disabled_inactivity`), más el contenido de los que están encendidos para leer su `on:`.

## Uso

```bash
# sin instalar nada
uvx --from git+https://github.com/alexisromtz-lab/ci-silence-audit ci-silence-audit owner/repo

# o desde un clon
python3 ci_silence_audit.py owner/repo
python3 ci_silence_audit.py owner/repo --json > recibo.json
```

Repositorios privados: `export GITHUB_TOKEN=...` (con permiso `actions: read`), o `--token`.

## Qué mide

```
Silencioso(w) ⟺  estado(w) ∈ {disabled_manually, disabled_inactivity}
              ∨  (estado(w) = active ∧ on(w) no puede alcanzar la rama por defecto)
              ∨  estado(w) ausente o ilegible
```

Tres clases de estado: `ACTIVO`, `APAGADO`, `SIN_REGISTRO`.
Cuatro veredictos de disparador: `ALCANZABLE`, `INALCANZABLE`, `REUTILIZABLE`, `NO_MEDIDO`.
Cinco veredictos globales: `SANO` (RC 0) · `SILENCIO` (RC 1) · `SOLO_MANUAL` (RC 1, correr sólo a mano
puede ser una decisión: se nombra, no se cobra) · `PARCIAL` (RC 2, hay huecos sin medir) · `UNIVERSO_VACIO` (RC 2).
Causas nombradas, nunca un booleano suelto:

| causa | significado |
|---|---|
| `APAGADO_A_MANO` | el registro dice `disabled_manually` |
| `APAGADO_POR_INACTIVIDAD` | GitHub lo apagó por 60 días sin actividad |
| `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch`: no corre solo |
| `RAMA_INALCANZABLE` | todos sus eventos automáticos filtran otra rama que la real |
| `SOLO_POR_LLAMADA` | sólo `workflow_call`: reutilizable, alguien debe invocarlo |
| `TRIGGER_NO_LEIDO` | el `on:` no se pudo leer |
| `REGISTRO_NO_CUBRE_LA_REF` | se audita otra ref: el registro de Actions habla de la rama por defecto |
| `EVENTO_NO_RECONOCIDO` | evento fuera de la lista cerrada: no se asume vivo |

Códigos de salida: **0** sano · **1** hay silencio · **2** no se pudo medir.

Las dos causas de apagado se publican **también como agregado**, en texto y en `--json`
(`"apagados_por_causa": {"APAGADO_A_MANO": n, "APAGADO_POR_INACTIVIDAD": m}`). Son dos historias
distintas: `disabled_manually` es una guarda que un operador apagó y no volvió a encender;
`disabled_inactivity` es un cron que GitHub pausó solo tras 60 días sin actividad. El agregado se
imprime en cero cuando no hay apagados: un cero medido no es un hueco.

## Las tres reglas que lo hacen honesto

1. **Sin contenido no hay verde.** Un workflow activo cuyo `on:` no se pudo leer sale
   `NO_MEDIDO` y el veredicto global baja a `PARCIAL` con RC 2. Un hueco no es un cero.
2. **Un evento que alcanza salva al workflow.** Si `push` filtra `master` pero `pull_request`
   no filtra, el workflow corre: se publica `ALCANZABLE`. El falso rojo es la dirección
   peligrosa de un detector.
3. **Registro incompleto = no medido.** Si `total_count` no cuadra con lo leído, aborta con
   RC 2 en vez de auditar media lista. Tampoco se inventan huérfanos: lo que está en el
   registro y no en la rama se publica como `FUERA_DE_LA_REF` y **no vota**.

## En CI

```yaml
- uses: alexisromtz-lab/ci-silence-audit@v0.1.1
  with:
    repository: ${{ github.repository }}
```

Falla el job si hay silencio (RC 1). Salidas: `veredicto` y `silenciosos`.

## Canarios y pruebas

```bash
python3 ci_silence_audit.py --self-test   # 30 comprobaciones del lector, sin red
python3 -m pytest -q
```

Sin dependencias externas: biblioteca estándar y `urllib`. El bloque `on:` se lee por
indentación, no con un parser YAML — en YAML 1.1 la clave `on` se convierte en el booleano
`true`, y un lector que no lo sabe audita otro archivo del que cree. Formas leídas:
`on: push`, `on: [push, pull_request]`, el bloque de claves con filtros y la secuencia
(`on:` + `- pull_request_target`). Una forma que el lector no conoce sale `NO_MEDIDO`,
nunca verde.

Licencia MIT.
