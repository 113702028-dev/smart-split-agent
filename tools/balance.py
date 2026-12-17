
from decimal import Decimal, ROUND_HALF_UP

from tools.room import room_db
from tools.currency import convert_to_base


CENT = Decimal("0.01")


def get_balances(room_id):
    """
    計算房間內每位成員的淨應收與淨應付金額。

    Net Balance = Paid - Share

    正數：應收
    負數：應付
    零：無須支付

    支援：
    1. 平均分攤
    2. 個別金額分攤
    """

    # 1. 檢查房間是否存在
    if not isinstance(room_id, str) or room_id not in room_db:
        raise ValueError("房間不存在")

    room = room_db[room_id]

    members = room["members"]
    base_currency = room["base_currency"]

    # 2. 初始化付款與分攤金額
    paid = {
        member: Decimal("0.00")
        for member in members
    }

    share = {
        member: Decimal("0.00")
        for member in members
    }

    # 3. 逐筆讀取消費紀錄
    for expense in room["expenses"]:

        payer = expense["payer"]
        split_with = expense["split_with"]

        if payer not in paid:
            raise ValueError(f"帳目付款人 {payer} 不在房間成員中")

        if not isinstance(split_with, list) or not split_with:
            raise ValueError("帳目的分攤成員資料不正確")

        for member in split_with:
            if member not in share:
                raise ValueError(f"分攤成員 {member} 不在房間成員中")

        # 4. 取得記帳當下的基準幣別金額
        if "base_amount" in expense:

            converted_amount = Decimal(
                str(expense["base_amount"])
            )

        else:
            # 舊帳相容：沒有保存換算金額時才重新換算
            converted_amount = Decimal(
                str(
                    convert_to_base(
                        expense["amount"],
                        expense["currency"],
                        base_currency
                    )
                )
            ).quantize(
                CENT,
                rounding=ROUND_HALF_UP
            )

        if not converted_amount.is_finite() or converted_amount <= 0:
            raise ValueError("消費紀錄的換算金額不正確")

        # 5. 記錄付款金額
        paid[payer] += converted_amount

        # 6. 判斷分攤模式
        split_mode = expense.get("split_mode", "equal")

        if split_mode == "individual":

            base_split_amounts = expense.get("base_split_amounts")

            if not isinstance(base_split_amounts, dict):
                raise ValueError("個別分攤帳目缺少基準幣別分攤金額")

            if set(base_split_amounts.keys()) != set(split_with):
                raise ValueError("個別分攤金額與分攤成員不一致")

            individual_total = Decimal("0.00")

            for member in split_with:

                member_share = Decimal(
                    str(base_split_amounts[member])
                )

                if not member_share.is_finite() or member_share < 0:
                    raise ValueError(
                        f"{member} 的分攤金額不正確"
                    )

                share[member] += member_share
                individual_total += member_share

            # 確保個別分攤總額等於這筆消費的基準幣別總額
            if individual_total != converted_amount:
                raise ValueError(
                    "個別分攤金額加總與消費總額不一致"
                )

        elif split_mode == "equal":

            # 7. 原本的平均分攤邏輯
            number_of_people = len(split_with)

            each_share = (
                converted_amount / number_of_people
            ).quantize(
                CENT,
                rounding=ROUND_HALF_UP
            )

            allocated = Decimal("0.00")

            for index, member in enumerate(split_with):

                if index == number_of_people - 1:
                    member_share = converted_amount - allocated

                else:
                    member_share = each_share
                    allocated += member_share

                share[member] += member_share

        else:
            raise ValueError(f"不支援的分攤模式：{split_mode}")

    # 8. 計算每個人的淨餘額
    balances = {}

    for member in members:

        net_balance = paid[member] - share[member]

        balances[member] = {
            "paid": float(paid[member]),
            "share": float(share[member]),
            "net_balance": float(net_balance),
            "status": (
                "應收" if net_balance > 0
                else "應付" if net_balance < 0
                else "結清"
            )
        }

    # 9. 驗證總付款與總分攤
    total_paid = sum(paid.values(), Decimal("0.00"))
    total_share = sum(share.values(), Decimal("0.00"))

    # 10. 回傳結果
    return {
        "success": True,
        "room_name": room["room_name"],
        "base_currency": base_currency,
        "balances": balances,
        "total_paid": float(total_paid),
        "total_share": float(total_share),
        "is_balanced": total_paid == total_share
    }
