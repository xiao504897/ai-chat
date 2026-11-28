import logging
import time
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    OpenAI, Stream, 
)
from openai.types.chat import ChatCompletionChunk, ChatCompletion
from typing import Union

from app.config import settings
from app.models import ChatMessage
from app.exceptions import LLMTimeoutError, LLMRateLimitError, LLMUpstreamError

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self):
        # self.model = model
        # self.base_url = base_url
        # self.api_key = api_key
        self.client = OpenAI(
            base_url=settings.base_url,
            api_key=settings.api_key,
            timeout=settings.timeout,
            max_retries=settings.max_retries,
        )
    def chat(self, messages: list[ChatMessage], stream: bool = False) -> Union[ChatCompletion, Stream[ChatCompletionChunk]]:
        """调用模型接口，把 SDK 的原始响应直接返回。

        Args:
            messages: 已组装好的对话历史（role/content）。
            stream: True 返回 chunk 迭代器（需自行解析）；False 返回完整 ChatCompletion。

        Raises:
            LLMTimeoutError: 请求超时（SDK 已按 max_retries 重试过）。
            LLMRateLimitError: 上游返回 429。
            LLMUpstreamError: 其余 HTTP 状态错误，或 DNS/TCP 连接失败。
        """
        # 把Pydantic对象转成dict格式，因为api需要dict
        formatted_messages=[{"role": msg.role, "content": msg.content} for msg in messages]

        try:
            # 发起请求
            response = self.client.chat.completions.create(
                model=settings.model,
                messages=formatted_messages,
                stream=stream,
                stream_options={"include_usage": True} if stream else None,
            )
            # content = response.choices[0].message.content
            # return content or ""
            return response
        except APITimeoutError as e:
            raise LLMTimeoutError(f'request timeout, had retryed {settings.max_retries} times') from e        
        except APIStatusError as e:
            logger.error(f"{e.status_code}")
            if e.status_code == 429:
                raise LLMRateLimitError('model rate limit, please try again later') from e
            raise LLMUpstreamError(f'model api error: HTTP {e.status_code}') from e
        
        except APIConnectionError as e:
            raise LLMUpstreamError(f'model upstream error: {e}') from e

if __name__ == "__main__":
    client = LLMClient()
    msgs = [ChatMessage(role="user", content="introduct yourself to me")]
    print('model using ...')
    try:
        # 目前先测非流式
        response = client.chat(msgs, stream=False)
        print('\n model response:', response.choices[0].message.content)
        print('\n token usage:', response.usage.total_tokens)
        # # 测试流式
        # response = client.chat(msgs, stream=True)
        # for chunk in response:
        #     if chunk.choices and chunk.choices[0].delta.content:
        #         print(chunk, end='\n', flush=True)
        #     if chunk.usage:
        #         print('\n token usage:', chunk)
    except Exception as e:
        print(f'\n [catch customed error]: {type(e).__name__} - {e}')