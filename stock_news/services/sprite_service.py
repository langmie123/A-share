"""
短线精灵服务 - 处理实时行情监控和异动检测
"""

import requests
import json
from typing import Dict, List, Optional
from datetime import datetime


class StockRealTimeFetcher:
    """股票实时行情获取器"""

    def fetch_realtime_quote(self, stock_code: str, market: str = 'sh') -> Dict:
        """
        获取单只股票实时行情
        
        Args:
            stock_code: 股票代码 (如 '600183')
            market: 市场 ('sh' 或 'sz')
        
        Returns:
            行情数据字典
        """
        try:
            market_code = '1' if market == 'sh' else '0'
            url = f"http://push2.eastmoney.com/api/qt/stock/get"
            params = {
                'secid': f'{market_code}.{stock_code}',
                'fields': 'f43,f44,f45,f46,f47,f48,f49,f50,f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f112,f113,f114,f115,f117,f118,f119,f120,f121,f122,f123,f124',
                'ut': 'fa5fd1943c7b386f172d6893dbfba10b',
                'fltt': '2',
                'invt': '2'
            }

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Referer': 'http://quote.eastmoney.com/',
            }

            resp = requests.get(url, params=params, headers=headers, timeout=10)
            data = resp.json()

            if data.get('data'):
                return self._parse_quote_data(data['data'], stock_code, market)

            return {}

        except Exception as e:
            print(f'获取行情失败: {e}')
            return {}

    def fetch_multiple_realtime_quotes(self, stocks: List[Dict]) -> Dict[str, Dict]:
        """获取多只股票实时行情"""
        result = {}

        for stock in stocks:
            code = stock.get('code', '')
            name = stock.get('name', '')
            market = stock.get('market', 'sh')

            if not code:
                continue

            key = f'{name}({market.upper()}{code})'
            quote = self.fetch_realtime_quote(code, market)
            if quote:
                result[key] = quote

        return result

    def _parse_quote_data(self, data: Dict, stock_code: str, market: str) -> Dict:
        """解析行情数据"""
        def _parse_price(val):
            if isinstance(val, (int, float)) and val != 0:
                return val / 1000
            return 0

        def _parse_percent(val):
            if isinstance(val, str):
                try:
                    return float(val) / 100
                except:
                    return 0
            elif isinstance(val, (int, float)) and val != 0:
                return val / 100
            return 0

        return {
            'code': stock_code,
            'market': market,
            'name': data.get('f58', '') or data.get('f14', ''),
            'price': _parse_price(data.get('f43')),
            'open': _parse_price(data.get('f46')),
            'pre_close': _parse_price(data.get('f43')) - _parse_price(data.get('f111')),
            'high': _parse_price(data.get('f44')),
            'low': _parse_price(data.get('f45')),
            'volume': data.get('f47', 0) if isinstance(data.get('f47'), (int, float)) else 0,
            'amount': data.get('f48', 0) if isinstance(data.get('f48'), (int, float)) else 0,
            'change': _parse_price(data.get('f111')),
            'change_percent': _parse_percent(data.get('f112')),
            'turnover_rate': _parse_percent(data.get('f50')),
            'buy_price': _parse_price(data.get('f51')),
            'buy_volume': data.get('f49', 0) if isinstance(data.get('f49'), (int, float)) else 0,
            'sell_price': _parse_price(data.get('f52')),
            'sell_volume': data.get('f53', 0) if isinstance(data.get('f53'), (int, float)) else 0,
            'update_time': str(data.get('f124', '')) if data.get('f124') else '',
            'time': str(data.get('f124', '')) if data.get('f124') else '',
        }


class AnomalyDetector:
    """异动检测器"""

    def __init__(self, config: Dict = None):
        # 从配置文件读取阈值参数
        self.config = config or {}
        sprite_config = self.config.get('sprite', {})
        
        self.large_order_threshold = sprite_config.get('large_order_threshold', 5000000)
        self.rapid_change_threshold = sprite_config.get('rapid_change_threshold', 3)
        self.turnover_threshold = sprite_config.get('turnover_threshold', 15)

    def detect_anomalies(self, stock_name: str, quote: Dict, prev_quote: Optional[Dict]) -> List[Dict]:
        """检测异动"""
        anomalies = []

        if not quote or quote.get('price', 0) == 0:
            return anomalies

        change_percent = quote.get('change_percent', 0) * 100

        # 封涨停/封跌停
        if change_percent >= 9.8:
            anomalies.append({
                'type': 'limit_up',
                'level': 'high',
                'message': f'{stock_name} 封涨停！涨幅 {change_percent:.2f}%'
            })
        elif change_percent <= -9.8:
            anomalies.append({
                'type': 'limit_down',
                'level': 'high',
                'message': f'{stock_name} 封跌停！跌幅 {abs(change_percent):.2f}%'
            })

        # 快速拉升/下跌 (需要对比前一时刻)
        if prev_quote:
            prev_change = prev_quote.get('change_percent', 0)
            if change_percent - prev_change >= self.rapid_change_threshold:
                anomalies.append({
                    'type': 'rapid_rise',
                    'level': 'medium',
                    'message': f'{stock_name} 快速拉升！{prev_change*100:.2f}% -> {change_percent:.2f}%'
                })
            elif prev_change - change_percent >= self.rapid_change_threshold:
                anomalies.append({
                    'type': 'rapid_fall',
                    'level': 'medium',
                    'message': f'{stock_name} 快速下跌！{prev_change*100:.2f}% -> {change_percent:.2f}%'
                })

        # 大单买卖检测
        amount = quote.get('amount', 0)
        if amount >= self.large_order_threshold:
            buy_vol = quote.get('buy_volume', 0)
            sell_vol = quote.get('sell_volume', 0)
            if buy_vol > sell_vol * 1.5:
                anomalies.append({
                    'type': 'large_buy',
                    'level': 'high',
                    'message': f'{stock_name} 大单买入！成交额 {amount/100000000:.2f}亿'
                })
            elif sell_vol > buy_vol * 1.5:
                anomalies.append({
                    'type': 'large_sell',
                    'level': 'high',
                    'message': f'{stock_name} 大单卖出！成交额 {amount/100000000:.2f}亿'
                })

        # 换手率异常
        turnover_rate = quote.get('turnover_rate', 0) * 100
        if turnover_rate >= self.turnover_threshold:
            anomalies.append({
                'type': 'high_turnover',
                'level': 'medium',
                'message': f'{stock_name} 换手率异常！{turnover_rate:.2f}%'
            })

        return anomalies


class SpriteService:
    """短线精灵服务"""

    def __init__(self, config: Dict = None):
        self.fetcher = StockRealTimeFetcher()
        self.detector = AnomalyDetector(config)  # 传入完整配置对象

    def get_realtime_quotes(self, stocks: List[Dict]) -> Dict[str, Dict]:
        """获取实时行情"""
        return self.fetcher.fetch_multiple_realtime_quotes(stocks)

    def get_single_quote(self, stock_code: str, market: str = 'sh') -> Dict:
        """获取单只股票行情"""
        return self.fetcher.fetch_realtime_quote(stock_code, market)

    def detect_anomalies(self, stock_name: str, quote: Dict, prev_quote: Optional[Dict]) -> List[Dict]:
        """检测异动"""
        return self.detector.detect_anomalies(stock_name, quote, prev_quote)