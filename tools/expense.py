import math
import uuid
from decimal import Decimal, ROUND_HALF_UP

from tools.room import room_db, SUPPORTED_CURRENCIES
from tools.room_storage import save_room
from tools.currency import get_exchange_rates


CENT = Decimal("0.01")

MAX_DESCRIPTION_LENGTH = 50


def _check_positive_number(value, label):
    """檢查是大於 0 的有限數字，不接受布林值。"""
    if type(value) not in (int, float):
        raise ValueError(f"{label}必須是數字，不能是布林值")

    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{label}必須是大於 0 的有限數值")

    return Decimal(str(value))


def add_expense(
    room_id,
    payer,
    amount=None,
    currency=None,
    split_with=None,
    split_amounts=None,
    description=None,
    unit_price=None,
    quantity=None
):
    """
    新增消費紀錄。

    金額有兩種給法：
        1. 直接給 amount（總額）。
        2. 給 unit_price（單價）和 quantity（數量），
           由 Python 計算 amount = unit_price × quantity。
        如果三個都給，單價 × 數量必須等於 amount。

    split_amounts=None：
        平均分攤。

    split_amounts=dict：
        依照每位成員指定的金額分攤。

    description：
        消費用途，例如「晚餐」、「電車交通費」。可以不填。
    """

    # 1. 檢查房間是否存在
    if not isinstance(room_id, str) or room_id not in room_db:
        raise ValueError("房間不存在")

    room = room_db[room_id]

    # 2. 檢查付款人
    if not isinstance(payer, str) or not payer.strip():
        raise ValueError("付款人必須是有效名稱")

    payer = payer.strip()

    if payer not in room["members"]:
        raise ValueError("付款人不在房間成員名單中")

    # 3. 決定消費總額（由 Python 計算，不交給 LLM）
    has_unit_price = unit_price is not None
    has_quantity = quantity is not None

    if has_unit_price != has_quantity:
        raise ValueError("單價與數量必須同時提供")

    unit_price_decimal = None
    quantity_decimal = None

    if has_unit_price:
        unit_price_decimal = _check_positive_number(unit_price, "單價")
        quantity_decimal = _check_positive_number(quantity, "數量")

        calculated_amount = unit_price_decimal * quantity_decimal

        if amount is None:
            amount_decimal = calculated_amount

        else:
            amount_decimal = _check_positive_number(amount, "金額")

            if amount_decimal != calculated_amount:
                raise ValueError(
                    f"單價 {unit_price_decimal} × 數量 {quantity_decimal} "
                    f"= {calculated_amount}，但提供的總金額為 "
                    f"{amount_decimal}，兩者必須相同"
                )

    else:
        if amount is None:
            raise ValueError("必須提供總金額，或同時提供單價與數量")

        amount_decimal = _check_positive_number(amount, "金額")

    # 4. 檢查幣別
    if not isinstance(currency, str):
        raise ValueError("幣別必須是字串")

    currency = currency.strip().upper()

    if currency not in SUPPORTED_CURRENCIES:
        raise ValueError("不支援此幣別")

    # 5. 檢查分攤成員
    if not isinstance(split_with, list):
        raise ValueError("split_with 必須是 list")

    if len(split_with) == 0:
        raise ValueError("至少需要一位分攤成員")

    clean_split = []

    for member in split_with:
        if not isinstance(member, str) or not member.strip():
            raise ValueError("分攤成員名稱無效")

        clean_split.append(member.strip())

    if len(clean_split) != len(set(clean_split)):
        raise ValueError("分攤成員不能重複")

    for member in clean_split:
        if member not in room["members"]:
            raise ValueError(f"{member} 不在房間成員名單中")

    # 6. 檢查消費用途（可不填）
    clean_description = None

    if description is not None:

        if not isinstance(description, str):
            raise ValueError("消費用途必須是文字")

        clean_description = description.strip()

        if len(clean_description) > MAX_DESCRIPTION_LENGTH:
            raise ValueError(
                f"消費用途不可超過 {MAX_DESCRIPTION_LENGTH} 個字"
            )

        # 空白字串視為沒有填寫用途
        if clean_description == "":
            clean_description = None

    # 7. 判斷分攤模式
    clean_split_amounts = None

    if split_amounts is not None:

        if not isinstance(split_amounts, dict):
            raise ValueError("split_amounts 必須是字典")

        if set(split_amounts.keys()) != set(clean_split):
            raise ValueError(
                "個別分攤金額的成員必須與 split_with 完全一致"
            )

        clean_split_amounts = {}
        split_total = Decimal("0")

        for member in clean_split:

            member_amount = split_amounts[member]

            if type(member_amount) not in (int, float):
                raise ValueError(
                    f"{member} 的分攤金額必須是數字，不能是布林值"
                )

            if not math.isfinite(member_amount) or member_amount <= 0:
                raise ValueError(
                    f"{member} 的分攤金額必須大於 0"
                )

            member_amount_decimal = Decimal(str(member_amount))

            clean_split_amounts[member] = member_amount_decimal
            split_total += member_amount_decimal

        if split_total != amount_decimal:
            raise ValueError(
                f"個別分攤金額加總為 {split_total}，"
                f"但總付款金額為 {amount_decimal}，兩者必須相同"
            )

    # 8. 取得當下匯率
    base_currency = room["base_currency"]

    rate_result = get_exchange_rates()
    rates = rate_result["rates"]

    if currency not in rates:
        raise ValueError(f"目前匯率資料不支援 {currency}")

    if base_currency not in rates:
        raise ValueError(f"目前匯率資料不支援 {base_currency}")

    source_rate = rates[currency]
    base_rate = rates[base_currency]

    exchange_rate = base_rate / source_rate

    # 9. 計算基準幣別總金額
    base_amount = (
        amount_decimal * exchange_rate
    ).quantize(
        CENT,
        rounding=ROUND_HALF_UP
    )

    # 10. 計算每位成員的基準幣別分攤金額
    base_split_amounts = None

    if clean_split_amounts is not None:

        base_split_amounts = {}
        allocated_total = Decimal("0")

        for index, member in enumerate(clean_split):

            if index == len(clean_split) - 1:
                # 最後一人吸收四捨五入產生的尾差
                member_base_amount = base_amount - allocated_total

            else:
                member_base_amount = (
                    clean_split_amounts[member] * exchange_rate
                ).quantize(
                    CENT,
                    rounding=ROUND_HALF_UP
                )

                allocated_total += member_base_amount

            base_split_amounts[member] = str(member_base_amount)

    # 11. 建立消費紀錄
    expense = {
        "expense_id": str(uuid.uuid4()),
        "description": clean_description,
        "payer": payer,
        "amount": float(amount_decimal),
        "unit_price": (
            float(unit_price_decimal)
            if unit_price_decimal is not None
            else None
        ),
        "quantity": (
            float(quantity_decimal)
            if quantity_decimal is not None
            else None
        ),
        "currency": currency,
        "split_with": clean_split,

        "split_mode": (
            "individual" if clean_split_amounts is not None
            else "equal"
        ),

        "split_amounts": (
            {
                member: float(value)
                for member, value in clean_split_amounts.items()
            }
            if clean_split_amounts is not None
            else None
        ),

        "base_split_amounts": base_split_amounts,

        "base_amount": str(base_amount),
        "base_currency": base_currency,
        "exchange_rate": str(exchange_rate),
        "rate_source": rate_result["source"],
        "rate_date": str(rate_result["rate_date"]),
        "rate_fetched_at": str(rate_result["fetched_at"])
    }

    # 12. 儲存消費紀錄（記憶體 + SQLite）
    room["expenses"].append(expense)
    save_room(room)

    return {
        "success": True,
        "message": "消費新增成功！",
        "expense": expense
    }