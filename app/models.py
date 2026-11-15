# app/models.py
from pydantic import BaseModel, Field
from typing import Literal, Optional

class ChatMessage(BaseModel):
    """单条对话消息"""
    role: Literal["system", "user", "assistant"] = Field(..., description="角色：系统/用户/助手")
    content: str = Field(..., description="消息内容")

class Usage(BaseModel):
    """Token 消耗统计"""
    prompt_tokens: int = Field(default=0, description="输入消耗的 Token 数")
    completion_tokens: int = Field(default=0, description="输出消耗的 Token 数")
    total_tokens: int = Field(default=0, description="总 Token 数")

class ChatRequest(BaseModel):
    """客户端发来的请求模型"""
    session_id: str = Field(default="default", description="会话 ID")
    messages: list[ChatMessage] = Field(..., min_length=1, description="对话历史列表")
    stream: bool = Field(default=False, description="是否流式输出")

class ChatResponse(BaseModel):
    """返回给客户端的响应模型"""
    content: str = Field(..., description="模型回复内容")
    usage: Optional[Usage] = Field(default=None, description="Token 消耗统计")