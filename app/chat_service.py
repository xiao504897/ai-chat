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


