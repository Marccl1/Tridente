# TRIDENTE · Guía del sistema

> Productora automatizada de Reels con las 3 mejores props individuales de fútbol de cada jornada.
> Funciona en la nube, se gestiona desde el móvil y nunca inventa datos.

---

## 0. Qué está hecho y qué falta

| Componente | Estado |
|---|---|
| Motor estadístico (Gamma-Poisson, 9 mercados, factores rival/campo/competición/árbitro, selección con diversidad) | ✅ Implementado y probado con datos ficticios |
| Validador anti-invención del guion (cifras en número y en letra, frases prohibidas, longitud, ganchos repetidos) | ✅ Implementado y probado |
| Guion por plantilla (sin IA) | ✅ Implementado y probado |
| Plantilla de vídeo Remotion + portada | ✅ Renderizada: 1080×1920, H.264 + AAC, 53,4 s (vídeo demo) |
| Comprobación automática de formato Reels (resolución, códecs, 50-60 s) | ✅ Implementado y probado |
| Descripción + 5 hashtags + aviso +18 | ✅ Implementado y probado |
| Panel móvil (PWA) | ✅ Probado en modo demo |
| Pruebas automáticas | ✅ 15/15 superadas |
| Cliente API-Football (partidos, historial, estadísticas individuales, alineaciones, lesiones, cuotas) | ⚠️ Escrito según la documentación oficial; **requiere tu clave** para probarse con datos reales |
| ElevenLabs (voz con tiempos por palabra, música, efectos) | ⚠️ Escrito según la API oficial; **requiere clave y Voice ID** |
| Guion con IA (Claude u OpenAI) | ⚠️ Requiere clave (sin ella usa la plantilla) |
| Supabase (BD, almacenamiento, login), Edge Function, GitHub Actions, Telegram | ⚠️ Requieren crear las cuentas y pegar las claves (pasos abajo) |
| Cuotas automáticas de props | ⚠️ Parcial: entrada manual verificada (MVP) · TheStatsAPI (profesional, Bet365) · API-Football (si publica el mercado) |
| Publicación automática en Instagram | 🔒 Preparada y desactivada (requiere app de Meta y permisos) |

El vídeo de ejemplo usa **equipos y jugadores inventados** y **audio silencioso** (sin clave de ElevenLabs no hay voz). Lleva la marca «DEMO · NO PUBLICAR».

---

## 1. Arquitectura

```
                ┌──────────── GitHub Actions (gratis/barato) ────────────┐
 cron 30 min →  │ Planificador → ¿toca generar / verificar / liquidar?    │
                │ Pipeline (Python + Node):                               │
                │  API-Football → motor estadístico → validación          │
                │  → guion (Claude/OpenAI o plantilla) → ElevenLabs       │
                │  → Remotion (render) → descripción/hashtags             │
                └───────┬───────────────────────────────┬────────────────┘
                        │ guarda                         │ avisa
                ┌───────▼────────┐                ┌──────▼──────┐
                │ Supabase       │                │ Telegram    │  ← vídeo + texto
                │ BD + Storage   │                └─────────────┘
                │ + Auth + RLS   │
                └───────▲────────┘
                        │ lee/edita            Edge Function "dispatch"
                ┌───────┴────────┐  regenerar → (token GitHub oculto) → Pipeline
                │ Panel móvil    │
                │ (PWA estática) │
                └────────────────┘
```

Todo es código propio en un único repositorio: sin n8n, Make ni editores de vídeo de pago.

---

## 2. Herramientas elegidas (y descartadas)

| Necesidad | Elegida | Por qué | Descartadas |
|---|---|---|---|
| Orquestación y cron | **GitHub Actions** | Gratis en repos públicos; cuota gratuita en privados; logs, reintentos y secretos incluidos | n8n/Make (otra suscripción y lógica fuera del código), Google Cloud (más configuración) |
| Base de datos, archivos, login | **Supabase Free** | Postgres + Storage + Auth + tiempo real gratis | Google Drive (sin BD ni permisos finos) |
| Estadísticas | **API-Football** | Estadísticas individuales por partido (remates, a puerta, faltas cometidas/recibidas, entradas, paradas, tarjetas), alineaciones, lesiones, árbitro, cuotas | Sportmonks (más caro para lo mismo) |
| Cuotas de props | **Manual verificada** (MVP) → **TheStatsAPI** (profesional) | TheStatsAPI devuelve props de Bet365 con línea por jugador | The Odds API (props casi solo deportes de EE. UU.) |
| Guion | **Claude o OpenAI** (uno) + plantilla | El LLM solo redacta; los datos los pone el código | — |
| Voz, música, efectos | **ElevenLabs** | Voz natural con tiempos por palabra; música y efectos con uso comercial en planes de pago | — |
| Vídeo | **Remotion** (React) | Motion graphics de verdad, gratis para particulares y equipos de hasta 3 personas | Creatomate/Shotstack (coste por render) |
| Avisos | **Telegram** | Gratis; recibes el vídeo listo para guardar y publicar | — |
| Panel | **PWA estática** en Cloudflare Pages / Netlify / Vercel | Gratis, se instala como app | — |

---

## 3. Coste mensual estimado (30 vídeos)

Precios consultados en noviembre de 2026; revísalos antes de contratar.

### Alternativa económica (recomendada para empezar): ≈ 27–47 $/mes

| Servicio | Plan | Coste |
|---|---|---|
| API-Football | Pro (7.500 peticiones/día) | 19 $ |
| ElevenLabs | Starter (30k créditos, licencia comercial) **o** Creator (121k) | 6 $ / 22 $ |
| Claude u OpenAI | pago por uso (~1 llamada/día) | 1–3 $ |
| GitHub Actions | repo privado: ~1.200 min/mes dentro de la cuota gratuita · repo público: gratis | 0 $ |
| Supabase | Free (500 MB BD, 1 GB archivos) | 0 $ |
| Telegram, Cloudflare Pages | — | 0 $ |
| Cuotas | entrada manual en el panel (30 s/día) | 0 $ |

Un guion de 50-60 s son ~900 caracteres → 30 vídeos ≈ 27.000 créditos. Con Starter vas justo y casi sin regeneraciones; **Creator** da margen (y la música).

### Alternativa profesional: ≈ 130–210 $/mes

API-Football Ultra (29 $) · TheStatsAPI con cuotas de props de Bet365 (desde 50 $) · ElevenLabs Creator/Pro (22–99 $) · Supabase Pro sin pausas y con copias diarias (25 $) · LLM (3 $). Opcional: banco de imágenes con licencia editorial para fotos de jugadores (precio según agencia).

El panel muestra el gasto variable del mes y, al superar el presupuesto, el guion pasa a plantilla y te avisa.

---

## 4. APIs y claves necesarias

| Secreto (GitHub) | De dónde sale |
|---|---|
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | Supabase → Project Settings → API |
| `API_FOOTBALL_KEY` | dashboard.api-football.com |
| `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` | elevenlabs.io → API Keys / Voices |
| `ANTHROPIC_API_KEY` **o** `OPENAI_API_KEY` | console.anthropic.com / platform.openai.com |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | @BotFather en Telegram |
| `THESTATSAPI_KEY` (opcional) | thestatsapi.com |
| Variable `DASHBOARD_URL` | la URL de tu panel |

En la Edge Function (Supabase → Edge Functions → Secrets): `GH_TOKEN` (token *fine-grained* de GitHub solo para este repo, permiso **Actions: Read and write**) y `GH_REPO` (`tuusuario/tridente`).

---

## 5. Estructura de carpetas

```
pipeline/  config · db · http · log · notify · competitions · sources · steps · run · scheduler · publish_instagram
  providers/ api_football.py · odds.py
  model/     stats.py · markets.py · engine.py
  content/   script.py · llm.py · tts.py · captions.py · timeline.py
video/     render.mjs · src/{Root, Reel, Cover, theme, types, fonts}.tsx · components/ · scenes/
dashboard/ index.html · app.js · styles.css · config.js · sw.js · manifest
supabase/  migrations/001_init.sql · functions/dispatch/index.ts
.github/workflows/ scheduler.yml · pipeline.yml · assets.yml
assets/    music/ · sfx/ · pronunciations.json · licensed/
tests/     test_pipeline.py
```

---

## 6. Flujo diario (hora de Madrid)

1. **Cada 30 min** (≈7:00–23:30) el planificador comprueba si la automatización está activa y si ya hay vídeo hoy.
2. **Hora de generación** = la que elijas (10:00 por defecto), adelantada si el primer partido relevante empieza antes (por defecto, 3 h antes). Si no hay partidos de las competiciones priorizadas, no se genera nada y te avisa.
3. **Pipeline:** partidos del día → historial de los últimos 20 partidos de cada equipo (cacheado) → lesiones/sanciones y alineaciones si existen → cuotas disponibles → evaluación de todos los jugadores × mercados × líneas → selección → guion validado → voz → render → comprobación del formato → descripción → Supabase → Telegram.
4. **Si hay menos selecciones de calidad que el mínimo** (2 por defecto), no se fuerza: no hay vídeo y te avisa.
5. **Alineaciones:** las selecciones sin alineación oficial se marcan «si es titular». Entre 65 y 5 min antes del partido se vuelven a comprobar y recibes ✅ o ⚠️ (si alguno no es titular, sustitúyelo desde el panel y regenera).
6. **A las 9:00** se liquidan los resultados de días anteriores y se limpian vídeos antiguos.
7. **Errores:** reintentos automáticos en cada llamada HTTP, segundo intento de render, estado «Error» con el mensaje en el panel, aviso a Telegram y máximo 2 fallos por día antes de pedir revisión manual.

---

## 7. Configuración paso a paso

Casi todo se puede hacer desde el navegador del móvil. Solo la primera subida del código es más cómoda desde un ordenador, o te la puedo hacer yo si creas un repositorio vacío.

1. **GitHub.** Crea una cuenta y un repositorio vacío llamado `tridente` (privado o público: las claves van en Secrets y nunca en el código). Sube el contenido de la carpeta del proyecto.
2. **Supabase.** Crea un proyecto (región Frankfurt o París). SQL Editor → pega `supabase/migrations/001_init.sql` → Run. Después ejecuta `insert into admins (email) values ('tu@email.com');`. En Authentication → URL Configuration, pon la URL de tu panel como *Site URL*.
3. **API-Football.** Regístrate, contrata Pro y copia la clave. (El plan gratuito sirve para hacer pruebas, pero puede no incluir la temporada actual.)
4. **ElevenLabs.** Contrata Starter o Creator. Elige la voz:
   - *Opción A (recomendada):* clona tu propia voz (Instant Voice Clone, 1-2 min de audio limpio hablando como en tus vídeos). Te da una identidad única y no suena a «voz de IA genérica».
   - *Opción B:* Voice Library → filtra Spanish · Spain · Male · estilo *social media/narration* → añádela a «My voices».
   Copia el **Voice ID** y crea una API key con permisos de Text to Speech, Music y Sound Effects.
5. **IA para el guion.** Crea una clave de Anthropic u OpenAI y elige el proveedor en el panel (Ajustes → Guion).
6. **Telegram.** En @BotFather, `/newbot` → copia el token. Escribe cualquier cosa a tu bot y abre `https://api.telegram.org/bot<TOKEN>/getUpdates` para ver tu `chat.id`.
7. **GitHub Secrets.** En el repositorio: Settings → Secrets and variables → Actions. Añade los secretos de la sección 4 y la variable `DASHBOARD_URL`.
8. **Edge Function.** En Supabase: Edge Functions → Deploy new function → nombre `dispatch` → pega `supabase/functions/dispatch/index.ts` → Deploy. Añade los secretos `GH_TOKEN` y `GH_REPO`.
9. **Panel.** En GitHub edita `dashboard/config.js` con tu `SUPABASE_URL` y la *anon key*. Después, en Cloudflare Pages (o Netlify/Vercel): conecta el repositorio, carpeta raíz `dashboard`, sin comando de build. Abre la URL en el móvil → «Añadir a pantalla de inicio».
10. **Música y efectos.** GitHub → Actions → «Recursos de audio» → Run workflow (una sola vez). Si prefieres tu propia música con licencia, sube los MP3 a `assets/music/`.
11. **Primera prueba.** Actions → «Pipeline» → Run workflow (paso `all`). En 8-12 minutos tendrás el Reel en Telegram y en el panel.
12. **Instagram.** Usa una cuenta profesional (Creador). En la configuración de la cuenta, fija una **edad mínima de 18 años**. Pon en la biografía «+18 · Análisis estadístico · Juega con responsabilidad» y no enlaces a casas de apuestas.

---

## 8. Uso diario desde el móvil (≈3 minutos)

1. Te llega a Telegram: el vídeo, las selecciones y la descripción.
2. Abre el panel → **Hoy**: mira el vídeo y repasa las selecciones (probabilidad, cuota justa, racha y motivos).
3. Opcional: **Cuota verificada** (mira la cuota en tu casa y escríbela: el panel te dice si tiene valor), **Cambiar selección** (eliges entre los candidatos del análisis) o **edita el guion** → se regeneran la voz y el vídeo.
4. **Descargar Reel** → **Copiar descripción** → publica en Instagram con la portada.
5. Pulsa **Marcar como publicado**. Las selecciones quedan bloqueadas en el historial (no se pueden editar ni borrar).
6. Unos días después, en **Historial**, apunta las métricas del Reel (visualizaciones, tiempo medio, etc.).

---

## 9. Motor estadístico (resumen)

- **Datos por jugador:** últimos 20 partidos (todas las competiciones) con sus minutos, ponderados por recencia (vida media de 8 partidos).
- **Modelo:** tasa por 90' con prior bayesiano centrado en la media de su posición. La predicción es una binomial negativa, que tiene en cuenta el tamaño de la muestra y la variabilidad propia del fútbol.
- **Ajustes** (contraídos hacia 1 según su muestra): rival (lo que concede/genera frente a la media de los equipos analizados), local/visitante del propio jugador, competición y árbitro (tarjetas y faltas).
- **Minutos esperados:** media de sus titularidades. Si no hay alineación oficial, se exige haber sido titular en ≥3 de los últimos 5 partidos y la selección queda como condicional.
- **Cada línea** (0,5 / 1,5 / 2,5…) se evalúa con: P(acierto), cuota justa = 1/P, % de cumplimiento en los últimos 5/10/20 (con intervalo de confianza), EV si hay cuota y confianza 0-100 (muestra × acuerdo modelo/histórico × certeza de titularidad).
- **Selección:** primero las que tienen cuota verificada y EV ≥ 3 %. Después, sin cuota, las de probabilidad entre 60 % y 82 %, escogiendo la línea más alta dentro de esa banda. Máximo 1 por partido, 1 por jugador y 2 por mercado; confianza mínima de 45.
- **Presentación:** la más sólida va al final del vídeo (retención).

Todo el análisis (hasta 60 candidatos con sus datos) se guarda y se consulta en **Análisis**.

---

## 10. ElevenLabs: configuración de la voz

- Endpoint `text-to-speech/{voice}/with-timestamps` → audio + tiempos por carácter → subtítulos y escenas sincronizados al fotograma.
- Ajustes iniciales: modelo `eleven_multilingual_v2`, estabilidad 0,38 (entonación variable), similitud 0,80, style 0,32 (expresivo sin exagerar), velocidad 1,06 (ritmo de Reel) y speaker boost activado. Si la voz suena plana, baja la estabilidad a 0,30-0,35; si se desvía o exagera, súbela a 0,45. Puedes probar `eleven_v3` u otros modelos desde Ajustes.
- La voz recibe una versión «hablada» del texto: «1,5» → «uno coma cinco», «78%» → «setenta y ocho por ciento», «21:00» → «las nueve». Los nombres difíciles se adaptan con el diccionario de pronunciación (editable en Ajustes). Los subtítulos mantienen el texto original.
- Control de duración: si la voz pasa de 58,2 s, se regenera más rápida (hasta 1,2). Si aun así no cabe, falla con aviso para acortar el guion.

---

## 11. Identidad visual y plantilla

- **Marca:** TRIDENTE (puedes cambiar el nombre y el usuario en Ajustes). Logotipo de tres barras ascendentes rematadas en punta: tridente y gráfico de datos a la vez.
- **Paleta:** fondo tinta #07090F, paneles #10141E, líneas #232B3D, blanco #F2F4F8, gris #8590A6. Acento rotatorio por vídeo: lima #C6FF3D, cian #3DF5FF o ámbar #FFB23D.
- **Tipografía:** Archivo (variable, extracondensada 900 para titulares) + JetBrains Mono para cifras y etiquetas. Ambas con licencia libre OFL.
- **Estructura:** gancho con tipografía cinética y un «3» gigante → presentación con fecha, competiciones y contadores → por cada selección: tarjeta de jugador + franja de la selección + paneles rotativos (racha de 10 partidos con línea, comparativa por 90' frente a posición y rival, anillo de probabilidad con cuota justa) → resumen con llamada a la acción y aviso +18.
- **Elementos fijos:** barra de progreso por selección, chip +18, cortinillas diagonales, subtítulos palabra a palabra con la palabra activa resaltada, respetando la zona segura de Instagram.
- **Variedad:** cada vídeo cambia el acento, el patrón de fondo (rejilla, diagonales o puntos), la posición del brillo y la música.
- **Portada:** «3 PROPS CON DATOS» + apellidos, dentro del recorte 4:5 de la cuadrícula del perfil.
- **Fotos y escudos:** por defecto **no** se usan, por derechos de imagen y marcas. Se usan iniciales, dorsal y color del equipo. Si consigues imágenes con licencia, el campo `photo_url` de cada selección ya está preparado.

Para editar la plantilla visualmente: `cd video && npm run studio`.

---

## 12. Seguimiento de resultados

- Tabla `picks`: fecha, partido, jugador, mercado, línea, cuota de referencia y su fuente, probabilidad, cuota justa, EV, titularidad, resultado real, acierto y liquidación automática (si no juega, se anula).
- Un *trigger* de la base de datos **impide modificar o borrar** selecciones publicadas.
- Vistas: `v_pick_performance` (acierto, ROI y unidades con stake 1), `v_market_performance` (por mercado, con probabilidad media frente a acierto real para calibrar), `v_hook_performance` (gancho frente a visualizaciones y retención) y `v_monthly_costs`.
- **Mejora progresiva:** cada mes compara la probabilidad media con el acierto real por mercado. Si un mercado acierta menos de lo que predice, sube su banda mínima o desactívalo en Ajustes. Repite los estilos de gancho con mejor retención.

---

## 13. Mantenimiento

- **Semanal:** revisa en Historial el acierto por mercado y los ganchos.
- **Mensual:** gasto (Ajustes), créditos de ElevenLabs y precios de las APIs.
- **Si falla algo:** el panel → Registro muestra el error y la ejecución de GitHub. Las causas típicas son una clave caducada, créditos agotados o un cambio en una API.
- **Supabase Free** pausa los proyectos tras 7 días sin actividad. El planificador lo usa a diario, pero si pausas la automatización una semana, reactívalo desde supabase.com.
- **Actualizar dependencias** cada 2-3 meses: `cd video && npm update` y prueba con `TRIDENTE_DEMO=1`.
- **Al empezar la temporada:** revisa las IDs de competiciones en `pipeline/competitions.py` y las medias por posición en `model/markets.py`.

---

## 14. Normativa y políticas (información, no asesoramiento jurídico)

- **España:** el RD 958/2020 regula las comunicaciones comerciales de los operadores de juego. El Tribunal Supremo anuló varios artículos en abril de 2024, y en mayo de 2026 Consumo abrió la reforma de la Ley del Juego para limitar a influencers y la publicidad orgánica. **El riesgo regulatorio va en aumento: consulta a un abogado especializado** antes de monetizar o de firmar cualquier acuerdo con un operador.
- **Cómo lo protege el sistema:** contenido informativo sin acuerdos comerciales; bloqueo automático de marcas de casas de apuestas, bonos, códigos y promesas de ganancia; la cuota se muestra como «cuota de referencia» sin marca; aviso +18 y jugarbien.es en el vídeo y en la descripción; publicación de **todos** los resultados, también los fallos.
- **Instagram:** máximo 5 hashtags por publicación; la publicidad de juego requiere autorización de Meta; si algún día haces contenido de marca, aplica las normas de contenido de marca y las restricciones de edad.
- **Derechos:** sin fotos ni escudos sin licencia; la música es de ElevenLabs (uso comercial según tu plan) o tuya con licencia; la voz es tu clon o una voz de la biblioteca con licencia comercial.

---

## 15. Limitaciones conocidas y siguientes pasos

1. Con tu clave de API-Football, valida el primer día que los campos de estadísticas individuales llegan completos (el código cae a `/fixtures/players` si faltan).
2. Las cuotas automáticas de props dependen del proveedor. En el MVP, la cuota verificada a mano es la fuente fiable.
3. Las «tendencias» de hashtags no se pueden consultar con ninguna API oficial de Instagram: se usa una selección fija y razonada.
4. La retención real solo se puede leer desde Instagram (a mano en el panel, o vía Insights cuando actives la API).
5. Siguientes mejoras: tarjetas de jugador con fotos con licencia, calibración automática por mercado, publicación automática y recogida de métricas cuando Meta apruebe la app.
