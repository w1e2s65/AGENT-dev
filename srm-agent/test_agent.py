import time
import unittest
import requests


BASE_URL = "http://127.0.0.1:8003"

CHAT_URL = BASE_URL + "/api/agent/chat"


class AgentTest(unittest.TestCase):

    # 通用接口请求函数
    def send_request(self, messages):

        start_time = time.perf_counter()

        response = requests.post(
            CHAT_URL,
            json={
                "messages": messages,
                "user_text": messages[-1]["content"]
            },
            timeout=300
        )

        elapsed = time.perf_counter() - start_time

        print(f"\n响应时间：{elapsed:.2f} 秒")

        self.assertEqual(
            response.status_code,
            200,
            response.text
        )

        result = response.json()

        self.assertTrue(result["text"].strip())

        return result

    # 从工具记录提取文档检索结果
    def get_documents(self, result):

        documents = []

        for tool in result["tools"]:

            self.assertTrue(tool["ok"])

            documents.extend(
                tool["result"].get("documents", [])
            )

        return documents

    # 1. 健康检查
    def test_01_health(self):

        response = requests.get(
            BASE_URL + "/health",
            timeout=5
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["status"],
            "running"
        )

    # 2. 普通对话
    def test_02_chat(self):

        result = self.send_request([
            {
                "role": "user",
                "content": "你好"
            }
        ])

        self.assertEqual(result["tools"], [])

    # 3. 关键词查询
    def test_03_keyword_search(self):

        result = self.send_request([
            {
                "role": "user",
                "content": "请查询会议纪要。"
            }
        ])

        documents = self.get_documents(result)

        titles = [
            doc["title"]
            for doc in documents
        ]

        self.assertIn("会议纪要", titles)

    # 4. 向量语义检索
    def test_04_semantic_search(self):

        result = self.send_request([
            {
                "role": "user",
                "content": "请帮我总结开会记录。"
            }
        ])

        documents = self.get_documents(result)

        matched = any(
            doc["title"] == "会议纪要"
            and doc["match_type"] == "semantic"
            for doc in documents
        )

        self.assertTrue(matched)

    # 5. 无匹配文档
    def test_05_not_found(self):

        result = self.send_request([
            {
                "role": "user",
                "content": "请查询培训档案。"
            }
        ])

        self.assertTrue(result["tools"])

        documents = self.get_documents(result)

        self.assertEqual(documents, [])

    # 6. 多轮上下文
    def test_06_context(self):

        result = self.send_request([
            {
                "role": "user",
                "content": "请查询会议纪要。"
            },
            {
                "role": "assistant",
                "content": "已找到会议纪要。"
            },
            {
                "role": "user",
                "content": "那份文档的会议结论是什么？"
            }
        ])

        documents = self.get_documents(result)

        titles = [
            doc["title"]
            for doc in documents
        ]

        self.assertIn("会议纪要", titles)

    # 7. 切换查询对象
    def test_07_change_topic(self):

        result = self.send_request([
            {
                "role": "user",
                "content": "请查询会议纪要。"
            },
            {
                "role": "assistant",
                "content": "已找到会议纪要。"
            },
            {
                "role": "user",
                "content": "现在帮我查询办公通知。"
            }
        ])

        documents = self.get_documents(result)

        titles = [
            doc["title"]
            for doc in documents
        ]

        self.assertIn("办公通知", titles)

        self.assertNotIn("会议纪要", titles)

    # 8. 空对话历史
    def test_08_empty_messages(self):

        response = requests.post(
            CHAT_URL,
            json={
                "messages": [],
                "user_text": "你好"
            },
            timeout=10
        )

        self.assertEqual(response.status_code, 400)

    # 9. 对话内容不一致
    def test_09_message_mismatch(self):

        response = requests.post(
            CHAT_URL,
            json={
                "messages": [
                    {
                        "role": "user",
                        "content": "你好"
                    }
                ],
                "user_text": "查询文档"
            },
            timeout=10
        )

        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":

    unittest.main(verbosity=2)