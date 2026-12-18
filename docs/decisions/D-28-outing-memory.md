# D-28 · Outing memory: the screen logs, the agent reads, code enforces

**Status:** accepted · 2026-12-18

- **Context:** stage 6 (D-10). The API from stage 4 already saves outings and their results. Pablo asked for a map of how each aspect went ("me gustó / neutro / lo odié", not stars) in place of the design's "¿Qué pesó más?" list.
- **Decision:**
  - **Logging:** only from the "¿Cómo les fue?" screen, through the API. There is no `log_outing` tool, so the model never writes to the database (D-18).
  - **What is logged:** the overall result (salió bárbaro / zafó / nos clavamos), then a map of 8 aspects, each "me gustó", "neutro" or "lo odié", any of them blank: Espera, Lugar, Comida, Ruido, Precio, Atención, Para los chicos and Clima. Then the actual spend per person. Results logged earlier with the reasons list are migrated: each reason becomes "lo odié" in its aspect.
  - **Reading:** the `outing_history` tool gives the device's logged outings, newest first, at most 10: day, result, aspects in Spanish, spend and steps. A Places step goes as its `place_id`, since nothing else from Google is stored (D-06); an event step as its title, venue and city from our agenda. Search results at a venue the group logged also carry `last_outing` ("nos clavamos: la espera"), so the model sees it where it chooses (found running it with the real model).
  - **Enforced in code** after the model's answer, like the other checks in D-23:
    - a plan with a step at a venue whose latest result was "nos clavamos" gets at least medium risk, and a signal against: "La última vez se clavaron en {lugar}", with the aspects they hated;
    - "salió bárbaro" adds a signal for: "La última vez les fue bárbaro en {lugar}";
    - "zafó" adds a signal against only if they hated some aspect: "La última vez en {lugar} no les gustó: {aspectos}";
    - Clima is logged but never counted against a venue;
    - once the log speaks for a venue of the plan, the model's own signals about earlier outings are dropped from that plan, so it isn't said twice;
    - the latest visit is the outing whose day came last; an agenda event with no venue counts as its own venue;
    - the per-request call limits (D-18) grow by one each for the `outing_history` call: 7 tool calls and 9 model calls;
    - the plans are ranked again.
  - **Same venue:** a Places step by `place_id`; an event step by venue and city, without accents or case, so another event at the same venue counts.
  - **When the screen is offered:** on opening the app, if an outing's day has passed with no result, a banner asks "¿Cómo les fue en {plan}?", with "Contar" and "Ahora no" (hidden until the next day).
- **Discarded:** `log_outing` in the chat (the topic gate would have to let those messages in, and the model would write to the database); stars (Pablo: a three-level feeling per aspect says where it hurt); the voice note in the design (needs transcription and its own decision).
- **Revisit if:** results logged in the chat are needed, or one device is shared by several groups.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-28.
