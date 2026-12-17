import math
from decimal import Decimal

from tools.room import SUPPORTED_CURRENCIES
from tools.expense import MAX_DESCRIPTION_LENGTH


# 每個工具允許接收的參數
ALLOWED_ARGUMENTS = {
    "create_room": {
        "room_name", "members", "base_currency"
    },
    "add_expense": {
        "room_id", "payer", "amount",
        "currency", "split_with", "split_amounts",
        "description", "unit_price", "quantity"
    },
    "get_balances": {
        "room_id"
    },
    "settle_up": {
        "room_id"
    },
    "convert_currency": {
        "amount", "from_currency", "to_currency"
    }
}


# 每個工具必要的參數
# 注意：add_expense 的 amount 改為「總額，或單價加數量」二選一，
# 所以不放在這裡，而是在下方另外檢查。
REQUIRED_ARGUMENTS = {
    "create_room": ["room_name", "members"],
    "add_expense": [
        "room_id", "payer",
        "currency", "split_with"
    ],
    "get_balances": ["room_id"],
    "settle_up": ["room_id"],
    "convert_currency": [
        "amount", "from_currency", "to_currency"
    ]
}


def _is_valid_positive_number(value):
    """是大於 0 的有限數字，且不是布林值。"""
    return (
        type(value) in (int, float)
        and math.isfinite(value)
        and value > 0
    )


def validate_tool_request(tool_name, arguments):
    """
    在工具執行前檢查工具名稱與參數是否合法。
    支援平均分攤、個別金額分攤，以及單價 × 數量。
    """

    errors = []

    # 1. 檢查工具名稱
    if not isinstance(tool_name, str):
        return {
            "success": False,
            "errors": ["工具名稱必須是字串"]
        }

    if tool_name not in ALLOWED_ARGUMENTS:
        return {
            "success": False,
            "errors": [f"不允許使用此工具：{tool_name}"]
        }

    # 2. 檢查參數格式
    if not isinstance(arguments, dict):
        return {
            "success": False,
            "errors": ["工具參數必須是字典"]
        }

    # 3. 檢查必要參數
    required = REQUIRED_ARGUMENTS[tool_name]

    for key in required:
        if key not in arguments:
            errors.append(f"缺少必要參數：{key}")

    # 4. 檢查額外參數
    allowed = ALLOWED_ARGUMENTS[tool_name]

    for key in arguments:
        if key not in allowed:
            errors.append(f"不允許的參數：{key}")

    if errors:
        return {
            "success": False,
            "errors": errors
        }

    # 5. 檢查貨幣換算的金額
    if tool_name == "convert_currency":

        amount = arguments["amount"]

        if type(amount) not in (int, float):
            errors.append("金額必須是數字，不能是布林值")

        elif not math.isfinite(amount) or amount <= 0:
            errors.append("金額必須是大於 0 的有限數值")

    # 6. 檢查建立房間
    if tool_name == "create_room":

        room_name = arguments["room_name"]
        members = arguments["members"]
        currency = arguments.get("base_currency", "TWD")

        if not isinstance(room_name, str) or not room_name.strip():
            errors.append("房間名稱必須是非空字串")

        if not isinstance(members, list):
            errors.append("成員名單必須是 list")

        else:
            if len(members) < 2:
                errors.append("房間至少需要兩位成員")

            if any(
                not isinstance(member, str) or not member.strip()
                for member in members
            ):
                errors.append("成員名稱必須是非空字串")

            elif len(members) != len(set(members)):
                errors.append("成員名稱不能重複")

        if not isinstance(currency, str):
            errors.append("基準幣別必須是字串")

        elif currency.strip().upper() not in SUPPORTED_CURRENCIES:
            errors.append("不支援此基準幣別")

    # 7. 檢查新增消費
    if tool_name == "add_expense":

        if not isinstance(arguments["room_id"], str):
            errors.append("room_id 必須是字串")

        if (
            not isinstance(arguments["payer"], str)
            or not arguments["payer"].strip()
        ):
            errors.append("付款人名稱無效")

        if not isinstance(arguments["currency"], str):
            errors.append("消費幣別必須是字串")

        elif arguments["currency"].strip().upper() not in SUPPORTED_CURRENCIES:
            errors.append("不支援此消費幣別")

        split_with = arguments["split_with"]

        if not isinstance(split_with, list):
            errors.append("split_with 必須是 list")

        else:
            if len(split_with) == 0:
                errors.append("至少需要一位分攤成員")

            if any(
                not isinstance(member, str) or not member.strip()
                for member in split_with
            ):
                errors.append("分攤成員名稱無效")

            elif len(split_with) != len(set(split_with)):
                errors.append("分攤成員不能重複")

        # 檢查消費用途（選填）
        description = arguments.get("description")

        if description is not None:

            if not isinstance(description, str):
                errors.append("消費用途必須是文字")

            elif len(description.strip()) > MAX_DESCRIPTION_LENGTH:
                errors.append(
                    f"消費用途不可超過 {MAX_DESCRIPTION_LENGTH} 個字"
                )

        # 檢查消費金額：總額，或單價 × 數量
        amount = arguments.get("amount")
        unit_price = arguments.get("unit_price")
        quantity = arguments.get("quantity")

        has_amount = amount is not None
        has_unit_price = unit_price is not None
        has_quantity = quantity is not None

        amount_ok = False
        price_ok = False

        if has_amount:

            if type(amount) not in (int, float):
                errors.append("金額必須是數字，不能是布林值")

            elif not math.isfinite(amount) or amount <= 0:
                errors.append("金額必須是大於 0 的有限數值")

            else:
                amount_ok = True

        if has_unit_price != has_quantity:
            errors.append("單價與數量必須同時提供")

        elif has_unit_price and has_quantity:

            if type(unit_price) not in (int, float):
                errors.append("單價必須是數字，不能是布林值")

            elif not _is_valid_positive_number(unit_price):
                errors.append("單價必須是大於 0 的有限數值")

            if type(quantity) not in (int, float):
                errors.append("數量必須是數字，不能是布林值")

            elif not _is_valid_positive_number(quantity):
                errors.append("數量必須是大於 0 的有限數值")

            if (
                _is_valid_positive_number(unit_price)
                and _is_valid_positive_number(quantity)
            ):
                price_ok = True

        if not has_amount and not has_unit_price and not has_quantity:
            errors.append("必須提供總金額，或同時提供單價與數量")

        # 由 Python 決定實際總額
        effective_total = None

        if price_ok:
            calculated_total = (
                Decimal(str(unit_price)) * Decimal(str(quantity))
            )

            if amount_ok:

                if Decimal(str(amount)) != calculated_total:
                    errors.append(
                        f"單價 {unit_price} × 數量 {quantity} "
                        f"= {calculated_total}，"
                        f"但提供的總金額為 {amount}，兩者必須相同"
                    )

                effective_total = Decimal(str(amount))

            else:
                effective_total = calculated_total

        elif amount_ok and not has_unit_price and not has_quantity:
            effective_total = Decimal(str(amount))

        # 8. 檢查個別分攤金額
        split_amounts = arguments.get("split_amounts")

        if split_amounts is not None:

            if not isinstance(split_amounts, dict):
                errors.append("split_amounts 必須是字典")

            elif isinstance(split_with, list):

                if set(split_amounts.keys()) != set(split_with):
                    errors.append(
                        "個別分攤金額的成員必須與 split_with 完全一致"
                    )

                split_total = Decimal("0")

                for member, member_amount in split_amounts.items():

                    if not isinstance(member, str) or not member.strip():
                        errors.append("個別分攤成員名稱無效")
                        continue

                    if type(member_amount) not in (int, float):
                        errors.append(
                            f"{member} 的分攤金額必須是數字，不能是布林值"
                        )
                        continue

                    if (
                        not math.isfinite(member_amount)
                        or member_amount <= 0
                    ):
                        errors.append(
                            f"{member} 的分攤金額必須是大於 0 的有限數值"
                        )
                        continue

                    split_total += Decimal(str(member_amount))

                if (
                    effective_total is not None
                    and split_total != effective_total
                ):
                    errors.append(
                        f"個別分攤金額加總為 {split_total}，"
                        f"但總付款金額為 {effective_total}，兩者必須相同"
                    )

    # 9. 檢查房間 ID
    if tool_name in ["get_balances", "settle_up"]:
        if not isinstance(arguments["room_id"], str):
            errors.append("room_id 必須是字串")

    # 10. 檢查貨幣換算幣別
    if tool_name == "convert_currency":

        for key in ["from_currency", "to_currency"]:

            currency = arguments[key]

            if not isinstance(currency, str):
                errors.append(f"{key} 必須是字串")

            elif currency.strip().upper() not in SUPPORTED_CURRENCIES:
                errors.append(f"不支援的幣別：{currency}")

    # 11. 回傳檢查結果
    return {
        "success": len(errors) == 0,
        "errors": errors,
        "arguments": arguments if not errors else None
    }