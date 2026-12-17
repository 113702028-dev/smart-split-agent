import streamlit as st
import pandas as pd

from tools.room import room_db
from agent.agent import run_agent
from agent.answer import generate_answer
from core.dispatcher import dispatch_tool
from tools.chat_storage import (
    initialize_chat_db,
    save_message,
    load_messages
)


# -------------------------
# 初始化聊天資料庫
# -------------------------

initialize_chat_db()


# -------------------------
# 顯示用的小工具
# -------------------------

CURRENCY_SYMBOLS = {
    "TWD": "NT$",
    "JPY": "¥",
    "USD": "US$",
    "EUR": "€",
    "KRW": "₩",
    "HKD": "HK$",
    "CNY": "CN¥",
    "GBP": "£",
}


def format_money(value, currency):
    """把金額整理成一般人看得懂的文字，例如 ¥3,000。"""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "-"

    symbol = CURRENCY_SYMBOLS.get(currency, f"{currency} ")

    if number == int(number):
        return f"{symbol}{int(number):,}"

    return f"{symbol}{number:,.2f}"


def build_expense_table(expenses):
    """把消費紀錄整理成給使用者看的中文表格。"""
    rows = []

    for expense in expenses:

        description = expense.get("description")

        split_mode = expense.get("split_mode", "equal")

        rows.append({
            "消費項目": description or "（未填寫用途）",
            "付款人": expense.get("payer", "-"),
            "金額": format_money(
                expense.get("amount"),
                expense.get("currency", "")
            ),
            "折合基準幣別": format_money(
                expense.get("base_amount"),
                expense.get("base_currency", "")
            ),
            "分攤成員": "、".join(expense.get("split_with", [])),
            "分攤方式": (
                "個別金額" if split_mode == "individual"
                else "平均分攤"
            ),
        })

    return pd.DataFrame(rows)


# -------------------------
# 網頁基本設定
# -------------------------

st.set_page_config(
    page_title="智慧分錢助理",
    page_icon="💰",
    layout="wide"
)

st.title("💰 智慧分錢與團體帳務隨身助理")
st.caption("用自然語言記帳，讓團體分帳更簡單。")


# -------------------------
# Session State
# -------------------------

if "active_room_id" not in st.session_state:
    st.session_state.active_room_id = st.query_params.get("room_id")

if "messages" not in st.session_state:
    st.session_state.messages = []

if "messages_loaded_room_id" not in st.session_state:
    st.session_state.messages_loaded_room_id = None


# -------------------------
# 側邊欄：建立房間
# -------------------------

st.sidebar.header("🏠 房間管理")

with st.sidebar.form("create_room_form"):

    room_name = st.text_input("房間名稱")

    members_text = st.text_input(
        "成員名稱",
        placeholder="例如：小明,小美,小華"
    )

    base_currency = st.selectbox(
        "基準幣別",
        ["TWD", "JPY", "USD", "EUR"]
    )

    submitted = st.form_submit_button("建立房間")

    if submitted:

        normalized_text = (
            members_text
            .replace("，", ",")
            .replace("、", ",")
        )

        members_input = [
            name.strip()
            for name in normalized_text.split(",")
            if name.strip()
        ]

        result = dispatch_tool(
            "create_room",
            {
                "room_name": room_name,
                "members": members_input,
                "base_currency": base_currency
            }
        )

        if result["success"]:

            room_data = result["result"]["room"]
            new_room_id = room_data["room_id"]

            st.session_state.active_room_id = new_room_id
            st.session_state.messages = []
            st.session_state.messages_loaded_room_id = new_room_id

            # 將房間 ID 存入網址，方便重新整理後恢復
            st.query_params["room_id"] = new_room_id

            st.sidebar.success("房間建立成功！")

        else:

            error_message = (
                result.get("error")
                or "、".join(result.get("errors", []))
                or "建立房間失敗。"
            )

            st.sidebar.error(error_message)


# -------------------------
# 側邊欄：選擇既有房間
# -------------------------

if room_db:

    st.sidebar.divider()
    st.sidebar.subheader("📂 選擇既有房間")

    room_ids = list(room_db.keys())

    def format_room(room_id):
        saved_room = room_db[room_id]
        return (
            f"{saved_room['room_name']}"
            f"（{'、'.join(saved_room['members'])}）"
        )

    current_room_id = st.session_state.active_room_id

    default_index = (
        room_ids.index(current_room_id)
        if current_room_id in room_ids
        else None
    )

    selected_room_id = st.sidebar.selectbox(
        "已建立的房間",
        room_ids,
        index=default_index,
        format_func=format_room,
        placeholder="請選擇房間"
    )

    if (
        selected_room_id
        and selected_room_id != st.session_state.active_room_id
    ):
        st.session_state.active_room_id = selected_room_id
        st.query_params["room_id"] = selected_room_id
        st.rerun()


# -------------------------
# 恢復目前房間
# -------------------------

active_room_id = st.session_state.active_room_id

if active_room_id and active_room_id in room_db:

    room = room_db[active_room_id]
    members = room["members"]
    base_currency = room["base_currency"]

    # 如果尚未載入此房間的聊天紀錄，就從 SQLite 讀取
    if st.session_state.messages_loaded_room_id != active_room_id:

        st.session_state.messages = load_messages(active_room_id)

        st.session_state.messages_loaded_room_id = active_room_id

    st.sidebar.divider()
    st.sidebar.success(f"目前房間：{room['room_name']}")
    st.sidebar.write(f"成員：{'、'.join(members)}")
    st.sidebar.write(f"基準幣別：{base_currency}")

else:

    members = []
    base_currency = "TWD"

    st.info("請先從左側建立房間，或選擇既有的房間。")

    if active_room_id:
        st.warning(
            "找不到網址中指定的房間，可能已被刪除。"
            "請從左側選擇其他房間，或建立新的房間。"
        )


# -------------------------
# AI 聊天區
# -------------------------

st.subheader("💬 AI 帳務助理")

if active_room_id and active_room_id in room_db:

    # 顯示歷史聊天紀錄
    for message in st.session_state.messages:

        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_input = st.chat_input(
        "例如：小明幫大家付了晚餐 3000 日圓，但小美沒吃"
    )

    if user_input:

        # 1. 顯示並儲存使用者訊息
        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })

        save_message(
            active_room_id,
            "user",
            user_input
        )

        with st.chat_message("user"):
            st.markdown(user_input)

        # 2. 執行 AI Agent
        with st.chat_message("assistant"):

            with st.spinner("AI 正在處理帳務..."):

                result = run_agent(
                    user_text=user_input,
                    active_room_id=active_room_id,
                    members=members,
                    conversation_history=st.session_state.messages[:-1]
                )

                if result["stage"] == "clarification":

                    answer = result["message"]

                elif not result["success"]:

                    answer = result["message"]

                else:

                    answer = generate_answer(
                        user_text=user_input,
                        tool_result=result["tool_result"]
                    )

                st.markdown(answer)

        # 3. 顯示並儲存 AI 回覆
        st.session_state.messages.append({
            "role": "assistant",
            "content": answer
        })

        save_message(
            active_room_id,
            "assistant",
            answer
        )


# -------------------------
# 帳務查詢區
# -------------------------

st.divider()
st.subheader("📊 帳務總覽")

if active_room_id and active_room_id in room_db:

    col1, col2 = st.columns(2)

    # -------------------------
    # 餘額查詢
    # -------------------------

    with col1:

        if st.button("📊 查詢目前餘額", use_container_width=True):

            balance_result = dispatch_tool(
                "get_balances",
                {"room_id": active_room_id}
            )

            if balance_result["success"]:

                balances = balance_result["result"]

                st.write("### 成員餘額")

                balance_data = balances.get("balances", {})

                rows = []

                for name, data in balance_data.items():

                    net = float(data.get("net_balance", 0))

                    if net > 0:
                        status = "應收款"
                    elif net < 0:
                        status = "應付款"
                    else:
                        status = "已結清"

                    rows.append({
                        "成員": name,
                        "已付款": float(data.get("paid", 0)),
                        "應負擔": float(data.get("share", 0)),
                        "淨餘額": net,
                        "狀態": status
                    })

                if rows:

                    df_balance = pd.DataFrame(rows)

                    st.dataframe(
                        df_balance,
                        use_container_width=True,
                        hide_index=True
                    )

                    st.caption(
                        "淨餘額為正代表應收款；負數代表應付款。"
                    )

                else:

                    st.info("目前尚無餘額資料。")

            else:

                st.error("餘額查詢失敗，請稍後再試。")

    # -------------------------
    # 結算方案
    # -------------------------

    with col2:

        if st.button("💸 產生結算方案", use_container_width=True):

            settlement_result = dispatch_tool(
                "settle_up",
                {"room_id": active_room_id}
            )

            if settlement_result["success"]:

                settlement = settlement_result["result"]

                st.write("### 💸 最終結算方案")

                transfers = settlement.get(
                    "transfers",
                    settlement.get("settlements", [])
                )

                if transfers:

                    for transfer in transfers:

                        payer = transfer.get(
                            "from",
                            transfer.get("payer", "未知")
                        )

                        receiver = transfer.get(
                            "to",
                            transfer.get("receiver", "未知")
                        )

                        amount = transfer.get("amount", 0)

                        st.success(
                            f"**{payer}** → **{receiver}**："
                            f"{amount} {base_currency}"
                        )

                elif settlement.get("message"):

                    st.info(settlement["message"])

                else:

                    st.info("目前沒有需要執行的轉帳。")

            else:

                st.error("結算方案產生失敗，請稍後再試。")

    # -------------------------
    # 消費紀錄
    # -------------------------

    st.divider()
    st.subheader("🧾 消費紀錄")

    expenses = room_db[active_room_id].get("expenses", [])

    if expenses:

        st.dataframe(
            build_expense_table(expenses),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("目前還沒有任何消費紀錄。")