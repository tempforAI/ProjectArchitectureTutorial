class ApiError(Exception):
    """业务错误：HTTP 状态码 + 一句中文说明。统一返回 {"error": "..."}，和 Java 版一致"""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
