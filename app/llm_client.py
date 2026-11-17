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
        """调用模型，返回文本回答。
        """
        # 把Pydantic对象转成dict格式，因为api需要dict
        formatted_messages=[{"role": msg.role, "content": msg.content} for msg in messages]
        retries=0

        kwarg["stream_options"] = {"include_usage": True} if stream else None
        while retries<=settings.max_retries:
            try:
                # 发起请求
                response = self.client.chat.completions.create(
                    model=settings.model,
                    messages=formatted_messages,
                    stream=stream,
                    **kwarg
                )
                # content = response.choices[0].message.content
                # return content or ""
                return response
            except APITimeoutError as e:
                logger.warning(f'model request timeout, prepare the {retries + 1}th retry')
                retries += 1
                if retries >= settings.max_retries:
                    raise LLMTimeoutError(f'request timeout, had retryed {settings.max_retries} times') from e
                time.sleep(1*retries)  # 每次重试间隔增加1秒
            
            except APIStatusError as e:
                raise LLMRateLimitError('model rate limit, please try again later') from e
            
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