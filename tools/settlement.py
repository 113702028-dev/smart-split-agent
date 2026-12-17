
from decimal import Decimal

from tools.room import room_db
from tools.balance import get_balances


CENT = Decimal("0.01")


def settle_up(room_id):
    """
    根據每位成員的淨餘額，產生轉帳結算方案。
    正數代表應收，負數代表應付。
    """

    # 1. 檢查房間是否存在
    if not isinstance(room_id, str) or room_id not in room_db:
        raise ValueError("房間不存在")

    room = room_db[room_id]

    # 2. 檢查房間是否有消費紀錄
    if not room["expenses"]:
        raise ValueError("房間尚無帳務紀錄，無法結算")

    # 3. 取得每位成員的淨餘額
    result = get_balances(room_id)
    balances = result["balances"]

    # 4. 分別整理應收者與應付者
    creditors = []
    debtors = []

    for member, data in balances.items():

        net = Decimal(str(data["net_balance"])).quantize(CENT)

        if net > 0:
            creditors.append({
                "member": member,
                "amount": net
            })

        elif net < 0:
            debtors.append({
                "member": member,
                "amount": -net
            })

    # 5. 檢查總應收與總應付是否一致
    total_credit = sum(
        (person["amount"] for person in creditors),
        Decimal("0.00")
    )

    total_debt = sum(
        (person["amount"] for person in debtors),
        Decimal("0.00")
    )

    if total_credit != total_debt:
        raise ValueError("帳務總額不平衡，無法執行結算")

    # 6. 如果所有人都已經結清
    if total_credit == 0:
        return {
            "success": True,
            "room_name": room["room_name"],
            "base_currency": room["base_currency"],
            "message": "所有成員都已結清，無須轉帳",
            "transfers": [],
            "transfer_count": 0,
            "total_transferred": 0.0
        }

    # 7. 使用貪婪演算法安排轉帳
    transfers = []

    creditor_index = 0
    debtor_index = 0

    while (
        creditor_index < len(creditors)
        and debtor_index < len(debtors)
    ):

        creditor = creditors[creditor_index]
        debtor = debtors[debtor_index]

        # 取應收與應付中較小的金額
        transfer_amount = min(
            creditor["amount"],
            debtor["amount"]
        )

        transfers.append({
            "from": debtor["member"],
            "to": creditor["member"],
            "amount": float(transfer_amount),
            "currency": room["base_currency"]
        })

        # 扣除已轉帳金額
        creditor["amount"] -= transfer_amount
        debtor["amount"] -= transfer_amount

        # 應收者已收足
        if creditor["amount"] == 0:
            creditor_index += 1

        # 應付者已還清
        if debtor["amount"] == 0:
            debtor_index += 1

    # 8. 回傳結算結果
    return {
        "success": True,
        "room_name": room["room_name"],
        "base_currency": room["base_currency"],
        "message": "結算方案產生成功！",
        "transfers": transfers,
        "transfer_count": len(transfers),
        "total_transferred": float(total_debt)
    }
