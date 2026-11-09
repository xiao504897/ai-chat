
class AppError(Exception):
    """应用级异常基类"""
    pass


class ConfigError(AppError):
    """配置错误异常"""
    pass


class LLMTimeoutError(AppError):
    """模型调用超时异常"""
    pass


class LLMRateLimitError(AppError):
    """模型调用速率限制异常"""
    pass


class LLMUpstreamError(AppError):
    """模型调用上游错误异常"""
    pass