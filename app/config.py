import os
from dotenv import load_dotenv

load_dotenv()

# app/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    """
    全局配置类，自动从 .env 文件中读取配置
    """
    # 定义配置项及类型，如果缺失 api_key 会直接抛出 ValidationError
    api_key: str = Field(..., description="大模型 API Key")
    base_url: str = Field(default="https://api.deepseek.com/v1", description="大模型接口地址")
    model: str = Field(default="deepseek-flash", description="默认使用的模型名称")
    
    # 限制超时时间和重试次数
    timeout: int = Field(default=30, description="请求超时时间(秒)")
    max_retries: int = Field(default=2, description="最大重试次数")

    # cors白名单字段
    cors_origins: list[str] = Field(default=["http://localhost:5173"], description="allowed origin cors")

    # 告诉 Pydantic 从 .env 文件读取配置，且忽略多余字段
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

# 实例化一个全局配置对象供其他模块使用
settings = Settings()


# --- 自测代码 ---
if __name__ == "__main__":

    print("配置加载成功：")
    print(f"API Key: {settings.api_key}")
    print(f"模型: {settings.model}")
    print(f"接口地址: {settings.base_url}")
    print(f"超时时间: {settings.timeout}秒")