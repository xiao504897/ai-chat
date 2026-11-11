from app.llm_client import LLMClient
from app.models import ChatMessage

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

        if stream:
            return self._process_stream(history, response)

        else:
            # 非流式
            reply_content = response.choices[0].message.content
            history.append(ChatMessage(role='assistant', content=reply_content))
            return reply_content, response.usage

    def _process_stream(self, history, stream_obj):
        # 处理流式响应，累计文本并最终保存到历史
        collected_content=''
        try:
            for chunk in stream_obj:
                # 安全判断：choices内容可能为空，delta内容可能为空
                if chunk.choices and chunk.choices[0].delta.content:
                    delta = chunk.choices[0].delta.content
                    collected_content += delta
                    yield delta  #逐字产出给上层

        finally:
            # 无论正常结束还是异常，都把已收到的内容存回历史
            if collected_content:
                history.append(ChatMessage(role='assistant', content=collected_content))

    def stream_chat(self,session_id: str, messages: list[ChatMessage]):
        
        """
        处理流式对话，专供 Web SSE 接口调用
        注意：这里我们直接使用前端传来的完整 messages 列表，
        暂不使用内存里的 self.sessions（避免多端冲突，这也是目前主流前端的做法）
        """
        # 1. 调用底层 LLMClient，告诉它我们要流式
        # (假设你 W1 写的 client.chat 在 stream=True 时返回的是原始 Stream 对象)
        response_stream = self.llm_client.chat(messages, stream=True)

        # 2. 遍历流，把每一小块文本 yield 出去
        for chunk in response_stream:
            # if chunk.usage:

            # 必须做非空判断，因为第一个包可能是 role，最后一个包可能是 usage，没有正文
            if chunk.choices and chunk.choices[0].delta.content:
                token = chunk.choices[0].delta.content
                yield token
                
            # (可选) 如果你昨天加上了 include_usage，可以在这里捕获 usage 并打印或记录
            # if hasattr(chunk, 'usage') and chunk.usage:
            #     print(f"\n[Token 消耗]: {chunk.usage.total_tokens}")
