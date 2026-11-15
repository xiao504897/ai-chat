from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import json
import logging
from app.models import Usage, ChatRequest, ChatResponse
from app.exceptions import LLMRateLimitError, LLMTimeoutError, LLMUpstreamError
from app.chat_service import ChatService
from app.dps import get_chat_service
from app.config import settings

app = FastAPI(title='AI chat API', version='0.1.0')
chat_service = ChatService()
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    # allow_origins=["*"],  # 开发阶段允许所有，上线时改成你的域名
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
    max_age=3600,
)

@app.exception_handler(LLMTimeoutError)
async def timeout_handler(request, exc):
    return JSONResponse(status_code=504, content={"detail": str(exc)})

@app.exception_handler(LLMRateLimitError)
async def rate_limit_handler(request, exc):
    return JSONResponse(status_code=429, content={"detail": str(exc)})

@app.exception_handler(LLMUpstreamError)
async def upstream_handler(request, exc):
    return JSONResponse(status_code=502, content={"detail": str(exc)})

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
def chat(
    request: ChatRequest,
    service: ChatService = Depends(get_chat_service)
):
    # no-stream session interface
    # try:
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

    # except LLMRateLimitError as e:
    #     raise HTTPException(status_code=504, detail=str(e))
    # except LLMTimeoutError as e:
    #     raise HTTPException(status_code=429, detail=str(e))
    # except LLMUpstreamError as e:
    #     raise HTTPException(status_code=502, detail=str(e))

@app.post('/chat/stream')
def chat_stream(request: ChatRequest):
    def event_generator():
        last_usage = None
        try:
            for kind, payload in chat_service.stream_chat(
                session_id=request.session_id,
                messages=request.messages
            ):
                if kind == "token":
                    token = payload
                    yield f'data: {json.dumps({"token": token})}\n\n'
                elif kind == "usage":
                    last_usage = payload
            if last_usage is not None:
                yield f'data: {json.dumps({
                    "done": True, 
                    "usage": {
                        "prompt_tokens": last_usage.prompt_tokens,
                        "completion_tokens": last_usage.completion_tokens,
                        "total_tokens": last_usage.total_tokens
                    }
                })
                }\n\n'
            else:
                yield f'data: {json.dumps({'done': True})}\n\n'
        except Exception as e:
            logger.exception(f"Error during streaming chat session {request.session_id}: {e}")
            yield f'data: {json.dumps({'error': str(e)})}\n\n'
        finally:
            logger.info(f"Stream chat session {request.session_id} completed.")

    return StreamingResponse(
        event_generator(),
        media_type='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'X-Accel-Buffering': 'no'
        }
    )
