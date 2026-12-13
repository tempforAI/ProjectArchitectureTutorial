from fastapi import HTTPException


class ApiError(HTTPException):
    """业务异常：状态码 + 说明，FastAPI 会自动转成 {"detail": "..."}，和 Java 版格式一致"""

    def __init__(self, status: int, message: str):
        super().__init__(status_code=status, detail=message)
