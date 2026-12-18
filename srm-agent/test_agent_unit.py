import json
import unittest

from unittest.mock import patch

from agent import run_agent, trim_history


# 构造模拟的模型工具调用消息
def make_tool_call(call_id, keyword):

    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                "function": {
                    "name": "search_documents",
                    "arguments": json.dumps({
                        "keyword": keyword
                    })
                }
            }
        ]
    }


class AgentUnitTest(unittest.TestCase):

    # 测试重复工具调用缓存
    @patch("agent.execute_tool")
    @patch("agent.request_llm")
    def test_tool_cache(self, mock_llm, mock_tool):

        mock_llm.side_effect = [
            make_tool_call("call_1", "会议纪要"),
            make_tool_call("call_2", "会议纪要"),
            {
                "role": "assistant",
                "content": "已完成会议纪要查询。"
            }
        ]

        mock_tool.return_value = {
            "found": True,
            "count": 1,
            "documents": []
        }

        result = run_agent([
            {
                "role": "user",
                "content": "请查询会议纪要。"
            }
        ])

        # 相同工具只实际执行一次
        self.assertEqual(mock_tool.call_count, 1)

        self.assertEqual(len(result.tools), 1)

        # 模型共调用三次
        self.assertEqual(mock_llm.call_count, 3)

    # 测试工具调用次数上限
    @patch("agent.execute_tool")
    @patch("agent.request_llm")
    def test_tool_limit(self, mock_llm, mock_tool):

        mock_llm.side_effect = [
            make_tool_call("call_1", "会议纪要"),
            make_tool_call("call_2", "会议纪要"),
            make_tool_call("call_3", "会议纪要"),
            make_tool_call("call_4", "会议纪要")
        ]

        mock_tool.return_value = {
            "found": False,
            "count": 0,
            "documents": []
        }

        result = run_agent([
            {
                "role": "user",
                "content": "查询会议纪要。"
            }
        ])

        self.assertIn("次数上限", result.text)

        self.assertEqual(mock_llm.call_count, 4)

        self.assertEqual(mock_tool.call_count, 1)

    # 测试历史消息截取
    def test_history_limit(self):

        messages = []

        for i in range(10):

            messages.append({
                "role": "user",
                "content": f"用户消息{i}"
            })

            messages.append({
                "role": "assistant",
                "content": f"助手回答{i}"
            })

        messages.append({
            "role": "user",
            "content": "最后一个问题"
        })

        history = trim_history(messages)

        self.assertLessEqual(len(history), 12)

        self.assertEqual(history[0]["role"], "user")

        self.assertEqual(
            history[-1]["content"],
            "最后一个问题"
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)