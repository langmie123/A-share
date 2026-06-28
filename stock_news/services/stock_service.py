"""
股票服务 - 处理股票相关业务逻辑
"""

from typing import List, Dict
from models.config import StockConfig
from models.database import StockDatabase


class StockService:
    """股票服务"""

    def __init__(self):
        self.config = StockConfig()
        self.db = StockDatabase()

    def get_all_stocks(self) -> List[Dict]:
        """获取所有自选股票"""
        return self.config.get_stocks()

    def add_stock(self, code: str, name: str, market: str = 'sh') -> bool:
        """添加自选股票"""
        return self.config.add_stock(code, name, market)

    def remove_stock(self, code: str, market: str = 'sh') -> bool:
        """移除自选股票"""
        return self.config.remove_stock(code, market)

    def update_stock(self, code: str, name: str, market: str = 'sh') -> bool:
        """更新股票名称"""
        return self.config.update_stock(code, name, market)

    def get_stock_by_code(self, code: str, market: str = 'sh') -> Dict:
        """获取单只股票信息"""
        return self.db.get_stock_by_code(code, market)