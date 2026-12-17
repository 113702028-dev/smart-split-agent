
import os
import json

from groq import Groq
from agent.prompts import ROUTING_PROMPT


def get_groq_client():
    api_key = os.getenv("GROQ_API")

    if not api_key:
        raise RuntimeError("找不到 GROQ_API，請檢查環境變數")

    return Groq(api_key=api_key)


MODEL_NAME = "openai/gpt-oss-120b"


def parse_user_request(
    user_text,
    active_room_id=None,
    members=None,
    conversation_history=None
):
    """
    將使用者的自然語言轉換成結構化 JSON。
    支援多輪對話，保留前面提供的資訊。
    """

    if not isinstance(user_text, str) or not user_text.strip():
        return {
            "action": "clarify",
            "tool_name": None,
            "arguments": {},
            "message": "請先輸入你想執行的帳務操作。"
        }

    # 房間資訊
    context = {
        "active_room_id": active_room_id,
        "members": members
    }

    # 多輪對話補充規則
    conversation_instruction = """
你必須理解完整的多輪對話，而不只是最新一則訊息。

規則：
1. 使用者最新訊息可能是在回答你上一輪提出的問題。
2. 如果使用者只回答「新台幣」、「TWD」、「300元」等，
   必須結合前面的對話理解，不可以當成全新的操作。
3. 保留目前尚未完成的帳務任務中，使用者已經提供的資訊。
4. 不要重複詢問已經明確提供的資料。
5. 如果必要資訊仍然不足，使用 clarify 追問缺少的欄位。
6. 不可以自行捏造金額、付款人、幣別或成員。
7. 不可以自行計算總金額。需要加總時，應交由 Python 處理。
8. 不可以把不同筆已完成的帳務操作混在一起。
9. 只有在必要參數完整時，才能呼叫工具。
10. 最終仍然只能輸出符合原本 JSON 格式的結果。
"""

    # 建立對話訊息
    messages = [
        {
            "role": "system",
            "content": ROUTING_PROMPT + "\n\n" + conversation_instruction
        },
        {
            "role": "system",
            "content": (
                "目前系統提供的房間資訊：\n"
                + json.dumps(context, ensure_ascii=False)
            )
        }
    ]

    # 加入最近的對話歷史
    if isinstance(conversation_history, list):

        for item in conversation_history[-10:]:

            if not isinstance(item, dict):
                continue

            role = item.get("role")
            content = item.get("content")

            if role not in ("user", "assistant"):
                continue

            if not isinstance(content, str) or not content.strip():
                continue

            messages.append({
                "role": role,
                "content": content
            })

    # 加入最新訊息
    messages.append({
        "role": "user",
        "content": user_text
    })

    # 呼叫 Groq
    client = get_groq_client()

    completion = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        response_format={"type": "json_object"},
        temperature=0,
        max_completion_tokens=1024
    )

    response_text = completion.choices[0].message.content

    # 解析 JSON
    try:
        result = json.loads(response_text)

    except (json.JSONDecodeError, TypeError):
        return {
            "action": "clarify",
            "tool_name": None,
            "arguments": {},
            "message": "AI 回傳格式異常，請重新描述需求。"
        }

    if not isinstance(result, dict):
        return {
            "action": "clarify",
            "tool_name": None,
            "arguments": {},
            "message": "AI 回傳資料格式不正確。"
        }

    action = result.get("action")
    tool_name = result.get("tool_name")
    arguments = result.get("arguments")
    message = result.get("message")

    if action == "clarify":
        return {
            "action": "clarify",
            "tool_name": None,
            "arguments": {},
            "message": str(message or "請補充更多資訊。")
        }

    if action != "tool_call":
        return {
            "action": "clarify",
            "tool_name": None,
            "arguments": {},
            "message": "AI 無法辨識這項操作，請重新描述。"
        }

    allowed_tools = {
        "create_room",
        "add_expense",
        "get_balances",
        "settle_up",
        "convert_currency"
    }

    if tool_name not in allowed_tools:
        return {
            "action": "clarify",
            "tool_name": None,
            "arguments": {},
            "message": "AI 選擇了不支援的工具，請重新描述。"
        }

    if not isinstance(arguments, dict):
        return {
            "action": "clarify",
            "tool_name": None,
            "arguments": {},
            "message": "AI 回傳的參數格式不正確。"
        }

    return {
        "action": "tool_call",
        "tool_name": tool_name,
        "arguments": arguments,
        "message": str(message or "已完成需求解析。")
    }
