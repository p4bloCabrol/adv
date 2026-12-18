# ¿A dónde vamos? — Plan de implementación y decisiones

14 dic 2026 · Pablo Cabrol · [English version](plan.en.md)

> Este documento manda. Si algo del código contradice una decisión, se para y se pregunta. Este documento y `plan.en.md` se mantienen iguales: cualquier cambio va a los dos en el mismo commit.

## Reglas de trabajo para Claude Code

- Este documento manda. Si algo del código contradice una decisión, se para y se pregunta.
- Una etapa por vez, en orden. Cada etapa en su rama, que sale de `dev`, y su PR contra `dev`; al terminarla, frenar y esperar la revisión de Pablo. A `main` solo se llega con un release (D-11).
- Antes de introducir una librería, una fuente de datos o un cambio de arquitectura que no esté en este documento, escribir la decisión en `docs/decisions/` con el formato de abajo y pedir el visto bueno.
- Ningún criterio de terminado se da por cumplido sin correr el comando que lo prueba y mostrar la salida.
- Nada de claves en el repo: todo por variables de entorno, con `.env.example` documentado.
- No guardar reseñas ni datos de Google más allá del `place_id`.
- Respetar `robots.txt` y los términos de cada sitio que se rastrea, con una pasada por día como máximo.
- Todo el código en inglés, también los nombres del dominio (`Plan`, `Step`, `Event`); los textos de la interfaz en español (D-13).

## Objetivo y alcance

La prueba de concepto es un proyecto para mostrar habilidades de ingeniería de IA, no un negocio a validar. Si después resulta útil para alguien, mejor; pero cada decisión se toma pensando en qué demuestra.

Qué tiene que hacer: a partir de un pedido en lenguaje natural ("sábado a la tarde, 2 adultos y 2 chicos, poca plata"), devolver hasta 3 planes de salida en Paraná y Santa Fe. Cada plan tiene de 1 a 3 paradas y está ordenado por el riesgo de clavarse.

### Dentro del alcance

- Dos ciudades: Paraná y Santa Fe.
- Dos fuentes de eventos rastreadas (una por ciudad) y Google Places para los lugares.
- Un agente con LangChain que arma planes con salida estructurada.
- Una web app instalable en el celular que muestra los planes como tarjetas.
- Un registro de "¿cómo les fue?" que el agente consulta la próxima vez.
- Pruebas medibles de la extracción de eventos y del agente.

### Fuera del alcance

- App nativa, reservas, pagos, cuentas de usuario y publicidad.
- Monetización: queda abierta y no condiciona el diseño.
- Otras ciudades o más de dos fuentes de eventos.

**Origen:** la idea viene de 2019 ("¿Dónde vamos?", preincubación de iupicode). La intuición de entonces, ordenar la oferta según la intención del usuario, se mantiene; lo que cambia es que hoy un modelo entiende esa intención sin tres preguntas fijas.

## Arquitectura

Hay dos caminos separados: la carga de eventos corre sola una vez por día, y el agente responde cada pedido leyendo lo que ya está en SQLite.

```
Carga diaria (fuera de línea)
  agenda Paraná ─┐
                 ├─> rastreador ─> HTML crudo ─> extracción LLM (Event) ─> dedupe ─> SQLite
  agenda Santa Fe┘

Por pedido
  web (PWA) ─> POST /chat (SSE) ─> agente (create_agent)
                                     ├─ search_events   ─> SQLite
                                     ├─ search_places   ─> Google Places (solo place_id guardado)
                                     └─ outing_history / log_outing ─> SQLite
                                   <─ Recommendation (esquema) ─> tarjetas de plan
```

Estructura del repo `adonde-vamos`:

| Carpeta | Qué contiene |
|---|---|
| `ingestion/` | Rastreador por fuente, extracción de eventos con LLM, eliminación de duplicados. Se corre a mano o una vez por día |
| `agent/` | `create_agent`, herramientas y esquemas de salida (Pydantic) |
| `api/` | FastAPI: `POST /chat` con SSE, `POST /outings/{id}/result`, `GET /history` |
| `web/` | React + Vite, instalable en el celular, tarjetas de planes según el diseño de Claude Design |
| `data/` | Base SQLite: eventos, sesiones, salidas y resultados |
| `evals/` | Casos de prueba de la extracción y del agente, con su script |
| `docs/decisions/` | Un archivo por decisión, con el formato de la sección de decisiones |

## Diseño de la PoC

Las pantallas de referencia están en `docs/design/`. La web (etapa 5) y los esquemas (etapas 3 y 6) se ajustan a ellas.

- [`planes.png`](design/planes.png): chat con la respuesta del agente.
- [`como-les-fue.png`](design/como-les-fue.png): registro de la salida.

### Pantalla de planes
- **Encabezado:** logo "VA", "a dónde vamos?" y un botón `+` para empezar un pedido nuevo.
- **Mensaje del usuario** en una burbuja oscura. **Intro del agente** en una burbuja clara, con una frase corta (D-03).
- **Chips del perfil del grupo** que entendió el agente: personas, edades de los chicos, día y franja, movilidad y tope de presupuesto.
- **Selector Lista / Mapa.**
- **Tarjeta de plan:**
  - número de orden, título y etiqueta de riesgo (bajo en celeste, medio en gris);
  - resumen: cantidad de paradas · duración · costo total;
  - pasos en una línea de tiempo, cada uno con hora, nombre, detalle corto y etiqueta de costo (`Gratis`, `A la gorra`, `[$]`);
  - aviso de cruce del túnel a la otra ciudad (en cualquier sentido), con el peaje, cuando corresponde (D-23);
  - señales a favor (✓, celeste) y en contra (!, rosa) (D-05);
  - una explicación de 1 o 2 frases;
  - botones "Vamos con este plan" (primario, magenta) y "Cambiar algo".
- **Pie:** "El riesgo sale de reseñas de grupos parecidos al tuyo y de cómo les fue a ustedes en salidas anteriores."
- **Entrada:** "Contame cómo es la salida…" con un botón de enviar celeste.

### Pantalla "¿Cómo les fue?"
- Contexto arriba: día · nombre del plan.
- **Resultado**, a elegir uno: Salió bárbaro (celeste) · Zafó (gris) · Nos clavamos (magenta).
- ~~**¿Qué pesó más?**, varios a la vez.~~ Reemplazado por un mapa de aspectos (D-28): Espera, Lugar, Comida, Ruido, Precio, Atención, Para los chicos y Clima, cada uno "me gustó", "neutro" o "lo odié", o vacío.
- **Gasto real por persona**, en $.
- **"O contalo en un audio"**: el audio necesita transcripción, que no está en el plan. Antes de implementarlo hay que escribir una decisión nueva (si no, queda fuera de la PoC).
- Botón "Guardar" (magenta).

### Lo que el diseño le pide al esquema `Recommendation`
- `profile`: personas, edades de los chicos, día y franja, movilidad, tope de presupuesto.
- `Plan`: título, riesgo (`low | medium | high`), señales (`signals_for[]`, `signals_against[]`), explicación, duración, costo total, cruce del túnel (y peaje) (D-23).
- `Step`: hora, nombre, detalle, lugar, dirección y ciudad (D-23), costo (`free | pay_what_you_want | paid`, con un monto aproximado si es pago), `place_id` o `event_id`.
- Los textos entre corchetes del diseño (`[PRESUPUESTO]`, `[$ TOTAL]`, `[PEAJE]`, `[$]`) son datos que todavía no tenemos: no se inventan. Salen del pedido, de Places o de la base, y si no hay dato no se muestra un número.

## Plan por etapas

Claude Code construye la app de a una etapa por vez: cada etapa es una rama y un PR, y se frena al terminarla para que Pablo la revise. Una etapa está terminada solo cuando su criterio se cumple con un comando que se puede correr, no con una opinión.

1. **Esqueleto del repo.**
   - Crear `adonde-vamos` con las carpetas de la arquitectura, `pyproject.toml` (Python 3.12, uv), `web/` con Vite + React + TypeScript, `.env.example` sin claves reales y un `README.md` con la historia de 2019 y el objetivo.
   - Crear `CLAUDE.md` con las reglas de trabajo y `docs/decisions/` con las decisiones D-01 a D-10 de este documento, un archivo cada una.
   - **Terminado cuando:** `uv run pytest` y `npm run build` pasan en limpio.
2. **Ingesta de eventos.**
   - Un rastreador por fuente: una agenda de Paraná y una de Santa Fe. Antes de escribirlo, revisar `robots.txt` y si hay RSS, iCal o datos abiertos (D-06).
   - Extracción con LLM al esquema `Event` (título, fecha, hora, lugar, ciudad, costo: gratis, a la gorra o pago, apto para chicos, link a la fuente).
   - Eliminación de duplicados y guardado en SQLite. Un comando: `uv run python -m ingestion.run`.
   - **Terminado cuando:** hay 30 eventos cargados a mano en `evals/expected_events.json` y la evaluación de extracción da su número (sección de validación).
3. **Agente mínimo por consola.**
   - `create_agent` con las herramientas `search_places` (Places, solo guarda `place_id`) y `search_events` (SQLite).
   - Salida estructurada `Recommendation`: perfil del grupo y de 1 a 3 planes, cada uno con 1 a 3 pasos (D-04).
   - Si falta un dato clave del grupo, pregunta en vez de recomendar.
   - **Terminado cuando:** `uv run python -m agent.cli "sábado a la tarde, 2 adultos y 2 chicos"` devuelve JSON válido contra el esquema.
4. **API.**
   - FastAPI con `POST /chat` (SSE, con `session_id`), `POST /outings/{id}/result` y `GET /history`.
   - **Terminado cuando:** hay pruebas de cada endpoint con el modelo simulado, sin llamadas reales.
5. **Web app.**
   - Chat con respuesta progresiva, las tarjetas de plan del diseño (pasos con horario, etiqueta de costo, aviso de cruce del túnel, riesgo con texto) y el selector Lista / Mapa.
   - Instalable en el celular (manifest y service worker). Colores y logo de la marca.
   - **Terminado cuando:** el flujo pedido → planes → elegir plan funciona en el celular contra la API local.
6. **Memoria de salidas.**
   - Pantalla "¿Cómo les fue?", que registra el resultado, y herramienta `outing_history`, que lo lee (D-28). El agente consulta el historial antes de recomendar y lo menciona si cambia la recomendación.
   - **Terminado cuando:** un caso de prueba muestra que después de registrar "nos clavamos por la espera" en un lugar, ese lugar baja de riesgo bajo.
7. **Evaluación del agente.**
   - Entre 10 y 15 pedidos con expectativas que se verifican por código (sección de validación). Un comando: `uv run python -m evals.agent`.
   - **Terminado cuando:** el reporte se genera y queda guardado en `evals/reports/` con fecha.
8. **Demo publicada.**
   - Deploy de la API y de la web, README con capturas, cómo correrlo y los números de las evaluaciones.
   - **Terminado cuando:** hay un link que se puede abrir desde el celular de otra persona.

## Registro de decisiones

Cada decisión deja escrito por qué se eligió y cómo se sabe si fue un error. Cada una se copia a `docs/decisions/D-XX-<name>.md` con estos mismos campos. Una decisión nueva o un cambio de rumbo se agrega acá antes de escribir código, con el número siguiente; una decisión que se cambia no se borra: se marca como reemplazada y se enlaza la nueva.

### D-01 · LangChain con create_agent, sin LangGraph
- **Contexto:** el flujo es pedir, buscar, armar planes y responder. Los ciclos que aparecen (preguntar lo que falta, aflojar una restricción) los resuelve el propio ciclo del agente.
- **Decisión:** un solo agente con `create_agent` y herramientas. Nada de grafos explícitos ni de varios agentes.
- **Descartado:** LangGraph (complejidad sin un ciclo que lo necesite); varios agentes que conversan entre sí (es teatro para esta tarea).
- **Se revisa si:** aparece un flujo que el agente no puede resolver solo, por ejemplo pausar varios días y retomar el mismo hilo.

### D-02 · Servicio en Python más web app instalable, sin app nativa
- **Contexto:** la demo tiene que poder abrirse desde un link; el frente es el terreno fuerte de Pablo.
- **Decisión:** FastAPI para el agente y React + Vite instalable en el celular (PWA).
- **Descartado:** React Native (suma un frente que no aporta al objetivo); todo en un solo proceso (mezcla el agente con la interfaz).
- **Se revisa si:** hace falta algo que el navegador no da, como notificaciones confiables en iPhone.

### D-03 · Respuesta en bloques estructurados, no en texto libre
- **Contexto:** en un chat, una lista de opciones se entiende a la primera si se ve como tarjetas.
- **Decisión:** el agente devuelve una `Recommendation` validada por esquema; la web la dibuja como tarjetas y el texto queda para la frase de introducción.
- **Descartado:** solo texto (difícil de comparar y de probar por código).
- **Se valida con:** cero respuestas que no pasen el esquema en la evaluación del agente.

### D-04 · La unidad es el plan, no el lugar
- **Contexto:** en 2019 apareció que una salida suele ser una actividad más comer, porque el traslado ya está pagado; y hoy mucha gente solo puede hacer una cosa.
- **Decisión:** un plan tiene de 1 a 3 pasos. Un lugar o un evento es un paso. Hasta 3 planes por respuesta.
- **Descartado:** recomendar lugares sueltos (no cubre el caso de la salida con varias paradas).
- **Se valida con:** casos de prueba que esperan un plan de un solo paso y otros de dos.

### D-05 · Riesgo de clavarse en tres niveles, no un puntaje
- **Contexto:** para quien tiene poca plata y una sola salida, importa más no equivocarse que encontrar el mejor lugar.
- **Decisión:** cada plan tiene riesgo bajo, medio o alto, con las señales a favor y en contra que lo explican.
- **Descartado:** estrellas o un número de 1 a 10 (dan falsa precisión y no dicen por qué).
- **Se valida con:** que cada señal pueda rastrearse a una reseña, un dato del lugar o el historial del grupo.

### D-06 · Dos fuentes de datos: Google Places para lugares y agendas rastreadas para eventos
- **Contexto:** lo gratis, lo que es a la gorra y lo que pasa este fin de semana no está en Google. La API de Places devuelve como mucho 5 reseñas por lugar y no permite guardarlas; solo el `place_id` se puede guardar sin límite.
- **Decisión:** de Places se guarda solo el `place_id` y el resto se pide en el momento. Los eventos se rastrean de una agenda de Paraná y una de Santa Fe.
- **Descartado:** rastrear Google Maps (va contra sus términos); usar solo Google (pierde la oferta gratuita).
- **Reglas:** respetar `robots.txt` y los términos de cada sitio; preferir RSS, iCal o datos abiertos si existen; una pasada por día; guardar siempre el link a la fuente y mostrarlo.

### D-07 · Carga diaria fuera de línea; el agente no navega en vivo
- **Contexto:** navegar en cada pedido es lento, caro e imposible de probar de forma repetible.
- **Decisión:** la ingesta corre aparte y guarda en SQLite; el agente solo consulta la base.
- **Descartado:** búsqueda web en vivo como herramienta del agente.
- **Se revisa si:** los eventos que aparecen en el día resultan importantes y la carga diaria se los pierde.

### D-08 · Extracción de eventos con LLM a un esquema fijo
- **Contexto:** cada agenda tiene otro formato y lo cambia sin avisar.
- **Decisión:** el HTML crudo se guarda y un modelo extrae `Event` validado por esquema; luego se eliminan los duplicados entre fuentes.
- **Descartado:** selectores CSS escritos a mano por sitio (se rompen en cada rediseño).
- **Se valida con:** la evaluación contra 30 eventos cargados a mano. Además, una alerta si una fuente devuelve cero eventos.

### D-09 · SQLite como única base
- **Estado:** reemplazada en parte por D-19 (Postgres en Supabase para la demo publicada; SQLite sigue para trabajar en local).
- **Contexto:** es una prueba de concepto con un solo usuario a la vez.
- **Decisión:** un archivo SQLite para eventos, sesiones, salidas y resultados.
- **Descartado:** Postgres o una base vectorial (no hay un problema que los necesite todavía).
- **Se revisa si:** el deploy no permite un disco persistente.

### D-10 · Memoria como registro de "¿cómo les fue?"
- **Contexto:** lo único que Google no tiene es cómo salió cada salida para cada tipo de grupo.
- **Decisión:** después de la salida se registra resultado (bárbaro, zafó, nos clavamos), motivos y gasto real. El agente consulta ese historial antes de recomendar.
- **Descartado:** perfiles de gustos inferidos por el modelo (no se pueden verificar).
- **Se valida con:** la prueba de la etapa 6.

### D-11 · Ramas `main` y `dev`, releases con versionado semántico
- **Contexto:** el plan pide una rama y un PR por etapa, pero no dice contra qué rama. Pablo quiere que `main` refleje solo versiones publicadas.
- **Decisión:**
  - `main` tiene solo releases. Cada merge a `main` lleva un tag `vX.Y.Z` y un release en GitHub con las notas.
  - `dev` es la rama de integración. Cada etapa sale de `dev` como `stage-N-<name>` y vuelve por PR.
  - Un release es un PR de `dev` a `main`, seguido del tag.
  - Los PRs de etapa entran a `dev` con squash (un commit por etapa); los releases entran a `main` con merge commit, para que `dev` y `main` no se separen. El ruleset del repo solo permite merge y squash.
  - Versionado semántico mientras sea PoC: `0.N.0` al cerrar la etapa N, `0.N.1`, `0.N.2`… para arreglos, y `1.0.0` con la demo publicada (etapa 8).
  - Excepción: el commit inicial va directo a `main` y de ahí sale `dev`.
  - Commits y PRs sin líneas de autoría de IA (`Co-Authored-By: Claude…`, "Generated with Claude Code").
- **Descartado:** solo `main` con PRs (mezcla lo publicado con el trabajo en curso); git-flow completo con ramas `release/*` y `hotfix/*` (es demasiada ceremonia para una persona).
- **Se revisa si:** mantener `dev` y `main` sincronizadas cuesta más de lo que aporta, por ejemplo si cada etapa termina siempre en un release.

### D-12 · Documentación oficial para la API y APIs oficiales de LangChain para el agente
- **Contexto:** Pablo quiere que la API y el agente se construyan y se documenten de la forma estándar, para que cualquiera que conozca FastAPI o LangChain los lea sin aprender convenciones propias.
- **Decisión:**
  - **API:** la documentación es el OpenAPI que genera FastAPI, servido en `/docs` (Swagger UI) y `/redoc`. Queda activo en todos los entornos, también en la demo publicada, para que la web del proyecto y el README lo enlacen. Cada endpoint declara modelos Pydantic de pedido y respuesta, `summary`, `description`, `tags` y sus respuestas de error. El esquema se exporta a `docs/api/openapi.json`; una prueba falla si el archivo está desactualizado. Los eventos SSE de `POST /chat` también son modelos Pydantic, referenciados en la descripción del endpoint, porque OpenAPI no puede describir un stream.
  - **Agente:** se construye como lo describe la documentación de LangChain v1: `create_agent` de `langchain.agents`, el modelo como texto `"proveedor:modelo"`, herramientas con el decorador `@tool`, argumentos tipados y docstring (el docstring es lo que lee el modelo), y `response_format=Recommendation` leído de `result["structured_response"]`. Cada campo del esquema tiene `Field(description=...)`. Antes de escribir código del agente, se consulta la documentación oficial vigente en vez de confiar en la memoria.
- **Descartado:** documentación de la API escrita a mano (se desactualiza respecto del código); un ciclo de agente propio, o APIs viejas como `AgentExecutor`, `initialize_agent` o `langgraph.prebuilt.create_react_agent` (reemplazadas por `create_agent` en v1).
- **Se valida con:** una prueba que compara `docs/api/openapi.json` con `app.openapi()`; una prueba de que cada herramienta tiene docstring y cada campo de `Recommendation` tiene descripción.
- **Se revisa si:** los eventos SSE necesitan una documentación más rica que la descripción del endpoint (por ejemplo, AsyncAPI).

### D-13 · Todo el código en inglés; la interfaz en español
- **Contexto:** el repo es una pieza de portfolio, y lo leen personas que no hablan español. Carpetas como `ingesta/` o `datos/` no les decían nada, y la regla anterior (español para el dominio, inglés para el framework) mezclaba los dos idiomas en cada archivo.
- **Decisión:** todo lo que es código va en inglés: carpetas, módulos, clases, funciones, herramientas, endpoints, tablas, nombres de archivo y de ramas (`stage-N-<name>`). Los textos de la interfaz van en español, porque los usuarios están en Paraná y Santa Fe. El plan sigue en dos idiomas. Reemplaza la regla de trabajo de "español para el dominio".
- **Descartado:** dejar las carpetas en español con un README por carpeta que las traduzca (el lector depende de abrir cada README); pasar a inglés solo las carpetas (deja la mezcla dentro del código).
- **Se revisa si:** un término del dominio no tiene un equivalente fiel en inglés; en ese caso se deja la palabra en español en el código y se explica en el glosario.

### D-14 · Fuentes de eventos: las agendas municipales de Santa Fe y Paraná
- **Contexto:** D-06 pide una agenda por ciudad, prefiriendo RSS, iCal o datos abiertos. Revisado el 14/12/2026:
  - **Santa Fe:** `agenda.santafeciudad.gov.ar` (WordPress). El `robots.txt` solo bloquea `/wp-admin/`. El RSS tiene solo el post de prueba de WordPress, la ruta REST de eventos responde 401 y no hay iCal. Los datos están al día (con año), y cada tarjeta trae título, fechas, horario, lugar, categoría y costo ("Gratuito" o "Arancelado", sin montos). El listado `/eventos/` tiene unas 4 páginas (`?pno=N`).
  - **Paraná:** `www.parana.gob.ar/agenda`. El `robots.txt` no tiene reglas, solo un bloque de "content signals" sin valores. El RSS es de noticias, no de eventos, y el portal de datos abiertos no tiene un dataset de eventos. El listado tiene 2 páginas que mezclan eventos pasados y próximos. Cada evento tiene su página de detalle (`/landingsagenda/<slug>`) con día, horario, lugar con dirección, organizador y precio en texto libre. Las fechas no traen año.
- **Decisión:** se rastrea el HTML de esas dos agendas:
  - Santa Fe: todas las páginas de `/eventos/` y la página de detalle de cada evento (cambio del 16/12/2026: el listado no tiene dirección y la página de detalle sí; ver D-23);
  - Paraná: todas las páginas de `/agenda` y la página de detalle de cada evento.
  - Reglas: una pasada por día; un user agent que identifica al rastreador con la URL del repo; revisar `robots.txt` y las content signals en cada pasada, y frenar si una señal prohíbe el uso con IA (`ai-input=no`); una pausa entre pedidos; guardar y mostrar siempre el link a la fuente.
  - Para Paraná, el año es aquel (el anterior, el actual o el siguiente) en que ese día y mes caen en el día de la semana indicado, el más cercano a hoy. Lo comprueba el código, no el modelo: "Jueves 10 de diciembre" visto el 14/12/2026 es de 2026, aunque ya pasó.
- **Descartado:** la API REST de Santa Fe (pide credenciales); el RSS de noticias de Paraná (los eventos quedan perdidos en el texto de las noticias); los medios que republican las agendas (son de segunda mano y menos estructurados); los sitios de cultura provinciales (se superponen con las agendas municipales).
- **Se revisa si:** un sitio agrega una restricción en `robots.txt` o en sus content signals, publica un feed o datos abiertos, o el sesgo hacia lo municipal (eventos mayormente gratuitos y oficiales) empobrece los planes.

### D-15 · Librerías para la ingesta
- **Contexto:** la etapa 2 necesita un cliente HTTP, limpiar el HTML, el esquema del evento, una llamada al modelo con salida estructurada y zonas horarias. Ninguna de esas librerías estaba en el plan.
- **Decisión:**
  - `pydantic` para el esquema `Event` (el plan ya la nombra para los esquemas);
  - `httpx` para HTTP: el cliente estándar moderno, con un transporte simulado para que `pytest` nunca salga a internet;
  - `beautifulsoup4` para sacar scripts, estilos y menús de forma genérica antes de llamar al modelo, sin selectores por sitio (D-08), para ahorrar tokens;
  - `langchain-anthropic` con `init_chat_model("anthropic:<modelo>").with_structured_output(Event)` (D-12);
  - `anthropic`, el SDK que usa `langchain-anthropic`, declarado de forma directa porque el código atrapa sus tipos de error (lo encontró la revisión de D-20);
  - `tzdata`, porque Python en Windows no trae la base de zonas horarias;
  - `robots.txt` se lee con `urllib.robotparser`, de la librería estándar.
- **Descartado:** `requests` (no trae transporte simulado); `scrapy` (un framework entero para unas 23 páginas por día); `selectolax` o `lxml` solos (más rápidos, pero menos conocidos, y la velocidad acá no importa).
- **Se revisa si:** una fuente empieza a dibujar sus eventos con JavaScript, lo que obligaría a usar un navegador sin interfaz.

### D-16 · Trazas en LangSmith, opcionales y apagadas por defecto
- **Contexto:** para depurar la extracción y el agente sirve ver cada llamada al modelo: entrada, salida, tokens, costo y tiempo. LangChain manda las trazas a LangSmith solo con variables de entorno, sin código.
- **Decisión:** `LANGSMITH_TRACING`, `LANGSMITH_API_KEY` y `LANGSMITH_PROJECT` en el `.env`, con las trazas apagadas por defecto. Se prenden para depurar o para revisar una evaluación. Lo que se registra (el HTML de las agendas, los pedidos) queda en los servidores de LangSmith.
- **Descartado:** un registro propio de cada llamada (reinventa lo que da LangSmith); OpenTelemetry (necesita un backend que no tenemos).
- **Se revisa si:** los pedidos de los usuarios traen datos personales que no deberían salir de nuestra infraestructura.

### D-17 · Claude Haiku 5.5 como modelo por defecto
- **Contexto:** quedaba pendiente qué modelo usar para la extracción y para el agente. Pablo usó Haiku con buenos prompts a un costo muy bajo, y las tareas son acotadas: extraer campos y armar planes a partir de pocas herramientas.
- **Decisión:** `claude-haiku-5-5` para la extracción y para el agente. La evaluación de extracción lo confirma: si no llega a las metas (fecha y hora ≥ 90 %, costo ≥ 85 %), se prueba `claude-sonnet-5-5` y el cambio se registra como decisión nueva. El ID del modelo va en la configuración, no en el código.
- **Descartado:** arrancar con un modelo más grande "por las dudas" (más costo sin evidencia de que haga falta); comparar tres modelos de entrada (gasta en evaluaciones antes de tener un motivo).
- **Se valida con:** la evaluación de extracción (etapa 2) y la del agente (etapa 7).

### D-18 · Salvaguardas: el agente solo habla de salidas
- **Contexto:** un chat público va a recibir pedidos de escribir código, hablar de filosofía o ignorar sus instrucciones. Cada uno cuesta plata y puede hacer que la app diga cosas que no debe.
- **Decisión:** cinco capas, armadas con middleware de LangChain v1 (D-12):
  1. **Control de tema:** un middleware `before_agent` le pide a Haiku que clasifique el pedido (una salida en Paraná o Santa Fe, o no). Los pedidos fuera de tema reciben una respuesta fija y terminan ahí, sin correr el agente ni llamar a herramientas.
  2. **Respuesta atada al esquema:** el agente solo puede devolver una `Recommendation` (planes, una pregunta o fuera de tema). El único texto libre es una introducción corta con largo máximo (D-03).
  3. **Topes por pedido:** `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware`, un largo máximo para el mensaje del usuario y un `max_tokens` acotado.
  4. **Límites en la API (etapa 4):** pedidos por dispositivo e IP por día (D-25), y un tope de gasto mensual en la consola de Anthropic.
  5. **El texto rastreado es un dato:** el texto de los eventos llega al modelo marcado como contenido de un evento, y las herramientas solo devuelven campos del esquema, nunca texto suelto.
  - Si el filtro de seguridad de Anthropic rechaza un pedido (`stop_reason: "refusal"`; Haiku no tiene respaldo automático), el usuario recibe la misma respuesta fija.
- **Descartado:** confiar solo en el prompt del sistema (fácil de esquivar); un servicio de moderación externo (otra dependencia para un problema que cubre el control de tema).
- **Se valida con:** pedidos fuera de tema e intentos de manipulación en la evaluación del agente (etapa 7), que tienen que terminar todos como fuera de tema. Meta: 100 %.

### D-19 · Supabase (Postgres) como base de la demo publicada
- **Contexto:** D-09 decía que se revisaba SQLite si el deploy no tiene disco persistente. Pablo no tiene servidor propio, y Supabase es fácil de configurar.
- **Decisión:** en la etapa 8 la base pasa a Supabase (Postgres). Hasta entonces, SQLite para trabajar en local y para las pruebas. Desde ahora el SQL se escribe para que funcione en los dos (por ejemplo `INSERT … ON CONFLICT`, no `INSERT OR REPLACE`), y todo el acceso a la base está en un solo módulo, así el cambio toca solo ese módulo. Reemplaza en parte a D-09 (SQLite sigue para trabajar en local).
- **Descartado:** un servidor con disco persistente (Pablo no tiene); Turso (SQLite alojado: menos código para cambiar, pero menos conocido que Supabase).
- **Se revisa si:** el plan gratuito de Supabase molesta, por ejemplo porque pausa el proyecto después de un tiempo sin uso.

### D-20 · Calidad antes de cada PR: revisión, pruebas sin puntos ciegos y CI
- **Contexto:** el código de la etapa 2 llegó a `main` sin revisión de código. La segunda pasada real guardó cada evento dos veces: cambió una clave y las filas viejas no tenían migración. Después, una revisión hecha a posteriori encontró 9 problemas reales más que las pruebas y la evaluación no habían detectado. Pablo quiere que cada commit pensado para un PR se revise antes, pruebas que busquen los puntos ciegos, y solo métodos que todavía aporten con los agentes actuales (verificados, no supuestos).
- **Decisión:**
  - **Revisión con herramientas oficiales.** El `/code-review` que trae Claude Code (`/code-review medium --include-nits dev...HEAD`) busca errores de lógica y respeta `CLAUDE.md`. Un `REVIEW.md` en la raíz agrega las reglas del proyecto que un revisor genérico no puede saber y le pide comparar el diff con su etapa en el plan. Hace falta `--include-nits`: en Opus 5.5, las violaciones de `CLAUDE.md` salen como nits, que están ocultos por defecto.
  - **Por ahora, ningún skill de revisión propio.** Que `/code-review` revise contra una especificación no está documentado. Se prueba en el próximo PR, sembrando un requisito faltante. Solo si no lo detecta, se suma un skill chico `pr-spec-review`, adaptado del `code-review` de Matt Pocock (licencia MIT, versión fija, con crédito y sin revisiones recursivas).
  - **Un skill `verify`** (`.claude/skills/verify/`): Claude Code corre un skill del proyecto con ese nombre antes de cada commit. Corre las pruebas con cobertura, `ruff` y el build de la web si cambió `web/`.
  - **Pruebas que buscan puntos ciegos:** cobertura de ramas (`pytest-cov`) como mapa; pruebas de propiedades (`hypothesis`) para las funciones puras; pruebas de mutación (`mutmut`), que siembran errores chicos y muestran los que ninguna prueba detecta.
  - **`ruff`** para el lint y el formato de Python (`oxlint` ya cubre `web/`).
  - **CI en GitHub Actions:** `ci.yml` corre las pruebas, ruff y el build de la web en cada PR hacia `dev` o `main`, como chequeo obligatorio. `mutation.yml` corre `mutmut` en Linux cuando un PR recibe la etiqueta `mutation`, o a mano: mutmut 3 necesita `fork()` y se cuelga en Windows nativo.
  - **Las reglas crecen con evidencia:** se agrega una regla cuando un error se repite. Una tecnología nueva suma su linter y nada más hasta entonces.
- **Descartado:** un skill de revisión por lenguaje (los PRs mezclan lenguajes, y las reglas comunes quedarían duplicadas); instalar el plugin completo `mattpocock-skills` (choca con el `/code-review` incluido, tiene un error abierto en el que los subagentes se multiplican, y se actualiza solo); usar tal cual los revisores globales de Pablo (escritos para un proyecto en TypeScript con Supabase, con una regla de i18n que acá no aplica); correr `mutmut` en local (colgó la máquina de Pablo).
- **Se valida con:** cada PR tiene una sección "Review" y el CI en verde; el puntaje de mutación antes y después de cada tanda de pruebas nuevas se muestra en el PR.
- **Se revisa si:** `/code-review` no detecta faltantes respecto de la especificación (entonces se suma `pr-spec-review`), o el tiempo del CI crece tanto que demora los PRs.

### D-21 · Seguridad del rastreador: los sitios y la salida del modelo no son confiables
- **Contexto:** Pablo preguntó cómo nos defendemos de sitios web con partes inseguras, ya que leemos páginas web y no solo APIs. Ya estaba cubierto: no se ejecuta nada de las páginas (no hay navegador ni JavaScript), se verifican los certificados TLS, el texto de las páginas llega al modelo como dato (D-18) y el modelo de extracción no tiene herramientas, las claves nunca salen, y Socket Security revisa las dependencias en cada PR. Una revisión del código encontró cinco huecos: los links descubiertos podían salir del sitio de la fuente (los patrones miraban solo la ruta); las redirecciones se seguían a cualquier lado; las respuestas no tenían límite de tamaño ni de tipo; el `source_url` que devuelve el modelo se guardaba sin controlar, y se va a mostrar a los usuarios como link (podía pasar un `javascript:` o un link de phishing); y los campos de texto no tenían largo máximo.
- **Decisión:**
  - Solo se siguen links https del mismo dominio de la fuente.
  - Las redirecciones se siguen a mano, hasta 5, y cada salto tiene que quedarse en el dominio de la fuente: una redirección a otro sitio se rechaza antes de pedirla.
  - Las respuestas se leen de a partes y se cortan a los 5 MB (512 KiB para robots.txt), diga lo que diga `content-length`; las páginas tienen que ser HTML.
  - Todo lo que devuelve el modelo se trata como entrada no confiable (`ingestion/safety.py`): `source_url` tiene que ser https y del dominio de la fuente, o el evento se rechaza y se cuenta; los campos de texto libre tienen un largo máximo controlado en el código (no en el esquema, porque no se verificó que la salida estructurada acepte `maxLength`).
  - Regla para la etapa 5, en `REVIEW.md`: el texto de los eventos se muestra como texto, nunca como HTML.
  - Cada medida tiene una prueba que intenta el ataque y verifica que se bloquea.
- **Descartado:** un navegador sin interfaz (ejecutaría el JavaScript de los sitios, que es una superficie de ataque mayor, y no hace falta: las dos agendas se generan en el servidor); una librería para sanear HTML (nunca mostramos el HTML, solo extraemos texto de él).
- **Se revisa si:** una fuente necesita JavaScript para mostrar sus eventos, o los eventos empiezan a enlazar páginas de otros dominios (por ejemplo, sitios de entradas), lo que pediría una lista de dominios permitidos.

### D-22 · Google Places: Text Search (New) con reseñas, pocas llamadas por pedido
- **Contexto:** la etapa 3 necesita lugares para los planes, y D-05 dice que el riesgo sale de reseñas de grupos parecidos al del usuario. Places cobra cada llamada según el campo más caro que pide. Revisado el 15/12/2026 en la documentación de Places API (New):
  - los campos básicos cuestan US$ 32 cada 1000 llamadas, con 5000 gratis por mes;
  - puntaje, nivel de precio y horarios cuestan US$ 35, con 1000 gratis por mes;
  - las reseñas y "apto para chicos" cuestan US$ 40, con 1000 gratis por mes.
  - Política: solo se puede guardar el `place_id`. Las reseñas que se muestran a usuarios necesitan su autor y el crédito de Google Maps.
- **Decisión:**
  - `search_places` llama a Text Search (New) con `httpx` (sin librería nueva), en español, para Argentina, con preferencia por un círculo alrededor de la ciudad, y como mucho 5 resultados.
  - Campos: id, nombre, dirección, link de Google Maps, puntaje, cantidad de opiniones, nivel de precio, horarios, apto para chicos y reseñas (elección de Pablo). El texto de las reseñas se recorta y llega al modelo como dato (D-18).
  - Como mucho 2 llamadas a Places por pedido, con un límite de llamadas a la herramienta. Además, Pablo pone una cuota diaria en Google Cloud, para que un error no dispare la cuenta.
  - La máscara de campos también pide `location` (un campo Pro, debajo del nivel que ya se paga, así que no cuesta más). Se usa solo para saber si un lugar está a menos de 15 km del centro de Paraná o de Santa Fe, y si no, se descarta; nunca se guarda. Agregado el 17/12/2026: sacar la ciudad del texto de la dirección fallaba con direcciones cortas y con pueblos como Villa Paranacito.
  - De Places no se guarda nada salvo el `place_id` (D-06). Mostrar las reseñas con su autor y el crédito de Google Maps es tarea de la etapa 5.
  - `pytest` nunca llama a Places: las pruebas usan un transporte simulado.
- **Descartado:** solo campos básicos (el agente no tendría con qué juzgar el riesgo); puntaje sin reseñas (US$ 5 más barato cada 1000, pero el riesgo se apoyaría en un número sin un porqué); el paquete `googlemaps` de Python (apunta a la API vieja, y `httpx` ya está).
- **Se revisa si:** las llamadas del mes se acercan a las 1000 gratis, o la evaluación muestra que las reseñas no cambian el riesgo que da el agente.

### D-23 · Cada paso dice dónde, y la ciudad del grupo va primero
- **Contexto:** las primeras pruebas reales del agente (etapa 3) mostraron dos huecos. Los planes nunca decían dónde era cada paso: `Step` no tenía lugar ni dirección, así que ni las direcciones de Paraná que ya estaban guardadas llegaban al usuario, y los eventos de Santa Fe no tenían dirección porque solo se leían los listados (D-14), que no la muestran; la página de detalle de cada evento sí ("Dónde: Ríos de Gula, 1 de enero 1400, Santa Fe", revisado el 16/12/2026). Y las dos ciudades se buscaban igual, así que un grupo que no decía su ciudad recibía planes del otro lado del túnel. Pablo: el lugar es clave; buscarlo en Google es mala estrategia; la ciudad del grupo va primero y la otra es el plan B.
- **Decisión:**
  - Cada `Step` lleva `venue`, `address` y `city`, que completa el código con lo que devolvió la herramienta (la fila del evento o el resultado de Places), nunca el modelo.
  - Santa Fe se recorre como Paraná: listados y la página de detalle de cada evento (cambia D-14). Son unas 35 páginas y llamadas al modelo más por pasada diaria (unos 70 s de pausas de cortesía y menos de un centavo de dólar de Haiku); las fallas siguen con el mismo tope.
  - La ciudad del grupo va primero y la otra es el plan B. Si el pedido no dice la ciudad, es Paraná, y el perfil lo muestra para que el usuario pueda corregirlo.
  - El cruce del túnel lo decide el código según las ciudades de los pasos (`crosses_tunnel`, en los dos sentidos). Suma una señal en contra, y los planes en la ciudad del grupo se ordenan antes que los del plan B, y después por riesgo.
- **Descartado:** buscar en Google Places el lugar de los eventos (una segunda fuente puede no coincidir con la agenda, cuesta una llamada por evento, y la agenda ya tiene la dirección); preguntar la ciudad en cada pedido (una pregunta más en casi todos los pedidos, cuando la mayoría de los usuarios está en Paraná).
- **Se revisa si:** los usuarios de Santa Fe pasan a ser mayoría, o una fuente deja de publicar direcciones.

### D-24 · La API: FastAPI con su SSE incorporado, sesiones en tablas propias
- **Contexto:** la etapa 4 necesita una API HTTP entre la web y el agente: un chat que muestre el avance, sesiones para que el agente recuerde qué preguntó, y salidas para registrar cómo les fue (D-10). Revisado el 16/12/2026: FastAPI trae Server-Sent Events (`fastapi.sse`) desde la 0.135 (la última es la 0.168), con eventos tipados como modelos de Pydantic. El checkpointer de LangGraph guarda las conversaciones en tablas propias y necesita un paquete por cada base de datos.
- **Decisión:**
  - `fastapi` (≥ 0.135, por `fastapi.sse.EventSourceResponse`) y `uvicorn` para correrla.
  - `POST /chat` manda eventos SSE tipados: `progress` (cada herramienta que llama el agente), después `answer` (con `session_id` y la `Recommendation`) o `error`.
  - La conversación vive en tablas propias, `sessions` y `messages`, en `store.py`, con SQL portable (D-19). Cada turno le pasa al agente los turnos anteriores.
  - `POST /outings` guarda el plan elegido ("Vamos con este plan"): título, día, y el `event_id` o `place_id`, la hora y el costo de cada paso. De Google, nada salvo el `place_id` (D-06). `POST /outings/{id}/result` registra el resultado (bárbaro, zafó, nos clavamos), los motivos del diseño y el gasto real por persona; `GET /history` lista las salidas con su resultado.
  - Un plan con algún paso de Google Places se guarda sin las palabras del modelo sobre él (título, explicación, señales): solo los IDs, horas y costos de sus pasos, su riesgo y un título genérico ("Salida del 19/12"). Esas palabras repiten puntajes y reseñas, y las opiniones cambian, así que quedarían viejas; el lugar se vuelve a consultar cuando hace falta. Los planes hechos solo con eventos de nuestra agenda se guardan completos.
  - No hay cuentas (fuera de alcance): la web manda un identificador de dispositivo al azar en un encabezado, que alcanza para agrupar las salidas y los límites de una persona. No es autenticación.
- **Descartado:** `sse-starlette` (FastAPI ya trae SSE); el checkpointer de LangGraph (tablas propias fuera de `store.py`, contra D-19, y otro paquete para Postgres); guardar las conversaciones en memoria (se pierden en cada reinicio).
- **Se revisa si:** la web necesita cuentas, o una conversación no entra en un pedido.

### D-25 · Límite diario por persona (capa 4 de D-18)
- **Contexto:** la demo publicada llama a un modelo pago y a Google Places para cualquiera que tenga el link. Pablo no la va a mantener como servicio: con una búsqueda por persona por día alcanza para mostrarla.
- **Decisión:**
  - Por día, como mucho 10 mensajes y 1 respuesta con planes. Una vez dada la respuesta con planes, el resto del día recibe `429` con un mensaje fijo en español. Las preguntas y las respuestas fuera de tema cuentan solo para los 10.
  - A una persona se la cuenta por identificador de dispositivo y por IP, por separado: si cualquiera de los dos llega al límite, se bloquea. La IP se guarda solo como hash con sal (`ADV_IP_SALT`). Confiar en `X-Forwarded-For` queda para el deploy (etapa 8), detrás de un proxy conocido.
  - `ADV_DAILY_MESSAGES` (10) y `ADV_DAILY_PLANS` (1) son configuración; `0` es sin límite, para trabajar en local.
  - Los contadores viven en una tabla `usage` en `store.py`, así pasan a Supabase con el resto (D-19).
  - El tope de gasto mensual se pone en la consola de Anthropic (D-18).
- **Descartado:** `slowapi` (pocas versiones en dos años, y guarda los contadores fuera de nuestra base); un límite solo por IP (una oficina o una escuela entera comparte una IP).
- **Se revisa si:** la gente necesita más de una búsqueda por día, o los contadores muestran abuso.

### D-26 · La web: CSS propio, una PWA escrita a mano, Google Maps Embed para el mapa
- **Contexto:** la etapa 5 arma la web instalable a partir del diseño, sobre la API de la etapa 4. Revisado el 17/12/2026: la Maps Embed API es gratis y sin límite de uso y tiene un modo `directions` que acepta place IDs y direcciones; los términos de Google prohíben mostrar contenido de Places sobre un mapa que no sea de Google (3.2.3(e)); `EventSource` no puede mandar un POST; `crypto.randomUUID` solo existe sobre HTTPS.
- **Decisión:**
  - React + Vite como en D-02, con CSS propio y los colores de la marca como variables de CSS. Sin framework de CSS.
  - Dos herramientas: `vitest` (dependencia de desarrollo) para la lógica no visual de la web (el lector del stream del chat, los formatos, la URL del mapa), y `openapi-typescript` (con versión fija vía `npx`, sin instalarlo: necesita TypeScript 5 y la web usa 7) para generar los tipos de la API desde `docs/api/openapi.json`, así la web no puede desalinearse de la API sin que falle la compilación; el CI controla que el archivo generado esté al día.
  - `POST /chat` se lee con `fetch` y un lector de stream. Si la conexión falla antes del primer evento, el cliente reintenta una vez.
  - El identificador de dispositivo (D-24) sale de `crypto.getRandomValues` y vive en `localStorage`, así también funciona sobre HTTP en la red local.
  - La PWA es un `manifest.webmanifest` escrito a mano y un service worker chico que guarda la app, nunca la API. Los íconos son el logo "VA" en SVG.
  - La vista "Mapa" es un Google Maps Embed en modo `directions` por plan, con los `place_id` de sus pasos y las direcciones de la agenda. Necesita su propia clave de navegador, `VITE_GOOGLE_MAPS_EMBED_KEY`, restringida a la Maps Embed API y al sitio; la clave de Places nunca sale del servidor. Los pasos con datos de Google muestran el crédito "Google Maps" (D-22); nunca se muestran reseñas textuales.
  - La conversación se guarda en `localStorage` hasta el fin del día, así al volver a abrir la app se puede retomar; primero pregunta si seguir o empezar de nuevo. El plan guardado con "Vamos con este plan" queda con ella, así no se puede guardar dos veces. Los nombres de lugares de Google quedan en el propio dispositivo del usuario como mucho ese día; el servidor sigue sin guardar nada de Google salvo el `place_id` (D-06). Se revisa cuando haya sesiones reales (cuentas).
  - Durante el desarrollo, Vite pasa `/api` a la API local y se sirve en la red local para el teléfono; CORS queda para el deploy (etapa 8).
- **Descartado:** Tailwind (una dependencia y su configuración para dos o tres pantallas); `vite-plugin-pwa` (una dependencia para dos archivos cortos); Leaflet con OpenStreetMap (los términos de Google prohíben mostrar ahí contenido de Places, y los eventos necesitarían geocodificación); la Maps JavaScript API (paga después de 10.000 cargas por mes, y Embed alcanza).
- **Se revisa si:** la app pasa de unas pocas pantallas, o el mapa necesita ser interactivo más allá de lo que da Embed.

### D-27 · Compartir un plan: como texto con el menú de compartir del teléfono, después como imagen
- **Contexto:** Pablo pidió mandar un plan por WhatsApp o redes. Revisado el 17/12/2026: la Web Share API (`navigator.share`) abre el menú de compartir del teléfono, pero ella y la Clipboard API solo existen sobre HTTPS o en `localhost`; las Google Maps URLs (`https://www.google.com/maps/dir/?api=1…`) abren un recorrido en Google Maps sin clave y sin costo; el contenido de Places mostrado sin un mapa de Google necesita el crédito de Google Maps (D-22).
- **Decisión:**
  - Cada tarjeta de plan y la pantalla de confirmación tienen un botón "Compartir". Arma un mensaje de texto: el título, el día y el momento del día, cada paso (hora, nombre, dónde, costo), el resumen y un link de Google Maps con el recorrido.
  - Usa `navigator.share` cuando el navegador lo tiene. Si no, copia el texto con la Clipboard API. Sin ninguna de las dos (HTTP en la red local), muestra el texto con un botón "Copiar" que usa `document.execCommand('copy')`, obsoleto pero la única copia que funciona ahí; si el navegador lo rechaza, el texto se copia a mano. Cerrar el menú de compartir no hace nada.
  - El contenido de Google Places queda en la app y en el mapa de Google: un paso de Places va al texto solo con su hora, su costo y "Lugar en el link de Google Maps" (ni siquiera la línea del modelo sobre él, escrita con datos de Places), y el link de Maps abre el lugar por su `place_id` (D-06, D-22). Nada va al servidor, y no se agrega ninguna librería.
  - Primero el texto, en su propio PR. Después la imagen, en otro: una tarjeta dibujada con canvas y compartida como archivo. La imagen muestra solo datos de la agenda; los pasos de Places apuntan al link de Maps.
  - Un link que muestre una tarjeta de vista previa al pegarlo necesita el sitio publicado y una página por plan, así que espera a la etapa 8.
- **Descartado:** una librería para compartir (Web Share viene en el navegador); un link `wa.me` (solo WhatsApp).
- **Estado (18/12/2026): oculto hasta que la app esté publicada y tenga login.** Al probar la imagen vimos que las condiciones de Google prohíben sacar contenido de Places del servicio: no se puede volver a compartirlo, copiar nombres o direcciones de negocios, ni crear contenido basado en él (Maps Platform Terms 3.2.3(a) y (c)). Así que un texto o una imagen compartidos no pueden nombrar un lugar de Places, y hasta el título del modelo está escrito con datos de Places. El camino que permiten las condiciones es un link al plan en nuestra app, donde el contenido se muestra dentro del servicio; eso necesita el sitio publicado, planes guardados y login. El botón "Compartir" se saca de las pantallas y un test impide que vuelva. Su mecanismo para compartir y copiar queda (`shareOrCopy`, `copyFromBox` en `web/src/lib/share.ts`, y `ShareButton.tsx`) para entonces; el mensaje en sí hay que rehacerlo, porque el título del modelo puede nombrar un lugar de Places.
- **Se revisa cuando:** la app esté publicada y tenga login.

### D-28 · Memoria de salidas: la pantalla registra, el agente lee, el código lo hace cumplir
- **Contexto:** etapa 6 (D-10). La API de la etapa 4 ya guarda las salidas y sus resultados. Pablo pidió un mapa de cómo fue cada aspecto ("me gustó / neutro / lo odié", sin estrellas) en lugar de la lista "¿Qué pesó más?" del diseño.
- **Decisión:**
  - **Registro:** solo desde la pantalla "¿Cómo les fue?", a través de la API. No hay herramienta `log_outing`, así el modelo nunca escribe en la base (D-18).
  - **Qué se registra:** el resultado general (salió bárbaro / zafó / nos clavamos), después un mapa de 8 aspectos, cada uno "me gustó", "neutro" o "lo odié", cualquiera puede quedar vacío: Espera, Lugar, Comida, Ruido, Precio, Atención, Para los chicos y Clima. Después el gasto real por persona. Los resultados registrados antes con la lista de motivos se migran: cada motivo pasa a "lo odié" en su aspecto.
  - **Lectura:** la herramienta `outing_history` da las salidas registradas del dispositivo, de la más nueva a la más vieja, como mucho 10: día, resultado, aspectos en español, gasto y pasos. Un paso de Places va con su `place_id`, porque de Google no se guarda nada más (D-06); un paso de evento, con su título, lugar y ciudad de nuestra agenda. Los resultados de búsqueda en un lugar que el grupo registró también traen `last_outing` ("nos clavamos: la espera"), así el modelo lo ve donde elige (visto al probarlo con el modelo real).
  - **Se hace cumplir en código** después de la respuesta del modelo, como los otros controles de D-23:
    - un plan con un paso en un lugar cuyo último resultado fue "nos clavamos" queda al menos en riesgo medio, con una señal en contra: "La última vez se clavaron en {lugar}", con los aspectos que odiaron;
    - "salió bárbaro" suma una señal a favor: "La última vez les fue bárbaro en {lugar}";
    - "zafó" suma una señal en contra solo si odiaron algún aspecto: "La última vez en {lugar} no les gustó: {aspectos}";
    - el Clima se registra pero nunca cuenta en contra de un lugar;
    - cuando el registro habla de un lugar del plan, las señales del propio modelo sobre salidas anteriores se descartan de ese plan, así no se dice dos veces;
    - la última visita es la salida cuyo día fue el último; un evento de la agenda sin lugar cuenta como su propio lugar;
    - los límites de llamadas por pedido (D-18) crecen en uno cada uno por la llamada a `outing_history`: 7 llamadas a herramientas y 9 al modelo;
    - los planes se vuelven a ordenar.
  - **Mismo lugar:** un paso de Places por `place_id`; un paso de evento por lugar y ciudad, sin acentos ni mayúsculas, así otro evento en el mismo lugar también cuenta.
  - **Cuándo se ofrece la pantalla:** al abrir la app, si pasó el día de una salida sin resultado, un aviso pregunta "¿Cómo les fue en {plan}?", con "Contar" y "Ahora no" (se oculta hasta el día siguiente).
- **Descartado:** `log_outing` en el chat (el filtro de tema tendría que dejar pasar esos mensajes, y el modelo escribiría en la base); estrellas (Pablo: un sentimiento de tres niveles por aspecto dice dónde dolió); el audio del diseño (necesita transcripción y su propia decisión).
- **Se revisa si:** hace falta registrar resultados desde el chat, o un dispositivo lo comparten varios grupos.

### D-29 · Tests de interacción de la web: Testing Library sobre jsdom
- **Contexto:** los tests de la web generan el HTML de los componentes (`react-dom/server`, D-26), así que prueban lo que muestra una pantalla pero no qué pasa al tocar o escribir. La etapa 6 sumó una pantalla con opciones, manejo con teclado y foco, y una revisión encontró errores que solo se ven interactuando ("+" en esa pantalla, foco perdido). Revisado el 18/12/2026: `@testing-library/react` 16.3 soporta React 19; necesita `@testing-library/dom` 10; `jsdom` 31 corre en el Node 22 que usamos.
- **Decisión:**
  - Tres dependencias de desarrollo: `jsdom` (un navegador dentro de Node), `@testing-library/react` y su requisito `@testing-library/dom`. Los toques y las teclas van por `fireEvent`, que viene con ellas; sin `user-event`.
  - Vitest sigue en el entorno `node`; solo los tests de interacción eligen jsdom, con `// @vitest-environment jsdom` al principio del archivo. Los tests de lógica pura siguen siendo rápidos.
  - Los tests de interacción buscan en la pantalla como lo haría una persona: por rol y nombre ("Guardar", "Espera: Lo odié"), no por clase de CSS.
- **Descartado:** `@testing-library/user-event` (más parecido a un usuario real, pero `fireEvent` alcanza para toques y flechas acá, y es una dependencia más); `happy-dom` (más rápido, pero menos completo que jsdom para foco y ARIA); Playwright u otro navegador real (un navegador de verdad, pero pesado para pocas pantallas; la prueba manual en el teléfono cubre el navegador real).
- **Se revisa si:** los tests necesitan escritura real (IME, selección) o un navegador de verdad.

### D-30 · La evaluación del agente corre el modelo real en un mundo fijo e inventado
- **Contexto:** la etapa 7 mide el agente con el modelo real (D-17) contra las metas de "Cómo validamos". Sus herramientas leen la agenda y Google Places. Los datos reales cambian todos los días, así que las corridas no serían comparables, y los términos de Google y D-06 prohíben guardar respuestas de Places para repetirlas.
- **Decisión:**
  - El modelo real corre por `agent.core.recommend`, el mismo camino que en producción: middleware, herramientas y controles en código.
  - El mundo es fijo e inventado a mano: un "ahora" fijo (jueves 17/12/2026, 15:00, Argentina), una agenda chica inventada (`evals/agent_world/agenda.json`) y lugares inventados (`evals/agent_world/places.json`), servidos al cliente de Places con `httpx.MockTransport` con la forma de Places (New). No se guarda nada de Google, Places no cuesta nada y los datos no cambian entre corridas.
  - 14 casos (`evals/agent_world/cases.json`) con expectativas controladas en código: las métricas del plan, pedidos fuera de tema (D-18) y los dos casos reales vistos en uso ("feria en Paraná" con una feria de Santa Fe; "desde Paraná" mostrado como supuesto).
  - Los controles son funciones puras con tests sin modelo (D-20). El reporte va a `evals/reports/agent-<fecha>.md` y `.json`, con tokens y costo. `--repeat N` corre cada caso N veces, porque las corridas varían.
- **Descartado:** grabar respuestas reales de Places (lo prohíben los términos de Google y D-06); Places y agenda en vivo (cuestan plata en cada corrida y cambian todos los días, así que una baja en el puntaje no se distinguiría de un cambio en los datos); un juez LLM (las metas se pueden controlar en código).
- **Se revisa si:** el mundo inventado se aleja de lo que devuelven los sitios reales y Places; entonces se suma una corrida a mano con datos reales.

### Pendiente de decidir
- ~~Qué modelo usar para el agente y cuál para la extracción.~~ Decidido en D-17.
- Dónde se hace el deploy de la API y de la web (etapa 8). La base está decidida en D-19.

## Cómo validamos

Dos evaluaciones que se corren con un comando y dejan un reporte con fecha en `evals/reports/`. Los umbrales son metas iniciales: si un umbral resulta mal puesto, se cambia con una decisión nueva, no en silencio.

| Qué se mide | Datos | Cómo se verifica | Meta inicial |
|---|---|---|---|
| Extracción: fecha y hora correctas | 51 eventos cargados a mano (30 al principio; páginas de eventos de Santa Fe sumadas con D-23) | Comparación exacta con lo esperado | 90 % o más |
| Extracción: costo bien clasificado (gratis, a la gorra, pago) | Los mismos 51 | Comparación exacta | 85 % o más |
| Extracción: lugar y dirección (D-23) | Eventos etiquetados con su lugar, incluidos los que no tienen | Nombre del lugar contenido en un sentido u otro; calle y número exactamente iguales | 90 % o más |
| Extracción: duplicados entre fuentes | Pares marcados a mano | Cuántos quedan sin unir | Ninguno |
| Agente: respuesta válida | 10 a 15 pedidos | Valida contra el esquema `Recommendation` | 100 % |
| Agente: respeta las restricciones | Los mismos pedidos | Presupuesto, ciudad y fecha del pedido; ningún evento vencido | 100 % |
| Agente: cantidad de pasos | Pedidos que piden algo corto o gratis | Al menos un plan de un solo paso | 100 % |
| Agente: pregunta cuando falta un dato | Pedidos incompletos a propósito | Devuelve una pregunta, no planes | 100 % |
| Agente: usa el historial | Un caso con "nos clavamos" registrado | Ese lugar no vuelve con riesgo bajo | Pasa |

Las pruebas del agente que no dependen del modelo (esquemas, endpoints, consultas a SQLite) corren con el modelo simulado y entran en `uv run pytest`. Las evaluaciones con el modelo real se corren aparte porque cuestan plata.

Además de los números, Pablo usa la app en salidas reales y registra cómo le fue. Esas salidas se suman como casos nuevos de evaluación.

## Riesgos y preguntas abiertas

| Riesgo | Qué pasa | Qué hacemos |
|---|---|---|
| Una agenda no permite rastreo o no tiene datos estructurados | Queda una sola ciudad con eventos | Buscar otra fuente de esa ciudad antes de escribir código; si no hay, decidirlo con una decisión nueva |
| Las agendas cambian el HTML | La ingesta devuelve cero eventos sin avisar | Alerta por fuente con cero eventos (D-08) |
| Pocas reseñas por lugar (máximo 5 en Places) | El riesgo de clavarse se apoya en poco | Mostrar de dónde sale cada señal y bajar la confianza cuando hay poca evidencia |
| Costo del modelo en las evaluaciones | Correrlas seguido sale caro | Modelo simulado en pytest; evaluaciones reales a mano |
| Ask Maps de Google llega a Argentina | Lo de leer reseñas deja de ser diferencial | No afecta el objetivo de mostrar habilidades; lo propio sigue siendo eventos locales e historial |

Preguntas abiertas:
- ¿La diferencia de precio entre comer en Paraná y en Santa Fe sigue existiendo? Es un dato de 2019. Hasta verificarlo, el agente no lo afirma.
- ~~¿Qué dos agendas se usan?~~ Decidido en D-14.
