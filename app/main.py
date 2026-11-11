from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
import json
from app.models import Usage, ChatRequest, ChatResponse
from app.exceptions import LLMRateLimitError, LLMTimeoutError, LLMUpstreamError
from app.chat_service import ChatService

app = FastAPI(title='AI chat API', version='0.1.0')
chat_service = ChatService()

@app.get('/')
def root():
    return {
        'message': 'AI chat API is running',
    }

@app.get('/echo/{item_id}')
def echo(item_id: int, q: str = 'default'):
    return {
        'item_id': item_id,
        'q': q,
        'item_type': type(item_id).__name__
    }

@app.post('/chat', response_model=ChatResponse)
def chat(request: ChatRequest):
    # no-stream session interface
    try:
        # 注意：W1 的 ChatService.chat 在非流式时返回 (reply_content, usage)
        context, usage = chat_service.chat(
            session_id=request.session_id,
            user_input=request.messages[-1].content,
            stream=False
        )

        return ChatResponse(
            content=context,
            usage=Usage(
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                total_tokens=usage.total_tokens if usage else 0
            ),
        )

    except LLMRateLimitError as e:
        raise HTTPException(status_code=504, detail=str(e))
    except LLMTimeoutError as e:
        raise HTTPException(status_code=429, detail=str(e))
    except LLMUpstreamError as e:
        raise HTTPException(status_code=502, detail=str(e))

@app.post('/chat/stream')
def chat_stream(request: ChatRequest, req: Request):
    def event_generater():
        
        for token in chat_service.stream_chat(
            session_id=request.session_id,
            messages=request.messages
        ):

        # SSE ,
            yield f'data: {json.dumps({'token': token})}\n\n'
        yield f'data: {json.dumps({'token': token})}\n\n'

    return StreamingResponse(
        event_generater(),
        media_type='text/event-stream',
        headers={
            'Cache-Contral': 'no-cache',
            'connection': 'keep-alive',
            'X-accel-Buffering': 'no'
        }
    )
