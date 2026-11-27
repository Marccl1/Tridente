# TRIDENTE · Productora automatizada de Reels de props de fútbol

Cada día, sin ordenador encendido: analiza la jornada → elige las 3 mejores props
individuales con un modelo estadístico verificable → escribe el guion → narra con
ElevenLabs → renderiza un Reel 1080×1920 con motion graphics → genera descripción y
hashtags → lo guarda en la nube → te lo manda a Telegram. Tú lo apruebas y publicas
desde el móvil.

## Puesta en marcha en modo gratuito (sin Supabase)

1. **Secrets** (Settings → Secrets and variables → Actions → *New repository secret*):
   `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `API_FOOTBALL_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
2. **Probar ya:** Actions → *Pipeline* → *Run workflow* (paso `all`). En ~10 min llega el Reel a Telegram.
3. **Automático:** el *Planificador* genera cada día a la hora de `settings.json` (10:00 por defecto,
   antes si el primer partido es temprano). Para pausar: `"paused": true` en `settings.json`.

Sin `SUPABASE_SERVICE_ROLE_KEY` el sistema funciona en modo mínimo: vídeo + descripción por Telegram,
sin panel ni historial. Al añadir Supabase se activan el panel, el historial y la verificación de
alineaciones.

**Guía completa (arquitectura, costes, configuración paso a paso, mantenimiento,
normativa):** [`docs/GUIA.md`](docs/GUIA.md)

```
pipeline/            Python: datos, modelo, guion, voz, vídeo, notificaciones
  providers/         API-Football (con caché) y cuotas (manual / TheStatsAPI / API-Football)
  model/             Motor Gamma-Poisson, mercados, selección
  content/           Guion + validador anti-invención, ElevenLabs, captions, timeline
  steps.py           Pasos del pipeline (idempotentes, regenerables desde el panel)
  scheduler.py       Decide cada 30 min qué toca (Europe/Madrid)
video/               Plantilla Remotion (React): Reel + portada
dashboard/           Panel móvil (PWA estática, sin build)
supabase/            Esquema SQL (+RLS, vistas de seguimiento) y Edge Function "dispatch"
.github/workflows/   Planificador, Pipeline y Recursos de audio
assets/              Música/efectos, pronunciaciones, imágenes con licencia
tests/               Pruebas automáticas (sin red)
```

## Prueba local en 2 minutos (sin claves, datos ficticios)

```bash
pip install -r requirements.txt
cd video && npm ci && cd ..
TRIDENTE_DEMO=1 pytest -q                          # 15 pruebas
TRIDENTE_DEMO=1 python -m pipeline.run --step all  # genera un Reel DEMO en .work/
```

## Comandos útiles

```bash
python -m pipeline.run --step all [--date YYYY-MM-DD]
python -m pipeline.run --step voice  --run-id <id>   # voz + vídeo + descripción
python -m pipeline.run --step render --run-id <id>   # solo vídeo (+ descripción)
python -m pipeline.run --step verify --run-id <id> --final
python -m pipeline.run --step settle                 # liquidar resultados
cd video && npm run studio                           # editar la plantilla visualmente
```
