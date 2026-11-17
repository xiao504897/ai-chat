from app.llm_client import LLMClient
from app.models import ChatMessage, Usage

class ChatService:
    def __init__(self):
        self.llm_client = LLMClient()
        self.sessions: dict[str, list[ChatMessage]] = {}
        self.max_history = 20

    def chat(self, session_id: str, user_input: str, stream: bool = False):
        # 1 获取或创建绘画历史
        if session_id not in self.sessions:
            self.sessions[session_id] = []
        history = self.sessions[session_id]

        # 2 添加用户消息
        history.append(ChatMessage(role='user', content=user_input))

        # 3 上下文裁剪：如果太长，裁剪掉最早的几条，保留最近的
        if len(history) > self.max_history:
            history[:] = history[-self.max_history:]

        # 4 调用LLM
        response = self.llm_client.chat(history, stream=stream)

        reply_content = response.choices[0].message.content
        history.append(ChatMessage(role='assistant', content=reply_content))
        return reply_content, response.usage

    def stream_chat(self,session_id: str, messages: list[ChatMessage]):
        
        """
        处理流式对话，专供 Web SSE 接口调用
        注意：这里我们直接使用前端传来的完整 messages 列表，
        """
        

        # 1 获取或创建会话历史
        if session_id not in self.sessions:
            self.sessions[session_id] = []
        history = self.sessions[session_id]

        # 2 添加用户消息
        history.append(ChatMessage(role='user', content=messages[-1].content))

        # 3 上下文裁剪：如果太长，裁剪掉最早的几条，保留最近的
        if len(history) > self.max_history:
            history[:] = history[-self.max_history:]

        # 1. 调用底层 LLMClient，告诉它我们要流式
        # (假设你 W1 写的 client.chat 在 stream=True 时返回的是原始 Stream 对象)
        response_stream = self.llm_client.chat(history, stream=True)

        # 2. 遍历流，把每一小块文本 yield 出去
        content = ''
        for chunk in response_stream:

            # 必须做非空判断，因为第一个包可能是 role，最后一个包可能是 usage，没有正文
            if chunk.choices and chunk.choices[0].delta.content:
                token = chunk.choices[0].delta.content
                content += token
                yield ("token", token)

            if chunk.usage is not None:
                yield ("usage", chunk.usage)
        # 3. 最后把 assistant 的完整回复也加到 history 里
        history.append(ChatMessage(role='assistant', content=content))
        print(f"history after streaming chat: {history}")
            
if __name__ == "__main__":
    service = ChatService()
    session_id = "test_session"
    while True:
        user_input = input("User: ")
        if user_input.lower() == "exit":
            break
        # print("=== Non-streaming chat ===")
        # reply, usage = service.chat(session_id, user_input, stream=False)
        # print(f"Reply: {reply}")
        # print(f"Usage: {usage}")
        # print(f"history:{service.chat.history}")

        print("\n=== Streaming chat ===")
        last_usage = None
        for kind, payload in service.stream_chat(session_id, [ChatMessage(role="user", content=user_input)]):
            if kind == "token":
                print(payload, end='', flush=True)
            elif kind == "usage":
                last_usage = payload

        if last_usage is not None:
            print(f"\n[Token 消耗]: {last_usage.total_tokens, last_usage.prompt_tokens, last_usage.completion_tokens}")
            # if usage:
            #     print(f"\n[Token 消耗]: {usage.total_tokens, usage.prompt_tokens, usage.completion_tokens}")
        