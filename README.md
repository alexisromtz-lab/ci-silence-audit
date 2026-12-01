# ci-silence-audit

Mide una cosa y la mide hasta el final: **qué automatización de GitHub Actions está declarada pero
no puede trabajar sola**.

Hay tres maneras de que eso ocurra, y no se venden igual:

1. **Apagada a mano.** Alguien apagó una guarda roja y no volvió a encenderla (`disabled_manually`).
2. **Sólo a mano.** El workflow vive, pero su único disparador es `workflow_dispatch`: la guarda
   depende de que alguien se acuerde en cada release o migración.
3. **Sorda.** Está `active` y su `on:` filtra ramas que el repositorio no tiene: nunca dispara.

Sobre **31 repositorios públicos** de alto tráfico (Python y JS/TS) medidos el 30 de noviembre de 2026:
**227 de 825 workflows declarados (27,5 %)** no pueden correr solos. De ellos **168** están
`disabled_manually` y **59** sólo admiten `workflow_dispatch`. `disabled_inactivity = 0` en los 31:
GitHub no pausó nada solo, **todos** los apagados fueron decisiones humanas que nadie revirtió.

Este programa concilia dos fuentes y publica la diferencia:

- **el árbol** — qué `.github/workflows/*.{yml,yaml}` existen en la rama auditada;
- **el registro** — qué dice la API de Actions sobre cada uno (`active`, `disabled_manually`,
  `disabled_inactivity`), más el contenido de los que están encendidos para leer su `on:`.

## Uso

```bash
# sin instalar nada
uvx --from git+https://github.com/alexisromtz-lab/ci-silence-audit@v0.1.4 ci-silence-audit owner/repo

# o desde un clon
python3 ci_silence_audit.py owner/repo
python3 ci_silence_audit.py owner/repo --json > recibo.json
python3 ci_silence_audit.py owner/repo --sin-ramas   # no resuelve filtros: publica RAMA_NO_VERIFICADA
python3 ci_silence_audit.py owner/repo --seguridad-ci # vectores de CI/CD, no silencio
python3 ci_silence_audit.py --arbol-dir . --registro registro.json --ramas ramas.json
```

Repositorios privados: `export GITHUB_TOKEN=...` (con permiso `actions: read`), o `--token`.

## Qué mide

```
Silencioso(w) ⟺  estado(w) ∈ {disabled_manually, disabled_inactivity}
              ∨  (estado(w) = active ∧ on(w) no puede alcanzar la rama por defecto
                                  porque el filtro nombra ramas que NO existen)
              ∨  estado(w) ausente o ilegible
```

La tercera línea es la que cambió en 0.1.2. Antes se publicaba `RAMA_INALCANZABLE` para cualquier
filtro que no cubriera el tronco, y eso afirmaba un hecho que el instrumento nunca había medido: que
la rama no existe. Un filtro sobre `changeset-release/main` es una release funcionando, no una guarda
muerta. Ahora el filtro se resuelve contra `GET /repos/{o}/{r}/branches`:

- alguna rama del filtro existe → `SOLO_EN_OTRA_RAMA`, se informa en `FUERA_DEL_TRONCO` y **no vota**;
- ninguna existe → `RAMA_FANTASMA`, y sí vota;
- no se pudo leer la lista → `RAMA_NO_VERIFICADA`, el veredicto baja a `PARCIAL` y **no se inventa el 404**.

Los patrones se traducen a regex con la sintaxis que documenta GitHub (`*`, `**`, `?`, `[...]`, `+`).
Con `fnmatch`, un patrón como `v[0-9]+-[0-9]+-stable` se leía literal y volvía fantasma toda rama de
release que sí existía; ése era el falso rojo de fondo, no un problema de red.

Tres clases de estado: `ACTIVO`, `APAGADO`, `SIN_REGISTRO`.
Cinco veredictos de disparador: `ALCANZABLE`, `INALCANZABLE`, `OTRA_RAMA`, `REUTILIZABLE`, `NO_MEDIDO`.
Cinco veredictos globales: `SANO` (RC 0) · `SILENCIO` (RC 1) · `SOLO_MANUAL` (RC 1, correr sólo a mano
puede ser una decisión: se nombra como riesgo operativo, no se cobra como defecto) · `PARCIAL` (RC 2,
hay huecos sin medir) · `UNIVERSO_VACIO` (RC 2).
Causas nombradas, nunca un booleano suelto:

| causa | significado | ¿vota? |
|---|---|---|
| `APAGADO_A_MANO` | el registro dice `disabled_manually` | sí |
| `APAGADO_POR_INACTIVIDAD` | GitHub lo apagó por 60 días sin actividad | sí |
| `SIN_DISPARADOR_AUTOMATICO` | sólo `workflow_dispatch`: no corre solo | sí, como `SOLO_MANUAL` |
| `RAMA_FANTASMA` | el filtro nombra ramas que el repositorio no tiene | sí |
| `SOLO_EN_OTRA_RAMA` | el filtro nombra ramas que **sí** existen: corre allí a propósito | no, se informa |
| `EXCLUYE_EL_TRONCO` | `branches-ignore` excluye la rama por defecto: corre en las demás | no, se informa |
| `RAMA_NO_VERIFICADA` | no se pudo leer la lista de ramas | no: `NO_MEDIDO` |
| `SOLO_POR_LLAMADA` | sólo `workflow_call`: reutilizable, alguien debe invocarlo | no, se informa (`REUTILIZABLE`) |
| `TRIGGER_NO_LEIDO` | el `on:` no se pudo leer | no: `NO_MEDIDO` |
| `REGISTRO_NO_CUBRE_LA_REF` | se audita otra ref: el registro de Actions habla de la rama por defecto | no: `NO_MEDIDO` |
| `EVENTO_NO_RECONOCIDO` | evento fuera de la lista cerrada: no se asume vivo | no: `NO_MEDIDO` |

Códigos de salida: **0** sano · **1** hay silencio · **2** no se pudo medir.

Las dos causas de apagado se publican **también como agregado**, en texto y en `--json`
(`"apagados_por_causa": {"APAGADO_A_MANO": n, "APAGADO_POR_INACTIVIDAD": m}`). Son dos historias
distintas: `disabled_manually` es una guarda que un operador apagó y no volvió a encender;
`disabled_inactivity` es un cron que GitHub pausó solo tras 60 días sin actividad. El agregado se
imprime en cero cuando no hay apagados: un cero medido no es un hueco.

## Qué encontró en 31 repositorios públicos

Recibos reproducibles en [`evidencia/barrido_31_20261129_v012/`](evidencia/barrido_31_20261129_v012/),
uno por sujeto, sellados con versión, commit y hora UTC. La tabla entera está en
[`HALLAZGOS.md`](HALLAZGOS.md).

| lo que se midió | repositorios (de 31) | workflows |
|---|---|---|
| silencio duro: al menos una guarda `disabled_manually` | **5** (tt-metal, airflow, biome, next.js, zod) | 168 |
| sólo manual: ninguna apagada, pero guardas críticas que dependen de un humano | **14** | 59 |
| sano: todo el CI declarado puede correr solo | **12** | 0 |
| rama fantasma: filtro sobre ramas que no existen | 0 | 0 |
| `disabled_inactivity` (GitHub pausó solo) | 0 | 0 |

El mercado no está donde parecía. Por cada repositorio con una guarda apagada a mano hay **más de
tres** cuya automatización crítica existe y sólo corre si alguien se acuerda: eso es lo que se audita
y lo que se factura. Y un caso de la muestra (gradio, 410 ramas) parecía silencio y era una rama de
release bien puesta: 0.1.2 lo retiró en vez de cobrarlo.

### Y no es «así lo diseñaron»: publican el triple

La defensa obvia de una guarda manual es que el proyecto publica a mano por diseño. Se midió contra
`GET /repos/{o}/{r}/releases` ([`tools/medir_cadencia.py`](tools/medir_cadencia.py)) y la defensa no
se sostiene:

| grupo | mediana de releases en 12 meses | publican al menos una vez al mes |
|---|---:|---:|
| con fricción (`SILENCIO` / `SOLO_MANUAL`) | **26** | **73 %** |
| `SANO` | 9 | 40 % |

Los repositorios cuya automatización crítica es manual publican **2,9 veces más seguido** que los
sanos. Nadie corta 26 releases al año a mano por elegancia: los corta a mano porque sus guardas no
llegan. La cadencia **no** explica la fricción (AUC 0,313 — el signo va al revés de la explicación
benigna), y el detalle de los 6 sujetos `NO_MEDIDO` está en [`HALLAZGOS.md`](HALLAZGOS.md).

La tabla completa de los 31 sujetos, ordenada por severidad y contrastada celda por celda contra los
recibos, está publicada en
[`PUBLICACION_TECNICA.md`](evidencia/barrido_31_20261129_v012/PUBLICACION_TECNICA.md).

## Modo seguridad: vectores de CI/CD

```bash
python3 ci_silence_audit.py owner/repo --seguridad-ci            # texto
python3 ci_silence_audit.py owner/repo --seguridad-ci --json     # recibo
python3 ci_silence_audit.py owner/repo --seguridad-ci --maximo 200
```

Seis reglas, cada una con su vocabulario cerrado y **medida contra repositorios reales antes de
publicarla**. El modo es de sólo lectura: lee el registro de Actions y el contenido de los workflows
por la API; no clona, no escribe y no ejecuta.

| regla | qué afirma | severidad |
|---|---|---|
| `PWN_REQUEST_CHECKOUT` | `pull_request_target` **y** checkout de `github.event.pull_request.head.*`: código del fork con el token de escritura de la base | CRÍTICA |
| `WORKFLOW_RUN_ESCALATION` | disparado por `workflow_run` **y** descarga el artefacto del run que lo disparó **y** ejecuta un `run:`: un artefacto escrito por un PR entra a un workflow con secretos | CRÍTICA |
| `MUTABLE_ACTION_REF` | una acción de **otro** repositorio anclada a una rama (`@main`, `@master`) en un workflow con `permissions: write` o `secrets.` | ALTA |
| `SILENT_SECURITY_GATE` | `continue-on-error: true` o `|| true` sobre un paso cuyo **nombre** declara una verificación | MEDIA |
| `PERMISSIONS_AUSENTE` | no declara `permissions:` en ningún ámbito **y** el mismo archivo lleva `secrets.` o corre bajo un payload de terceros (`pull_request_target`, `workflow_run`, `issue_comment`…) | MEDIA |
| `SECRETS_HEREDADOS` | un job llama a un workflow reutilizable de **otro** repositorio con `secrets: inherit`: el flujo llamado recibe todos los secretos | ALTA |

`explotable` no es una opinión: es `true` sólo si el registro de Actions dice `active`. Un vector en
un workflow apagado sale `explotable: false` (latente) y nunca se suma como si corriera.

### Y el falso positivo que costó cuatro correcciones

La primera corrida de 25 repositorios encontró cuatro clases de vector que el instrumento inventaba.
Las cuatro están cerradas con test de regresión, porque una auditoría privada se paga con la
credibilidad de quien la firma:

1. **Subcadena no es token** — `mlinter-findings` contiene `lint`.
2. **Una etiqueta con prefijo no es una rama** — `get-vault-secrets/v2.0.0` es una versión.
3. **La ruta no es el propósito** — el `|| true` de `kill -9 ...` y el token `test` que aporta
   `pytorch/test-infra/...` no convierten una limpieza o un SSH en una guarda.
4. **Una acción compuesta del mismo commit no es de terceros** — `pytorch/pytorch/.github/actions/x@main`
   es exactamente tan confiable como el workflow que la llama. Marcarla inflaba el recibo de pytorch
   en 47 vectores.

Efecto medido de las cuatro correcciones: `pytorch` 105 → 39 vectores, `grafana` 33 → 32,
`next.js` 4 → 1.

### El universo se cuenta; el hallazgo se discrimina

Las dos últimas reglas separan **población** de **vector**, y esa separación es la que las hace
útiles. Un workflow sin `permissions:` delega el alcance del token en el default del repositorio, que
el archivo no revela; en 804 workflows de 24 proyectos de primer nivel eso es la mayoría, así que
publicarlo como hallazgo daría 600 líneas de ruido y escondería los 85 vectores reales. Por eso el
recibo trae un bloque `higiene` con la población completa y emite vector sólo donde la ausencia tiene
radio de daño. Igual con `secrets: inherit`: hacia el propio repositorio es el contrato interno de
quien edita los dos archivos (pytorch lo usa 264 veces y es legítimo); hacia otro repositorio es
entregar el llavero a un contrato que no se edita aquí.

```json
"higiene": {"sin_permissions": 27, "con_permissions": 134,
            "secrets_inherit": 264, "secrets_inherit_ajenos": 1}
```

### Lo que este modo no mide

El alcance se declara antes de venderlo: reconoce **herramientas nombradas** (`pytest`, `eslint`,
`semgrep`, `trivy`, `gitleaks`, `golangci`, `sonarqube`, `gofmt`, `mypy`, `codeql`…), no la palabra
genérica `check`; no juzga acciones compuestas del propio repositorio; no inspecciona el contenido de
las acciones de terceros, sólo cómo se anclan; no resuelve el default real de permisos del repositorio
(sólo mide que el archivo no lo acota); y no sigue el grafo de llamadas de un reusable más allá del
primer salto. Un paso llamado `Run checks` no es un cero: es `NO_MEDIDO`.

## Las cuatro reglas que lo hacen honesto

1. **Sin contenido no hay verde.** Un workflow activo cuyo `on:` no se pudo leer sale
   `NO_MEDIDO` y el veredicto global baja a `PARCIAL` con RC 2. Un hueco no es un cero.
2. **Un evento que alcanza salva al workflow.** Si `push` filtra `master` pero `pull_request`
   no filtra, el workflow corre: se publica `ALCANZABLE`. El falso rojo es la dirección
   peligrosa de un detector.
3. **Registro incompleto = no medido.** Si `total_count` no cuadra con lo leído, aborta con
   RC 2 en vez de auditar media lista. Tampoco se inventan huérfanos: lo que está en el
   registro y no en la rama se publica como `FUERA_DE_LA_REF` y **no vota**.
4. **Una rama que existe no es un fantasma.** Un filtro se resuelve contra la lista de ramas
   antes de acusarlo. Si la lista no se pudo leer, el instrumento lo dice: `RAMA_NO_VERIFICADA`
   y `PARCIAL`, nunca un fantasma supuesto. Un detector que grita donde no hay nada deja de
   medir el sistema y empieza a medir su propio ruido.

## En CI

```yaml
- uses: alexisromtz-lab/ci-silence-audit@v0.1.4
  with:
    repository: ${{ github.repository }}
```

Falla el job si hay silencio (RC 1). Salidas: `veredicto` y `silenciosos`.

## Canarios y pruebas

```bash
python3 ci_silence_audit.py --self-test   # canarios del lector, sin red
python3 -m pytest -q
```

Sin dependencias externas: biblioteca estándar y `urllib`. El bloque `on:` se lee por
indentación, no con un parser YAML — en YAML 1.1 la clave `on` se convierte en el booleano
`true`, y un lector que no lo sabe audita otro archivo del que cree. Formas leídas:
`on: push`, `on: [push, pull_request]`, el bloque de claves con filtros y la secuencia
(`on:` + `- pull_request_target`). Una forma que el lector no conoce sale `NO_MEDIDO`,
nunca verde.

Licencia MIT.
