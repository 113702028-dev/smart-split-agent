
from agent.llm_parser import parse_user_request
from core.dispatcher import dispatch_tool


def run_agent(
    user_text,
    active_room_id=None,
    members=None,
    conversation_history=None
):
    try:
        parsed = parse_user_request(
            user_text=user_text,
            active_room_id=active_room_id,
            members=members,
            conversation_history=conversation_history
        )

    except Exception as e:
        return {
            "success": False,
            "stage": "llm_parser",
            "message": f"AI 解析時發生錯誤：{str(e)}",
            "parsed": None,
            "tool_result": None
        }

    if parsed.get("action") == "clarify":
        return {
            "success": True,
            "stage": "clarification",
            "message": parsed.get("message", "請補充更多資訊。"),
            "parsed": parsed,
            "tool_result": None
        }

    tool_name = parsed.get("tool_name")
    arguments = parsed.get("arguments", {})

    room_tools = {"add_expense", "get_balances", "settle_up"}

    if tool_name in room_tools and active_room_id is not None:
        arguments["room_id"] = active_room_id

    tool_result = dispatch_tool(tool_name, arguments)

    if not tool_result["success"]:
        error_message = (
            tool_result.get("error")
            or "、".join(tool_result.get("errors", []))
            or "工具執行失敗。"
        )
    else:
        error_message = parsed.get("message", "操作完成。")

    return {
        "success": tool_result["success"],
        "stage": tool_result["stage"],
        "message": error_message,
        "parsed": parsed,
        "tool_result": tool_result
    }
