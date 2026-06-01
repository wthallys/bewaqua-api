# Bewaqua — Backend

API para consulta de dados de balneabilidade das praias de Alagoas,
com coleta automática dos relatórios semanais do **IMA-AL** (Instituto do Meio Ambiente de Alagoas).

## Visão geral

```
IMA-AL website ──► Scraper ──► Parser ──► PostgreSQL ──► FastAPI ──► Frontend
```

O sistema baixa automaticamente os PDFs de relatório publicados toda sexta-feira,
extrai os dados de cada ponto de coleta e os disponibiliza via API REST.

## Estrutura

```
app/
├── api/
│   ├── main.py              # FastAPI app, CORS, lifespan
│   └── routes/
│       ├── reports.py       # GET /reports, /reports/latest, /reports/{date}
│       ├── beaches.py       # GET /beaches, /beaches/{n}/history, /trend
│       └── analysis.py      # GET /ranking, /compare · POST /update
├── core/
│   ├── config.py            # Settings via .env (pydantic-settings)
│   └── logging.py           # Logger configurado
├── db/
│   ├── connection.py        # Conexão PostgreSQL
│   ├── schema.sql           # DDL das tabelas
│   └── repository.py        # Todas as queries SQL
├── parser/
│   ├── pdf_parser.py        # parse_report() — lógica principal
│   └── extractors.py        # Funções puras de extração (testáveis)
├── scraper/
│   ├── scraper.py           # fetch_report_list(), download_pdf()
│   └── models.py            # dataclass ReportFile
└── scheduler/
    └── scheduler.py         # run_update(), schedule_weekly()

tests/
├── conftest.py              # Fixtures compartilhadas
├── test_extractors.py       # 44 testes das funções de extração
├── test_parser.py           # 12 testes de integração com PDF real
└── test_api.py              # 16 testes dos endpoints (mocked DB)
```

## Instalação

```bash
# Clonar e entrar na pasta
git clone https://github.com/seu-usuario/bewaqua-backend
cd bewaqua-backend

# Criar ambiente virtual
python -m venv .venv
source .venv/bin/activate        # Linux/Mac
.venv\Scripts\activate           # Windows

# Instalar dependências
pip install -r requirements.txt

# Instalar Playwright (necessário para o scraper)
playwright install chromium

# Copiar e preencher variáveis de ambiente
cp .env.example .env
```

## Configuração (.env)

```env
DATABASE_URL=postgresql://postgres:senha@localhost:5432/bewaqua
API_HOST=0.0.0.0
API_PORT=8000
CORS_ORIGINS=*
PDF_PAGE=3
DATA_DIR=./data
```

## Banco de dados

```bash
# Criar banco no PostgreSQL
psql -U postgres -c "CREATE DATABASE bewaqua;"

# O schema é criado automaticamente ao iniciar a API ou o scheduler
```

## Uso

```bash
# Iniciar a API
python -m app.api.main

# Rodar o ciclo de atualização uma vez (scraping + parse + import)
python -m app.scheduler.scheduler --now

# Manter agendado (executa toda sexta às 18h)
python -m app.scheduler.scheduler --schedule
```

## Endpoints

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| GET | `/` | Status da API e banco |
| GET | `/reports/` | Lista todos os relatórios |
| GET | `/reports/latest` | Relatório mais recente com pontos |
| GET | `/reports/{date}` | Relatório por data (YYYY-MM-DD) |
| GET | `/beaches/` | Todos os pontos com última medição |
| GET | `/beaches/{n}/history` | Histórico semanal de um ponto |
| GET | `/beaches/{n}/trend` | Tendência recente (improved/worsened/stable) |
| GET | `/ranking` | Ranking por % de semanas impróprias |
| GET | `/compare` | Comparativo entre duas datas |
| POST | `/update` | Dispara atualização manual (background) |

Documentação interativa disponível em `/docs` (Swagger UI) após iniciar a API.

## Testes

```bash
# Instalar dependências de desenvolvimento
pip install -r requirements-dev.txt

# Rodar todos os testes
pytest tests/ -v

# Rodar só os testes de extração (sem precisar do PDF)
pytest tests/test_extractors.py tests/test_api.py -v
```

## Tecnologias

- **FastAPI** — framework web
- **PostgreSQL** + **psycopg2** — banco de dados
- **pdfplumber** — extração de dados dos PDFs
- **Playwright** — scraping com JavaScript renderizado
- **pydantic-settings** — configuração via variáveis de ambiente
- **schedule** — agendamento semanal
- **pytest** — testes unitários e de integração
