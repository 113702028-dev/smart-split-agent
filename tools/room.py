import uuid

from tools.room_storage import save_room, load_all_rooms


# 支援的貨幣代碼
SUPPORTED_CURRENCIES = {
    "TWD",
    "JPY",
    "USD",
    "EUR",
    "KRW",
    "HKD",
    "CNY",
    "GBP",
}


# 程式啟動時，先從 SQLite 讀回之前建立過的房間
# 其他檔案仍然使用 room_db，所以不需要修改
room_db = load_all_rooms()


def create_room(room_name, members, base_currency="TWD"):
    """
    建立新的分帳房間。

    Parameters:
        room_name (str): 房間名稱
        members (list): 房間成員名單
        base_currency (str): 結算基準幣別

    Returns:
        dict: 建立成功的房間資料
    """

    # 1. 檢查房間名稱
    if not isinstance(room_name, str) or not room_name.strip():
        raise ValueError("房間名稱必須是非空字串")

    # 2. 檢查成員資料型態
    if not isinstance(members, list):
        raise ValueError("members 必須是 list")

    # 3. 至少需要兩位成員
    if len(members) < 2:
        raise ValueError("房間至少需要兩位成員")

    # 4. 檢查每位成員是否為有效字串
    clean_members = []

    for member in members:
        if not isinstance(member, str) or not member.strip():
            raise ValueError("成員名稱必須是非空字串")

        clean_members.append(member.strip())

    # 5. 檢查成員是否重複
    if len(clean_members) != len(set(clean_members)):
        raise ValueError("房間成員不能重複")

    # 6. 檢查基準幣別
    if not isinstance(base_currency, str):
        raise ValueError("幣別必須是字串")

    base_currency = base_currency.strip().upper()

    if base_currency not in SUPPORTED_CURRENCIES:
        raise ValueError("不支援此幣別代碼")

    # 7. 建立唯一房間 ID
    room_id = str(uuid.uuid4())

    # 8. 建立房間資料
    room_data = {
        "room_id": room_id,
        "room_name": room_name.strip(),
        "members": clean_members,
        "base_currency": base_currency,
        "expenses": []
    }

    # 9. 將房間存入記憶體，並同步存進 SQLite
    room_db[room_id] = room_data
    save_room(room_data)

    # 10. 回傳建立結果
    return {
        "success": True,
        "message": "房間建立成功！",
        "room": room_data
    }