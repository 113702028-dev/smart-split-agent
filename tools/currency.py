
from decimal import Decimal, ROUND_HALF_UP
from urllib.request import Request, urlopen
from datetime import datetime
import json


# 本地備援匯率（每 1 單位外幣價值多少台幣），方便人類閱讀與修改
_TWD_PER_UNIT = {
    "TWD": Decimal("1"),
    "JPY": Decimal("0.22"),
    "USD": Decimal("32"),
    "EUR": Decimal("35"),
    "KRW": Decimal("0.023"),
    "HKD": Decimal("4.1"),
    "CNY": Decimal("4.4"),
    "GBP": Decimal("41"),
}

# 轉成與 Frankfurter API 相同的方向：
# 每 1 單位 TWD 可換算多少外幣
RATES_DB = {
    currency: Decimal("1") / twd_value
    for currency, twd_value in _TWD_PER_UNIT.items()
}

# 最近一次取得的匯率
RATE_CACHE = None


def fetch_frankfurter_rates():
    """
    從 Frankfurter API v2 取得以 TWD 為基準的匯率。
    回傳每 1 單位 TWD 可換算多少外幣。
    """

    url = "https://api.frankfurter.dev/v2/rates?base=TWD"

    request = Request(
        url,
        headers={"User-Agent": "SmartSplitAgent/1.0"}
    )

    with urlopen(request, timeout=10) as response:
        data = json.loads(response.read().decode("utf-8"))

    rates = {"TWD": Decimal("1")}

    for item in data:
        currency = item["quote"]
        rate = Decimal(str(item["rate"]))

        if rate > 0 and rate.is_finite():
            rates[currency] = rate

    if len(rates) <= 1:
        raise RuntimeError("API 沒有回傳有效匯率")

    return {
        "rates": rates,
        "source": "Frankfurter API",
        "rate_date": data[0]["date"],
        "fetched_at": datetime.now().astimezone().isoformat()
    }


def get_exchange_rates():
    """
    優先取得 Frankfurter 官方參考匯率。
    若 API 失敗，使用本地備援匯率。
    """

    global RATE_CACHE

    try:
        result = fetch_frankfurter_rates()
        RATE_CACHE = result
        return result

    except Exception as e:
        print(f"匯率 API 取得失敗，改用備援匯率：{e}")

        return {
            "rates": RATES_DB.copy(),
            "source": "本地備援匯率",
            "rate_date": None,
            "fetched_at": datetime.now().astimezone().isoformat()
        }


def convert_to_base(amount, currency, base_currency="TWD"):

    if type(amount) not in (int, float, Decimal):
        raise ValueError("金額型態不正確")

    amount = Decimal(str(amount))

    if not amount.is_finite() or amount < 0:
        raise ValueError("金額必須是有限的非負數值")

    if not isinstance(currency, str) or not isinstance(base_currency, str):
        raise ValueError("幣別必須是字串")

    currency = currency.strip().upper()
    base_currency = base_currency.strip().upper()

    rates = get_exchange_rates()["rates"]

    if currency not in rates:
        raise ValueError("不支援此來源幣別")

    if base_currency not in rates:
        raise ValueError("不支援此基準幣別")

    converted = (
        amount * rates[base_currency] / rates[currency]
    )

    return converted.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def convert_currency(amount, from_currency, to_currency):
    """
    將指定金額從來源幣別換算成目標幣別。
    """

    if type(amount) not in (int, float, Decimal):
        raise ValueError("金額必須是數字，不能是布林值")

    amount = Decimal(str(amount))

    if not amount.is_finite() or amount <= 0:
        raise ValueError("金額必須是大於 0 的有限數值")

    if not isinstance(from_currency, str):
        raise ValueError("來源幣別必須是字串")

    if not isinstance(to_currency, str):
        raise ValueError("目標幣別必須是字串")

    from_currency = from_currency.strip().upper()
    to_currency = to_currency.strip().upper()

    result = get_exchange_rates()
    rates = result["rates"]

    if from_currency not in rates:
        raise ValueError("不支援此來源幣別")

    if to_currency not in rates:
        raise ValueError("不支援此目標幣別")

    converted_amount = (
        amount * rates[to_currency] / rates[from_currency]
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    return {
        "success": True,
        "original_amount": float(amount),
        "from_currency": from_currency,
        "converted_amount": float(converted_amount),
        "to_currency": to_currency,
        "exchange_rate": float(
            rates[to_currency] / rates[from_currency]
        ),
        "source": result["source"],
        "rate_date": result["rate_date"],
        "message": "貨幣換算成功！"
    }