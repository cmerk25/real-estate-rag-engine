# AI Janitor Service — Documentación Técnica

> Servicio de post-procesamiento que usa Gemini Flash para validar, corregir y enriquecer datos de propiedades scraped.

---

## Resumen

El **AI Janitor** lee propiedades con `data_status='raw'` de la base de datos, las envía a Gemini Flash para validación/corrección, y actualiza los campos corregidos marcándolas como `data_status='ready'`.

### ¿Qué corrige/valida?

| Campo | Acción |
|-------|--------|
| `bedrooms` | Extrae del título/descripción si falta |
| `bathrooms` | Extrae del título/descripción si falta |
| `construction_size` | Valida m², corrige si está incorrecto |
| `lot_size` | Extrae si está en la descripción |
| `parking_spots` | Extrae si menciona parqueo/garaje |
| `price` / `price_currency` | Valida, detecta USD vs DOP |
| `listing_type` | Clasifica como SALE o RENT |
| `property_type` | Mapea a APARTMENT, HOUSE, VILLA, etc. |
| `description` | Limpia HTML, emojis, texto repetido |
| `features_json` | Extrae array de características útiles |
| `ai_enrichment_json` | Guarda la respuesta completa del AI |
| `data_quality` | Califica como good/partial/poor |

---

## Arquitectura

```
┌─────────────┐     ┌──────────────┐     ┌──────────────┐
│  Scrapers   │────▶│  PostgreSQL   │────▶│  AI Janitor  │
│ (data_status│     │ data_status=  │     │  Gemini Flash│
│   = 'raw')  │     │    'raw'      │     │  14 RPM free │
└─────────────┘     └──────────────┘     └──────┬───────┘
                                                 │
                                    ┌────────────▼────────────┐
                                    │  data_status = 'ready'  │
                                    │  ai_enrichment_json set  │
                                    │  fields corrected        │
                                    └─────────────────────────┘
```

### Flujo de datos

1. Los scrapers guardan propiedades con `data_status='raw'`
2. El Janitor las busca con `WHERE data_status = 'raw' AND status = 'available'`
3. Marca cada una como `'cleaning'` durante el procesamiento
4. Envía título + descripción + datos existentes a Gemini
5. Aplica las correcciones del AI a la base de datos
6. Marca como `'ready'` (o `'error'` si falla)

---

## Archivos

| Archivo | Propósito |
|---------|-----------|
| `services/janitor/data_validator.py` | Lógica principal: prompt, AI call, apply corrections |
| `services/janitor/pipeline.py` | Pipeline original (location standardization) |
| `services/janitor/location_standardizer.py` | Diccionario de locations DR |
| `services/enrichment.py` | Enrichment de features (has_pool, view_type, etc.) |
| `run_janitor.py` | Entry point CLI |

---

## Uso

### Procesar propiedades pendientes (raw)

```bash
# Procesar hasta 500 propiedades (free tier, ~14 RPM)
python run_janitor.py

# Limitar a 50 propiedades
python run_janitor.py --limit 50

# Solo de una fuente específica
python run_janitor.py --source supercasas
```

### Re-procesar propiedades ya procesadas

```bash
python run_janitor.py --force --limit 100
```

### Con tier pagado (más rápido)

```bash
python run_janitor.py --rpm 60 --limit 1000
```

### Velocidades estimadas

| Tier | RPM | Propiedades/hora | 4,197 raw props |
|------|-----|------------------|-----------------|
| Free | 14 | ~840 | ~5 horas |
| Paid | 60 | ~3,600 | ~70 minutos |

---

## Procesamiento de Propiedades Nuevas (Diario)

Las propiedades nuevas que llegan de los scrapers **automáticamente** tienen `data_status='raw'`. Para procesarlas hay dos opciones:

### Opción A: Cron Job (Recomendado)

Crear un cron job que corra el janitor cada X horas:

```bash
# Cada 6 horas, procesar hasta 500 nuevas propiedades
# Agregar al crontab: crontab -e
0 */6 * * * cd /path/to/RealEstateScraper && python run_janitor.py --limit 500 >> logs/janitor.log 2>&1
```

### Opción B: Post-scrape hook

Llamar al janitor después de cada scrape. En el scraper script:

```python
from services.janitor.data_validator import run_validator

# Después de scraping
run_validator(limit=100, rpm_limit=14, source_filter="supercasas")
```

### Opción C: Task Scheduler (Windows)

```powershell
# Crear tarea programada en Windows
schtasks /create /sc HOURLY /mo 6 /tn "AIJanitor" /tr "python C:\path\to\run_janitor.py --limit 500"
```

---

## Base de Datos — Campos Relevantes

### Tabla `properties`

```sql
-- Status del pipeline
data_status       VARCHAR(20)  -- 'raw' | 'cleaning' | 'ready' | 'error'
ai_enrichment_json TEXT        -- Respuesta completa del AI (JSON)
last_cleaned_at   TIMESTAMP    -- Última vez que el Janitor procesó
cleaning_error    TEXT          -- Error si falló

-- Enums (PostgreSQL)
listing_type      listingtype  -- SALE | RENT
property_type     propertytype -- APARTMENT | HOUSE | VILLA | PENTHOUSE | LAND | COMMERCIAL | OFFICE | OTHER
```

### Mapeo de enums (AI output → DB)

```python
# listing_type
{'sale': 'SALE', 'rent': 'RENT'}

# property_type
{
    'apartamento': 'APARTMENT', 'casa': 'HOUSE',
    'villa': 'VILLA', 'penthouse': 'PENTHOUSE',
    'terreno': 'LAND', 'comercial': 'COMMERCIAL',
    'oficina': 'OFFICE', 'otro': 'OTHER',
}
```

---

## Prompt del AI

El prompt está en español (el contenido es de RD) y pide al modelo:
1. Extraer valores correctos del título y descripción
2. Corregir campos incorrectos
3. Llenar campos vacíos si la info está en la descripción
4. Limpiar la descripción (quitar HTML, emojis, datos del agente)
5. Extraer features como array de strings
6. Calificar la calidad general de los datos

**Modelo:** `gemini-2.0-flash` (fast, cheap, good enough)
**Temperature:** 0 (determinístico)
**Max tokens output:** 600

---

## API Key

```bash
# En .env
GEMINI_API_KEY=AIzaSy...

# Google AI Studio (free tier):
# https://aistudio.google.com/apikey
# Límite: 15 RPM, 1M tokens/día

# Google Cloud (paid):
# https://console.cloud.google.com/billing
# Sin límite práctico para este volumen
```

---

## Costos

| Concepto | Valor |
|----------|-------|
| Input tokens/prop | ~700 |
| Output tokens/prop | ~200 |
| Costo por propiedad | ~$0.0001 |
| 4,197 props existentes | ~$0.42 |
| 100 nuevas/día | ~$0.01/día |
| **Free tier** | **$0.00** |

---

## Monitoreo

### Ver estado actual

```sql
SELECT data_status, COUNT(*) 
FROM properties 
GROUP BY data_status;
```

### Ver propiedades con errores

```sql
SELECT id, title, cleaning_error 
FROM properties 
WHERE data_status = 'error' 
LIMIT 20;
```

### Re-intentar errores

```sql
UPDATE properties SET data_status = 'raw', cleaning_error = NULL 
WHERE data_status = 'error';
```

Luego correr `python run_janitor.py` de nuevo.

---

## Troubleshooting

| Problema | Solución |
|----------|----------|
| `GEMINI_API_KEY not configured` | Verificar `.env` tiene la key |
| `429 Rate Limit` | Bajar `--rpm` a 10 o menos |
| `enum cast error` | Los valores deben ser UPPERCASE (SALE, APARTMENT) |
| `JSON parse error` | El modelo devolvió markdown, el parser lo maneja |
| Propiedad atascada en `cleaning` | Reset: `UPDATE properties SET data_status = 'raw' WHERE data_status = 'cleaning'` |

---

## Para el Agente Futuro

### Si necesitas modificar el prompt
Editar `VALIDATION_PROMPT` en `services/janitor/data_validator.py` (línea ~41)

### Si necesitas agregar campos nuevos
1. Agregar al prompt en `VALIDATION_PROMPT`
2. Agregar la lógica de escritura en `apply_corrections()`
3. Si es enum, agregar el CAST y mapeo correspondiente

### Si necesitas integrar con el enrichment de features existente
`services/enrichment.py` ya extrae features como `has_pool`, `view_type`, `security_level`, etc. Esto es **complementario** al data_validator — el enrichment agrega metadata de lifestyle, el validator corrige datos core.

### Pipeline completo recomendado
```
1. Scraper → data_status='raw'
2. AI Validator (run_janitor.py) → corrige campos core → data_status='ready'
3. AI Enrichment (run_ai_enrichment.py) → agrega lifestyle features → features_extracted
```
