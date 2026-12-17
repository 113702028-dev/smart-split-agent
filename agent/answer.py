
import json
from groq import Groq
from agent.llm_parser import get_groq_client, MODEL_NAME


ANSWER_PROMPT = """
你是一位親切、清楚且嚴謹的智慧分錢助理。

你的任務是根據 Python 工具實際執行的結果，
向使用者產生繁體中文回覆。

請遵守以下規則：

1. 只能根據工具回傳的資料回答。
2. 不可以自行猜測、捏造或修改金額。
3. 不可以自行計算或修改匯率。
4. 如果工具執行失敗，必須明確告知使用者。
5. 金額、幣別、付款人及分攤成員必須忠實呈現。
6. 使用清楚的條列或表格。
7. 使用繁體中文。
8. 如果資料不足以回答，就明確說明。

請直接輸出適合使用者閱讀的回覆，不要輸出 JSON。
"""


def generate_answer(user_text, tool_result):
    """
    第三階段：
    將 Python 工具執行結果交給 LLM，
    產生自然語言回覆。
    """

    # 避免把失敗結果當成成功結果
    if not isinstance(tool_result, dict):
        return "系統回傳格式異常，無法產生回覆。"

    if not tool_result.get("success"):
        error_message = (
            tool_result.get("error")
            or "、".join(tool_result.get("errors", []))
            or "未知錯誤"
        )
        return f"很抱歉，這次操作沒有成功。\n原因：{error_message}"

    client = get_groq_client()

    payload = {
        "user_request": user_text,
        "tool_name": tool_result.get("tool_name"),
        "actual_result": tool_result.get("result")
    }

    try:
        completion = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": ANSWER_PROMPT
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        payload,
                        ensure_ascii=False,
                        default=str
                    )
                }
            ],
            temperature=0,
            max_completion_tokens=1024
        )

        answer = completion.choices[0].message.content

        if not answer:
            return "操作已完成，但 AI 暫時無法產生文字回覆。"

        return answer.strip()

    except Exception:
        return "操作已完成，但 AI 暫時無法產生文字回覆。請稍後再試。"
