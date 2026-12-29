<!-- mcp-name: io.github.kontragentpro/kontragentpro-mcp -->

# KontragentPro MCP server

[![PyPI](https://img.shields.io/pypi/v/kontragentpro-mcp.svg)](https://pypi.org/project/kontragentpro-mcp/)
[![Python](https://img.shields.io/pypi/pyversions/kontragentpro-mcp.svg)](https://pypi.org/project/kontragentpro-mcp/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![kontragentpro/kontragentpro-mcp MCP server](https://glama.ai/mcp/servers/kontragentpro/kontragentpro-mcp/badges/score.svg)](https://glama.ai/mcp/servers/kontragentpro/kontragentpro-mcp)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-kontragentpro-kontragentpro-mcp-63836e2f/badge.svg)](https://www.tensorblock.co/mcp/servers/github-kontragentpro-kontragentpro-mcp-63836e2f)


Look up Russian companies by name or INN (tax ID) directly from **Claude Desktop, Cursor**
and any MCP-compatible client. A thin wrapper over the public
[KontragentPro API v2](https://kontragentpro.ru/api/v2/docs), serving data from
Russian open registries: EGRUL (company registry), Federal Tax Service financial
statements, enforcement proceedings (FSSP), bankruptcy register, public procurement
contracts (EIS), state inspections, licences, trademarks, sanctions and foreign-agent lists.

**Works without an API key** — anonymous free tier is enabled by default, so you
can try it in under a minute. Connect by URL, `https://kontragentpro.ru/mcp`, or run the package locally.

*Русское описание — [ниже](#по-русски).*

## Tools

| Tool | What it does |
|---|---|
| `find_company` | Find a company by name when the INN is unknown: INN, OGRN, status, region and how exactly the name matched |
| `search_companies` | Filter legal entities by annual income (FNS open data), region, industry code, headcount, bankruptcy status |
| `get_company` | Full company card by INN in a single call |
| `get_company_financials` | Multi-year financial history from official tax filings |
| `get_company_timeline` | Event feed: bankruptcies, inspections, trademarks, official gazette |
| `check_companies` | Short summary for a list of up to 100 INNs in one call (requires API key) |
| `get_entrepreneur` | Sole proprietor by 12-digit INN: registry status, SME register, inspections (requires API key) |
| `get_contract` | Public procurement contract (44-FZ) by registry number: contract number, acceptance and payments (requires API key) |
| `check_account` | Plan, daily limit and today's usage for your key (requires API key) |

## Connect by URL

The same server is hosted at **`https://kontragentpro.ru/mcp`** (Streamable HTTP), nothing to install.
Five of the nine tools work without a key; a [free key](https://kontragentpro.ru/developers) opens
the other four and gives you a quota of your own.

**Claude** (web and Desktop): `Customize → Connectors → + → Add custom connector`, paste the URL.

**Claude Code** (the header is optional):

```bash
claude mcp add --transport http kontragentpro https://kontragentpro.ru/mcp \
  --header "Authorization: Bearer your_key"
```

**Cursor**, `~/.cursor/mcp.json` (in `.mcp.json` for VS Code and Claude Code add `"type": "http"`):

```json
{
  "mcpServers": {
    "kontragentpro": {
      "url": "https://kontragentpro.ru/mcp",
      "headers": { "Authorization": "Bearer your_key" }
    }
  }
}
```

If a client accepts nothing but a URL, append the key — `https://kontragentpro.ru/mcp?key=your_key` —
and treat that URL as a password.

## Install

Run without installing, via [`uv`](https://docs.astral.sh/uv/):

```bash
uvx kontragentpro-mcp
```

Or with pip:

```bash
pip install kontragentpro-mcp
kontragentpro-mcp
```

## Claude Desktop

Open `Settings → Developer → Edit Config` and add to `mcpServers`:

```json
{
  "mcpServers": {
    "kontragentpro": {
      "command": "uvx",
      "args": ["kontragentpro-mcp"]
    }
  }
}
```

Restart Claude Desktop — the tools will appear in the list. To raise rate limits,
add `"env": {"KONTRAGENTPRO_API_KEY": "your_key"}`.

## Cursor

`Settings → MCP → Add new server`, type **command**:

```json
{
  "command": "uvx",
  "args": ["kontragentpro-mcp"]
}
```

## Example

> "Check the company with INN 7736207543 and show its revenue over the last 5 years"

The client calls `get_company` and `get_company_financials`, returning the company
card and the financial series. With a name instead of an INN it calls `find_company` first.

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `KONTRAGENTPRO_API_KEY` | — | Bearer key from your account (optional) |
| `KONTRAGENTPRO_API_BASE` | `https://kontragentpro.ru/api/v2` | API base URL |
| `KONTRAGENTPRO_TIMEOUT` | `30` | HTTP timeout, seconds |

Get a free key at **https://kontragentpro.ru/developers**.

## Data sources

Data comes from Russian open registries — EGRUL/EGRIP, the Federal Tax Service
(financial statements, tax regimes), FSSP enforcement proceedings, the federal
bankruptcy register, EIS procurement contracts, the Prosecutor General's inspection
registry, licence registries and Rospatent trademarks; earlier financial years come
from the open RFSD dataset (CC BY 4.0), sanctions from OpenSanctions. Each block on
a company card names its source.

---

<a name="по-русски"></a>

## По-русски

Проверка российских контрагентов по названию или ИНН прямо в **Claude Desktop, Cursor** и любом
MCP-совместимом клиенте. Тонкая обёртка над публичным
[API KontragentPro v2](https://kontragentpro.ru/api/v2/docs) — данные из открытых
реестров: ЕГРЮЛ, ФНС (ГИР БО и открытые данные), ФССП (исполнительные производства), ЕФРСБ
(банкротства), ЕИС (госконтракты), Генпрокуратура (проверки), реестры лицензий, Роспатент,
реестры санкций и иноагентов.

**Ключ необязателен:** без него сервер работает в анонимном free-tier
с пониженным лимитом запросов — попробовать можно сразу. Бесплатный ключ (100 запросов
в сутки, приходит письмом, без карты) нужен для `check_companies`, `get_entrepreneur`,
`get_contract` и `check_account`:
**https://kontragentpro.ru/developers**

### Инструменты

| Инструмент | Что делает |
|---|---|
| `find_company` | Поиск компании по названию, когда ИНН неизвестен: ИНН, ОГРН, статус, регион и точность совпадения |
| `search_companies` | Подбор списка ЮЛ по фильтрам: годовой доход (открытые данные ФНС), регион, ОКВЭД, штат, статус банкротства |
| `get_company` | Сводная карточка компании одним запросом по ИНН |
| `get_company_financials` | Динамика с 2011 года: ГИР БО ФНС и открытый набор RFSD; при их отсутствии — годовой снимок открытых данных ФНС |
| `get_company_timeline` | Лента событий: банкротства, проверки, иноагенты, ТЗ, Вестник |
| `check_companies` | Краткая сводка по списку до 100 ИНН одним запросом (нужен ключ) |
| `get_entrepreneur` | ИП по ИНН (12 цифр): статус по ЕГРИП, реестр МСП, проверки (нужен ключ) |
| `get_contract` | Госконтракт 44-ФЗ по реестровому номеру ЕИС: номер договора, приёмка, платежи (нужен ключ) |
| `check_account` | План, дневной лимит и его использование по ключу (нужен ключ) |

### Подключение по адресу

Тот же сервер работает по адресу **`https://kontragentpro.ru/mcp`** (Streamable HTTP), ставить ничего
не нужно. Пять инструментов из девяти отвечают без ключа, с бесплатным ключом — все. Ключ передают
в заголовке `Authorization: Bearer ваш_ключ`; если программа принимает только адрес, его дописывают
в конец: `https://kontragentpro.ru/mcp?key=ваш_ключ`. Где указать адрес в Claude, Cursor, VS Code,
ChatGPT, n8n и Yandex AI Studio — в таблице на https://kontragentpro.ru/mcp

```bash
claude mcp add --transport http kontragentpro https://kontragentpro.ru/mcp
```

### Установка

```bash
uvx kontragentpro-mcp        # запуск без установки
pip install kontragentpro-mcp # либо через pip
```

### Пример

> «Проверь контрагента с ИНН 7736207543 и покажи динамику выручки за 5 лет»

Клиент вызовет `get_company` и `get_company_financials`, вернёт карточку
и финансовый ряд.

## Лицензия / License

MIT. Данные предоставляются «как есть» из открытых источников; сервис не является
заменой официальной выписки.

MIT. Data is provided as-is from public sources and is not a substitute for an
official registry extract.
