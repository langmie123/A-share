import sqlite3
import os
from typing import List, Dict, Optional
from datetime import datetime


class StockDatabase:
    """SQLite数据库管理器 - 存储自选股票数据"""

    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stock_data.db')
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """初始化数据库表"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stocks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                name TEXT NOT NULL,
                market TEXT NOT NULL DEFAULT 'sh',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(code, market)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS news (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                stock_code TEXT NOT NULL,
                stock_market TEXT NOT NULL,
                title TEXT NOT NULL,
                source TEXT,
                publish_time TEXT,
                notice_url TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(stock_code, stock_market) REFERENCES stocks(code, market)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS anomalies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                stock_name TEXT NOT NULL,
                type TEXT NOT NULL,
                level TEXT NOT NULL,
                message TEXT NOT NULL,
                time TEXT NOT NULL
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT NOT NULL UNIQUE,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        ''')

        conn.commit()
        conn.close()

    def _get_time(self):
        """获取当前时间字符串"""
        return datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    def add_stock(self, code: str, name: str, market: str = 'sh') -> bool:
        """添加自选股票"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                INSERT INTO stocks (code, name, market, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (code, name, market, self._get_time(), self._get_time()))

            conn.commit()
            conn.close()
            return True
        except sqlite3.IntegrityError:
            return False
        except Exception as e:
            print(f'添加股票失败: {e}')
            return False

    def remove_stock(self, code: str, market: str = 'sh') -> bool:
        """移除自选股票"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                DELETE FROM stocks WHERE code = ? AND market = ?
            ''', (code, market))

            affected = cursor.rowcount
            conn.commit()
            conn.close()
            return affected > 0
        except Exception as e:
            print(f'删除股票失败: {e}')
            return False

    def update_stock(self, code: str, name: str, market: str = 'sh') -> bool:
        """更新股票名称"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                UPDATE stocks SET name = ?, updated_at = ? WHERE code = ? AND market = ?
            ''', (name, self._get_time(), code, market))

            affected = cursor.rowcount
            conn.commit()
            conn.close()
            return affected > 0
        except Exception as e:
            print(f'更新股票失败: {e}')
            return False

    def get_stocks(self) -> List[Dict]:
        """获取所有自选股票"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                SELECT id, code, name, market, created_at, updated_at FROM stocks ORDER BY id
            ''')

            result = []
            for row in cursor.fetchall():
                result.append({
                    'id': row[0],
                    'code': row[1],
                    'name': row[2],
                    'market': row[3],
                    'created_at': row[4],
                    'updated_at': row[5],
                })

            conn.close()
            return result
        except Exception as e:
            print(f'获取股票列表失败: {e}')
            return []

    def get_stock_by_code(self, code: str, market: str = 'sh') -> Optional[Dict]:
        """根据代码获取股票"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                SELECT id, code, name, market, created_at, updated_at 
                FROM stocks WHERE code = ? AND market = ?
            ''', (code, market))

            row = cursor.fetchone()
            conn.close()

            if row:
                return {
                    'id': row[0],
                    'code': row[1],
                    'name': row[2],
                    'market': row[3],
                    'created_at': row[4],
                    'updated_at': row[5],
                }
            return None
        except Exception as e:
            print(f'获取股票失败: {e}')
            return None

    def add_news(self, stock_code: str, stock_market: str, title: str, 
                 source: str = '', publish_time: str = '', notice_url: str = '') -> int:
        """添加新闻记录"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                INSERT INTO news (stock_code, stock_market, title, source, 
                                  publish_time, notice_url, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (stock_code, stock_market, title, source, publish_time, notice_url, self._get_time()))

            conn.commit()
            conn.close()
            return cursor.lastrowid
        except Exception as e:
            print(f'添加新闻失败: {e}')
            return 0

    def get_news(self, stock_code: str, stock_market: str = 'sh', limit: int = 10) -> List[Dict]:
        """获取股票新闻"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                SELECT id, title, source, publish_time, notice_url, created_at
                FROM news WHERE stock_code = ? AND stock_market = ?
                ORDER BY created_at DESC LIMIT ?
            ''', (stock_code, stock_market, limit))

            result = []
            for row in cursor.fetchall():
                result.append({
                    'id': row[0],
                    'title': row[1],
                    'source': row[2],
                    'publish_time': row[3],
                    'notice_url': row[4],
                    'created_at': row[5],
                })

            conn.close()
            return result
        except Exception as e:
            print(f'获取新闻失败: {e}')
            return []

    def add_anomaly(self, stock_name: str, anomaly_type: str, level: str, message: str) -> int:
        """添加异动记录"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                INSERT INTO anomalies (stock_name, type, level, message, time)
                VALUES (?, ?, ?, ?, ?)
            ''', (stock_name, anomaly_type, level, message, self._get_time()))

            conn.commit()
            conn.close()
            return cursor.lastrowid
        except Exception as e:
            print(f'添加异动失败: {e}')
            return 0

    def get_anomalies(self, limit: int = 50) -> List[Dict]:
        """获取异动记录"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                SELECT id, stock_name, type, level, message, time
                FROM anomalies ORDER BY time DESC LIMIT ?
            ''', (limit,))

            result = []
            for row in cursor.fetchall():
                result.append({
                    'id': row[0],
                    'stock': row[1],
                    'type': row[2],
                    'level': row[3],
                    'message': row[4],
                    'time': row[5],
                })

            conn.close()
            return result
        except Exception as e:
            print(f'获取异动记录失败: {e}')
            return []

    def clear_anomalies(self):
        """清空异动记录"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('DELETE FROM anomalies')
            conn.commit()
            conn.close()
        except Exception as e:
            print(f'清空异动失败: {e}')

    def get_config(self, key: str, default: str = '') -> str:
        """获取配置值"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('SELECT value FROM config WHERE key = ?', (key,))
            row = cursor.fetchone()
            conn.close()

            return row[0] if row else default
        except Exception as e:
            print(f'获取配置失败: {e}')
            return default

    def set_config(self, key: str, value: str):
        """设置配置值"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                INSERT OR REPLACE INTO config (key, value, updated_at)
                VALUES (?, ?, ?)
            ''', (key, value, self._get_time()))

            conn.commit()
            conn.close()
        except Exception as e:
            print(f'设置配置失败: {e}')

    def migrate_from_yaml(self, yaml_data: List[Dict]):
        """从YAML配置迁移股票数据"""
        for stock in yaml_data:
            code = stock.get('code', '')
            name = stock.get('name', '')
            market = stock.get('market', 'sh')
            if code and name:
                self.add_stock(code, name, market)


if __name__ == '__main__':
    db = StockDatabase()

    print('测试添加股票...')
    db.add_stock('600183', '生益科技', 'sh')
    db.add_stock('000001', '平安银行', 'sh')
    db.add_stock('600519', '贵州茅台', 'sh')

    print('测试获取股票...')
    stocks = db.get_stocks()
    for s in stocks:
        print(f"  {s['code']} - {s['name']} ({s['market']})")

    print('测试添加新闻...')
    db.add_news('600183', 'sh', '生益科技发布年报', '东方财富', '2024-01-15', 'http://example.com')

    print('测试获取新闻...')
    news = db.get_news('600183', 'sh')
    for n in news:
        print(f"  {n['title']} - {n['source']}")

    print('测试添加异动...')
    db.add_anomaly('生益科技', 'limit_up', 'high', '封涨停')

    print('测试获取异动...')
    anomalies = db.get_anomalies()
    for a in anomalies:
        print(f"  {a['time']} - {a['stock']} - {a['type']}")

    print('测试删除股票...')
    db.remove_stock('600183', 'sh')
    stocks = db.get_stocks()
    print(f'剩余股票: {len(stocks)}')

    print('测试完成!')