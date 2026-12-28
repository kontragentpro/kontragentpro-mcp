"""KontragentPro MCP server.

Тонкая обёртка над публичным API v2 (https://kontragentpro.ru/api/v2).
Каждый MCP-инструмент = один HTTP-вызов к готовому эндпоинту. Никакой
бизнес-логики и хранения данных на стороне сервера — только транспорт,
авторизация Bearer-ключом и разворот единого конверта ошибок в понятный текст.

Переменные окружения:
  KONTRAGENTPRO_API_KEY   — API-ключ из ЛК (https://kontragentpro.ru/developers).
                            Необязателен: без ключа работает анонимный free-tier
                            (пониженный rate-limit). check_account требует ключ.
  KONTRAGENTPRO_API_BASE  — базовый URL, по умолчанию https://kontragentpro.ru/api/v2.
                            Переопределяется для стейджинга/локальной отладки.
  KONTRAGENTPRO_TIMEOUT   — таймаут HTTP в секундах (по умолчанию 30).
"""
from __future__ import annotations

import functools
import os
from typing import Annotated, Any, Callable, Optional

import httpx
try:                                    # mcp 2.x
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:                     # mcp 1.x — FastMCP до переименования
    from mcp.server.fastmcp import FastMCP as _MCPServer
from pydantic import Field

from . import __version__

API_BASE = os.environ.get(
    "KONTRAGENTPRO_API_BASE", "https://kontragentpro.ru/api/v2"
).rstrip("/")
API_KEY = os.environ.get("KONTRAGENTPRO_API_KEY", "").strip()
TIMEOUT = float(os.environ.get("KONTRAGENTPRO_TIMEOUT", "30"))

mcp = _MCPServer(
    "kontragentpro",
    instructions=(
        "KontragentPro — проверка российских контрагентов по ИНН. Данные из "
        "открытых реестров: ЕГРЮЛ, ФНС (ГИР БО), ЕФРСБ (банкротства), ФССП "
        "(исполнительные производства), ЕИС (госконтракты), Генпрокуратура "
        "(проверки), Роспатент, реестры санкций и иноагентов. "
        "Если известно только название, начни с find_company: он вернёт ИНН. "
        "search_companies подбирает список ЮЛ по фильтрам, "
        "get_company отдаёт сводную карточку по одному ИНН, check_companies — "
        "краткую сводку по списку до 100 ИНН (нужен ключ), get_company_financials — "
        "многолетнюю финансовую динамику, get_company_timeline — ленту событий, "
        "get_entrepreneur — ИП (ИНН 12 цифр, нужен ключ), get_contract — "
        "госконтракт по реестровому номеру ЕИС (номер договора, приёмка, платежи; нужен ключ). "
        "ИНН юрлица — 10 цифр."
    ),
)


def _headers() -> dict[str, str]:
    h = {
        "Accept": "application/json",
        "User-Agent": f"kontragentpro-mcp/{__version__}",
    }
    if API_KEY:
        h["Authorization"] = f"Bearer {API_KEY}"
    return h


class ApiError(Exception):
    """Ошибка API v2, развёрнутая из единого конверта §6 в читаемый текст."""


DEVELOPERS_URL = "https://kontragentpro.ru/developers"


def _friendly(code: str, http: int, message: str) -> str:
    """Развернуть код ошибки API в подсказку, которая говорит, что делать дальше.

    Подсказки зависят от того, задан ли ключ: без ключа упереться в лимит легко
    (5 запросов в минуту), и человеку нужен путь к ключу, а не констатация факта.
    """
    if API_KEY:
        rate_hint = (
            "Превышен лимит запросов в минуту для вашего ключа (60 в минуту). "
            "Подождите минуту и повторите."
        )
    else:
        rate_hint = (
            "Без ключа запросов немного: у MCP-пакета общий суточный запас на всех "
            f"и предел на один адрес. Бесплатный ключ на {DEVELOPERS_URL} "
            "даёт 100 запросов в сутки и 60 в минуту, приходит письмом, без карты; "
            "передайте его серверу в переменной окружения KONTRAGENTPRO_API_KEY."
        )
    hints = {
        "unauthorized": (
            f"Нужен API-ключ. Бесплатный ключ приходит письмом с {DEVELOPERS_URL} "
            "(100 запросов в сутки, без карты); задайте его в переменной окружения "
            "KONTRAGENTPRO_API_KEY."
        ),
        "forbidden": "У ключа нет нужного scope — проверьте права ключа в личном кабинете.",
        "insufficient_balance": (
            "Дневная бесплатная квота исчерпана. Платные тарифы пока не "
            "подключены — напишите на ceo@kontragentpro.ru, поднимем лимит вручную."
        ),
        "rate_limited": rate_hint,
        "invalid_inn": "ИНН не проходит валидацию: у юрлица 10 цифр, у ИП и физлица 12.",
        # facts-2026-12-02: карточка компании 404 не отдаёт — not_found приходит от get_contract (и ИП)
        "not_found": ("Не найдено. Для get_contract проверьте 19-значный реестровый номер контракта "
                      "(поле state_contracts.items[].reg_num в get_company)."),
    }
    hint = hints.get(code)
    parts = [f"[{code}, HTTP {http}] {message}"]
    if hint:
        parts.append(hint)
    return " ".join(parts)


def _safe(fn: Callable) -> Callable:
    """Отдавать ошибку API текстом в результате, а не исключением.

    Зачем: под mcp 2.x исключение инструмента до клиента не доходит — модель
    и пользователь видят только «Error executing tool <имя>», а все наши
    подсказки умирают внутри. Проверено живым прогоном: на шестом анонимном
    запросе приходило ровно это. Возвращая {"error": ...}, мы кладём текст
    в обычный результат, и модель может его прочитать и объяснить человеку.

    functools.wraps сохраняет сигнатуру и аннотации — FastMCP строит схему
    инструмента по ним, поэтому обёртка должна быть прозрачной.
    """
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ApiError as e:
            return {"error": str(e)}
    return wrapper


def _request(method: str, path: str, *,
             params: Optional[dict] = None,
             json_body: Optional[dict] = None) -> Any:
    """Выполнить запрос к API v2 и вернуть распарсенный JSON.

    None-значения в params отбрасываются (не шлём пустые фильтры). На не-2xx
    разворачиваем конверт {"error": {code, message, ...}} → ApiError с текстом.
    """
    clean = {k: v for k, v in (params or {}).items() if v is not None}
    url = f"{API_BASE}{path}"
    try:
        with httpx.Client(timeout=TIMEOUT) as client:
            resp = client.request(
                method, url, params=clean, json=json_body, headers=_headers()
            )
    except httpx.RequestError as e:
        raise ApiError(f"Сеть недоступна при обращении к {url}: {e}") from e

    try:
        data = resp.json()
    except ValueError:
        if resp.is_success:
            raise ApiError(f"Ответ {url} не является JSON (HTTP {resp.status_code}).")
        raise ApiError(f"HTTP {resp.status_code} от {url} без JSON-тела.")

    if not resp.is_success:
        err = (data or {}).get("error") or {}
        raise ApiError(_friendly(
            err.get("code", "error"), resp.status_code,
            err.get("message", "неизвестная ошибка"),
        ))
    return data


# ---------------------------------------------------------------------------
# Инструменты
# ---------------------------------------------------------------------------

@mcp.tool()
@_safe
def find_company(
    query: Annotated[str, Field(
        description="Название или его часть: «Вектор», «Сбербанк», «Строй Мир Крым». Форма (ООО, АО) и кавычки "
        "не обязательны. ИНН или ОГРН тоже подходят.", min_length=3, max_length=300)],
    region_code: Annotated[Optional[str], Field(
        description="Код субъекта РФ, две цифры (77 — Москва, 24 — Красноярский край): сужает поиск, когда "
        "компаний с таким названием много.")] = None,
    limit: Annotated[int, Field(description="Сколько совпадений вернуть (1–50).", ge=1, le=50)] = 10,
) -> dict:
    """Найти российскую компанию по названию, когда ИНН неизвестен. Возвращает items[]: ИНН, ОГРН, название,
    статус, регион, вид деятельности, годовой доход и поле match — насколько точно совпало название (exact,
    starts_with, all_words, partial). Одинаковых названий много: прежде чем брать ИНН, сверьте регион и статус или
    спросите пользователя, какая компания нужна. has_more = true — показаны не все, уточните запрос или регион.
    Только организации; ИП — get_entrepreneur по ИНН."""
    return _request("GET", "/companies/search", params={
        "q": query.strip(), "region_code": region_code, "limit": limit})


@mcp.tool()
@_safe
def search_companies(
    status: Annotated[Optional[str], Field(
        description="Фильтр по статусу: 'active' (действующие, по умолчанию) или "
        "'bankrupt' (в процедуре банкротства).")] = None,
    revenue_min: Annotated[Optional[int], Field(
        description="Минимальный годовой ДОХОД в рублях (открытые данные ФНС). "
        "Это совокупные доходы — выручка плюс прочие, — а не строка 2110 "
        "бухотчётности; они больше выручки из ГИР БО.", ge=0)] = None,
    revenue_max: Annotated[Optional[int], Field(
        description="Максимальный годовой доход в рублях (открытые данные ФНС).",
        ge=0)] = None,
    revenue_year: Annotated[int, Field(
        description="Год годового снимка ФНС для фильтра по доходам.",
        ge=2018, le=2030)] = 2025,
    region_code: Annotated[Optional[str], Field(
        description="CSV кодов субъектов РФ (напр. '77,78') — для active.")] = None,
    okved: Annotated[Optional[str], Field(
        description="CSV префиксов ОКВЭД (напр. '47.1,47.2').")] = None,
    employees_min: Annotated[Optional[int], Field(
        description="Минимальная среднесписочная численность сотрудников.", ge=0)] = None,
    order_by: Annotated[str, Field(
        description="Сортировка: revenue_desc | revenue_asc | random | "
        "recent_bankruptcy.")] = "revenue_desc",
    limit: Annotated[int, Field(description="Сколько компаний вернуть (1–500).",
                                ge=1, le=500)] = 25,
    offset: Annotated[int, Field(description="Смещение для пагинации.", ge=0)] = 0,
) -> dict:
    """Подобрать список российских юрлиц по фильтрам (доходы, регион, ОКВЭД,
    штат, статус банкротства). Возвращает items[] с ИНН, названием, финансовыми
    показателями и флагами риска. По названию ищет find_company, детали по одному ИНН — get_company."""
    return _request("GET", "/companies", params={
        "status": status, "revenue_min": revenue_min, "revenue_max": revenue_max,
        "revenue_year": revenue_year, "region_code": region_code, "okved": okved,
        "employees_min": employees_min, "order_by": order_by,
        "limit": limit, "offset": offset,
    })


@mcp.tool()
@_safe
def get_company(
    inn: Annotated[str, Field(description="ИНН юрлица — 10 цифр.")],
) -> dict:
    """Сводная карточка компании одним запросом по ИНН: идентичность (название,
    ОГРН, адрес), финансы, налоговый режим, исполнительные производства ФССП,
    банкротство, госконтракты, реестр недобросовестных поставщиков (поле
    unfair_supplier), лицензии, учредители и цепочка владения, субсидии, риск-флаги
    (санкции, иноагент), товарные знаки и связи. Поле rating — оценка надёжности
    от 0 до 100: признаки с баллами и источниками, за что балл снижен.
    Поле completeness показывает, какие блоки заполнены. Всегда 200 для валидного
    ИНН."""
    return _request("GET", f"/companies/{inn.strip()}")


@mcp.tool()
@_safe
def get_company_financials(
    inn: Annotated[str, Field(description="ИНН юрлица — 10 цифр.")],
    year_from: Annotated[Optional[int], Field(
        description="Нижняя граница года (включительно).", ge=2010, le=2030)] = None,
    year_to: Annotated[Optional[int], Field(
        description="Верхняя граница года (включительно).", ge=2010, le=2030)] = None,
) -> dict:
    """Многолетняя финансовая динамика компании по ИНН (выручка, прибыль,
    активы, коэффициенты) с 2011 года: ГИР БО ФНС и открытый набор RFSD, плюс годовой снимок. Для новых компаний
    многолетний ряд может быть пуст — тогда возвращается годовой снимок и
    предупреждение (warnings)."""
    return _request("GET", f"/companies/{inn.strip()}/financials", params={
        "year_from": year_from, "year_to": year_to,
    })


@mcp.tool()
@_safe
def get_company_timeline(
    inn: Annotated[str, Field(description="ИНН юрлица — 10 цифр.")],
) -> dict:
    """Лента событий компании по датам: банкротные процедуры (ЕФРСБ), включение/
    исключение из реестра иноагентов (Минюст) и реестра недобросовестных
    поставщиков (ЕИС), проверки (ЕРКНМ Генпрокуратуры), публикации в Вестнике
    госрегистрации, регистрации товарных знаков (Роспатент). События
    отсортированы от новых к старым."""
    return _request("GET", f"/companies/{inn.strip()}/timeline")


@mcp.tool()
@_safe
def check_companies(
    inns: Annotated[list[str], Field(
        description="Список ИНН юрлиц (10 цифр), до 100. Повторы и неверные ИНН "
        "не тарифицируются — по ним вернётся ошибка в строке.",
        min_length=1, max_length=100)],
) -> dict:
    """Краткая сводка по списку компаний (до 100 ИНН) одним запросом: статус,
    регион, ОКВЭД, руководитель, телефон и почта из госконтрактов, выручка и
    прибыль, банкротство, санкции, иноагент, исполнительные производства ФССП,
    госконтракты, субсидии, лицензии, оценка надёжности и её главная причина, ссылка на карточку. Суммы в
    рублях. Каждая компания — один запрос дневной квоты ключа. Нужен ключ
    KONTRAGENTPRO_API_KEY. Полная карточка одной компании — get_company."""
    if not API_KEY:
        raise ApiError(_friendly(
            "unauthorized", 401,
            "check_companies работает только с API-ключом, а KONTRAGENTPRO_API_KEY не задан.",
        ))
    return _request("POST", "/companies/batch",
                    json_body={"inns": [str(x).strip() for x in inns], "format": "summary"})


@mcp.tool()
@_safe
def get_entrepreneur(
    inn: Annotated[str, Field(description="ИНН индивидуального предпринимателя — 12 цифр.")],
) -> dict:
    """Индивидуальный предприниматель по ИНН: статус по ЕГРИП (действует или
    прекратил деятельность, даты), запись в реестре МСП, проверки ЕРКНМ, реестр
    недобросовестных поставщиков и признаки рисков. Для компании (10 цифр) —
    get_company. Требует KONTRAGENTPRO_API_KEY."""
    return _request("GET", f"/entrepreneurs/{inn.strip()}")


@mcp.tool()
@_safe
def get_contract(
    reg_num: Annotated[str, Field(
        description="Реестровый номер контракта в ЕИС — 19 цифр (поле reg_num в "
        "state_contracts карточки компании).")],
) -> dict:
    """Госконтракт по 44-ФЗ из ЕИС по реестровому номеру: номер договора, предмет,
    цена, сроки, заказчик и поставщики, стадия исполнения, документы о приёмке и
    платёжные поручения с суммами. Номера контрактов компании — в get_company,
    поле state_contracts.items[].reg_num. Требует KONTRAGENTPRO_API_KEY."""
    return _request("GET", f"/contracts/{reg_num.strip()}")


@mcp.tool()
@_safe
def check_account() -> dict:
    """Состояние текущего ключа: план, дневной лимит и его использование,
    список ключей. Требует KONTRAGENTPRO_API_KEY."""
    if not API_KEY:
        raise ApiError(_friendly(
            "unauthorized", 401,
            "check_account требует API-ключ, а KONTRAGENTPRO_API_KEY не задан.",
        ))
    return _request("GET", "/account")


def main() -> None:
    """Точка входа: запуск MCP-сервера по stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
