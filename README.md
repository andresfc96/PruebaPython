# LogisFlow AI Assistant

Servicio en Python que lee correos de Gmail, extrae información estructurada con Google Gemini y persiste los registros en PostgreSQL.

## Características

- Integración con Gmail API (OAuth 2.0)
- Extracción estructurada con Gemini (`tracking_id`, `customer_name`, `issue_category`, `summary`)
- Persistencia en PostgreSQL con SQLAlchemy async
- Reintentos con backoff exponencial ante errores de red o rate limits
- Validación de salida IA con Pydantic
- Migraciones con Alembic
- Docker Compose para levantar base de datos y servicio

## Requisitos previos

- Python 3.10+
- Docker y Docker Compose
- Cuenta de Google Cloud con Gmail API habilitada
- API Key de Google Gemini

## Configuración Gmail OAuth

1. Entra a [Google Cloud Console](https://console.cloud.google.com/).
2. Crea un proyecto nuevo o selecciona uno existente.
3. Habilita **Gmail API** en `APIs & Services > Library`.
4. Ve a `APIs & Services > OAuth consent screen` y configura la pantalla de consentimiento (External o Internal según tu caso).
5. Ve a `APIs & Services > Credentials` y crea credenciales **OAuth client ID** de tipo **Desktop app**.
6. Descarga el JSON y guárdalo como `credentials.json` en la raíz del proyecto.
7. Ejecuta la autenticación inicial en local:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m src.main
```

8. Se abrirá el navegador para autorizar la cuenta de Gmail. Tras el login se generará `token.json`.
9. **No subas** `credentials.json` ni `token.json` al repositorio.

### Scopes usados

- `https://www.googleapis.com/auth/gmail.modify` (lectura y modificación de labels, incluyendo marcar como leído)

## Variables de entorno

Copia `.env.example` a `.env`:

```bash
cp .env.example .env
```

Variables principales:

| Variable | Descripción |
|---|---|
| `DATABASE_URL` | URL async de PostgreSQL (`postgresql+asyncpg://...`) |
| `GEMINI_API_KEY` | API key de Gemini |
| `GEMINI_MODEL` | Modelo Gemini (default: `gemini-2.0-flash`) |
| `GMAIL_CREDENTIALS_PATH` | Ruta a `credentials.json` |
| `GMAIL_TOKEN_PATH` | Ruta a `token.json` |
| `GMAIL_QUERY` | Query de búsqueda Gmail (default: `is:unread in:inbox`) |
| `GMAIL_LABEL` | Label alternativo (ej: `LogisFlow`) |
| `LOG_LEVEL` | Nivel de logging (`INFO`, `DEBUG`, etc.) |

## Ejecución con Docker

1. Completa `.env` con tu `GEMINI_API_KEY`.
2. Coloca `credentials.json` y `token.json` en la raíz (genera `token.json` primero en local).
3. Levanta servicios:

```bash
docker compose up --build
```

El contenedor `app` ejecutará migraciones Alembic y procesará correos no leídos.

## Ejecución local sin Docker

1. Levanta PostgreSQL localmente o usa solo el servicio `db` de Compose:

```bash
docker compose up -d db
```

2. Instala dependencias:

```bash
pip install -e ".[dev]"
```

3. Ejecuta migraciones:

```bash
alembic upgrade head
```

4. Procesa correos:

```bash
python -m src.main
```

## Tests

```bash
pytest
```

Los tests usan mocks para Gmail/Gemini y SQLite in-memory para el repositorio.

## Flujo de procesamiento

1. Busca correos no leídos (inbox o label configurado).
2. Extrae remitente, fecha y cuerpo.
3. Envía el cuerpo a Gemini y valida JSON con Pydantic.
4. Si la extracción es válida, inserta en `delivery_issues`.
5. Marca el correo como leído solo tras persistencia exitosa.
6. Si la IA devuelve JSON inválido, registra error en logs y deja el correo no leído para reintento.

## Estructura del proyecto

```
src/
├── core/              # Config, logging, retries
├── domain/            # Modelos Pydantic y excepciones
├── infrastructure/    # SQLAlchemy ORM y conexión DB
├── services/          # Gmail, Gemini, repositorio
└── main.py            # Orquestador
```

## Decisiones de diseño

- **Gemini**: capa gratuita y buena extracción JSON con `response_mime_type=application/json`.
- **Async parcial**: Gmail SDK oficial es síncrono y se ejecuta con `asyncio.to_thread`; Gemini usa cliente async.
- **Idempotencia**: `gmail_message_id` UNIQUE evita duplicados si el correo ya fue persistido.
- **Errores IA**: no se insertan registros parciales; solo logs + reintento automático.
