"""
自定义异常类 - 用于统一的错误处理
"""


class APIError(Exception):
    """API错误基类"""
    
    def __init__(self, message: str, code: int = -1, status_code: int = 400):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(self.message)
    
    def to_dict(self):
        """转换为字典格式"""
        return {
            'code': self.code,
            'message': self.message,
            'status_code': self.status_code
        }


class StockCodeValidationError(APIError):
    """股票代码验证错误"""
    
    def __init__(self, message: str):
        super().__init__(message, code=-2, status_code=400)


class MarketValidationError(APIError):
    """市场标识验证错误"""
    
    def __init__(self, message: str):
        super().__init__(message, code=-3, status_code=400)


class StockNameValidationError(APIError):
    """股票名称验证错误"""
    
    def __init__(self, message: str):
        super().__init__(message, code=-4, status_code=400)


class DatabaseError(APIError):
    """数据库操作错误"""
    
    def __init__(self, message: str):
        super().__init__(message, code=-5, status_code=500)


class NewsFetchError(APIError):
    """新闻获取错误"""
    
    def __init__(self, message: str):
        super().__init__(message, code=-6, status_code=500)


class QuoteFetchError(APIError):
    """行情获取错误"""
    
    def __init__(self, message: str):
        super().__init__(message, code=-7, status_code=500)


class MonitorError(APIError):
    """监控操作错误"""
    
    def __init__(self, message: str):
        super().__init__(message, code=-8, status_code=500)