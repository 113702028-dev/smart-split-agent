
from tools.room import create_room
from tools.expense import add_expense
from tools.balance import get_balances
from tools.settlement import settle_up
from tools.currency import convert_currency

from core.guardrails import validate_tool_request


# 工具名稱與 Python 函式的對應表
TOOL_MAP = {
    "create_room": create_room,
    "add_expense": add_expense,
    "get_balances": get_balances,
    "settle_up": settle_up,
    "convert_currency": convert_currency
}


def dispatch_tool(tool_name, arguments):
    """
    工具調度器：
    1. 先執行 Guardrails 安全檢查
    2. 通過後才呼叫對應 Python 工具
    3. 回傳工具執行結果
    """

    # 第一階段：安全檢查
    validation = validate_tool_request(
        tool_name,
        arguments
    )

    # 未通過安全檢查，不執行工具
    if not validation["success"]:
        return {
            "success": False,
            "stage": "guardrails",
            "tool_name": tool_name,
            "errors": validation["errors"]
        }

    # 第二階段：呼叫 Python 工具
    try:
        result = TOOL_MAP[tool_name](**validation["arguments"])

        return {
            "success": True,
            "stage": "execution",
            "tool_name": tool_name,
            "result": result
        }

    except (ValueError, TypeError) as e:
        return {
            "success": False,
            "stage": "execution",
            "tool_name": tool_name,
            "error": str(e)
        }

    except Exception as e:
        # 避免未預期錯誤直接中斷整個 Agent
        return {
            "success": False,
            "stage": "execution",
            "tool_name": tool_name,
            "error": f"工具執行時發生未預期錯誤：{str(e)}"
        }
