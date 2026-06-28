"""
短线精灵 - 实时监控股票异动
监控功能包括：大单买卖、快速拉升、快速下跌、封涨停、封跌停、换手率异常等
"""

import time
import json
import re
from datetime import datetime, time as dt_time
from typing import List, Dict, Optional
import logging

import requests

logger = logging.getLogger(__name__)


class StockRealTimeFetcher:
    """实时行情获取器"""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Referer': 'https://quote.eastmoney.com/',
        })

    def fetch_realtime_quote(self, stock_code: str, market: str = 'sh') -> Dict:
        """
        获取单只股票实时行情

        Args:
            stock_code: 股票代码
            market: 市场标识 ('sh' 或 'sz')

        Returns:
            行情数据字典
        """
        try:
            # 东方财富实时行情接口
            # secid格式: 1.600183 (上海) 或 0.000001 (深圳)
            market_code = '1' if market.upper() == 'SH' else '0'
            secid = f"{market_code}.{stock_code}"

            url = "https://push2.eastmoney.com/api/qt/stock/get"
            params = {
                'secid': secid,
                'fields': 'f57,f58,f105,f106,f107,f108,f109,f110,f59,f60,f43,f44,f45,f46,f47,f48,f49,f50,f51,f52,f53,f54,f55,f56,f111,f112,f113,f114,f115,f116,f117,f118,f119,f120,f121,f122,f123,f124,f125,f126,f127,f128,f129',
            }

            response = self.session.get(url, params=params, timeout=10)
            data = response.json()

            if data.get('data'):
                return self._parse_quote_data(data['data'], stock_code, market)

            logger.warning(f"股票 {stock_code} 未获取到实时行情")
            return {}

        except Exception as e:
            logger.error(f"获取股票 {stock_code} 实时行情失败: {e}")
            return {}

    def fetch_multiple_realtime_quotes(self, stocks: List[Dict]) -> Dict[str, Dict]:
        """
        批量获取多只股票实时行情

        Args:
            stocks: 股票列表，每个元素包含 code, name, market

        Returns:
            股票行情字典
        """
        all_quotes = {}

        for stock in stocks:
            code = stock.get('code', '')
            name = stock.get('name', code)
            market = stock.get('market', 'sh')

            quote = self.fetch_realtime_quote(code, market)
            if quote:
                all_quotes[f"{name}({market}{code})"] = quote

            time.sleep(0.5)

        return all_quotes

    def _parse_quote_data(self, data: Dict, stock_code: str, market: str) -> Dict:
        """解析行情数据 - 东方财富字段需要特殊处理"""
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
        self.config = config or {}
        self._price_history = {}

    def detect_anomalies(self, stock_name: str, quote: Dict, prev_quote: Optional[Dict] = None) -> List[Dict]:
        """
        检测股票异动

        Args:
            stock_name: 股票名称
            quote: 当前行情
            prev_quote: 上一次行情

        Returns:
            异动列表
        """
        anomalies = []

        price = quote.get('price', 0)
        change_percent = quote.get('change_percent', 0)
        volume = quote.get('volume', 0)
        turnover_rate = quote.get('turnover_rate', 0)
        pre_close = quote.get('pre_close', 0)

        if price <= 0 or pre_close <= 0:
            return anomalies

        # 检测涨停
        if self._is_limit_up(change_percent):
            anomalies.append({
                'type': 'limit_up',
                'level': 'high',
                'message': f"{stock_name} 封涨停！涨幅 {change_percent:.2f}%",
                'detail': {
                    'price': price,
                    'change_percent': change_percent,
                }
            })

        # 检测跌停
        if self._is_limit_down(change_percent):
            anomalies.append({
                'type': 'limit_down',
                'level': 'high',
                'message': f"{stock_name} 封跌停！跌幅 {abs(change_percent):.2f}%",
                'detail': {
                    'price': price,
                    'change_percent': change_percent,
                }
            })

        # 检测快速拉升
        if prev_quote:
            rapid_rise = self._detect_rapid_rise(quote, prev_quote)
            if rapid_rise:
                anomalies.append({
                    'type': 'rapid_rise',
                    'level': 'medium',
                    'message': f"{stock_name} 快速拉升！{rapid_rise['time']}分钟内上涨 {rapid_rise['rise_percent']:.2f}%",
                    'detail': rapid_rise,
                })

            # 检测快速下跌
            rapid_fall = self._detect_rapid_fall(quote, prev_quote)
            if rapid_fall:
                anomalies.append({
                    'type': 'rapid_fall',
                    'level': 'medium',
                    'message': f"{stock_name} 快速下跌！{rapid_fall['time']}分钟内下跌 {rapid_fall['fall_percent']:.2f}%",
                    'detail': rapid_fall,
                })

        # 检测大单买入
        buy_anomaly = self._detect_large_buy(quote)
        if buy_anomaly:
            anomalies.append({
                'type': 'large_buy',
                'level': 'medium',
                'message': f"{stock_name} 出现大单买入！金额 {buy_anomaly['amount_str']}",
                'detail': buy_anomaly,
            })

        # 检测大单卖出
        sell_anomaly = self._detect_large_sell(quote)
        if sell_anomaly:
            anomalies.append({
                'type': 'large_sell',
                'level': 'medium',
                'message': f"{stock_name} 出现大单卖出！金额 {sell_anomaly['amount_str']}",
                'detail': sell_anomaly,
            })

        # 检测换手率异常
        turnover_anomaly = self._detect_high_turnover(turnover_rate)
        if turnover_anomaly:
            anomalies.append({
                'type': 'high_turnover',
                'level': 'medium',
                'message': f"{stock_name} 换手率异常！当前 {turnover_rate:.2f}%",
                'detail': {'turnover_rate': turnover_rate},
            })

        # 检测成交量突然放大
        volume_anomaly = self._detect_volume_surge(quote)
        if volume_anomaly:
            anomalies.append({
                'type': 'volume_surge',
                'level': 'medium',
                'message': f"{stock_name} 成交量突然放大！",
                'detail': volume_anomaly,
            })

        # 更新价格历史
        self._update_price_history(stock_name, quote)

        return anomalies

    def _is_limit_up(self, change_percent: float) -> bool:
        """判断是否涨停（约9.9%以上）"""
        return change_percent >= 9.8

    def _is_limit_down(self, change_percent: float) -> bool:
        """判断是否跌停（约-9.9%以下）"""
        return change_percent <= -9.8

    def _detect_rapid_rise(self, current: Dict, prev: Dict) -> Optional[Dict]:
        """检测快速拉升（5分钟内涨幅超3%）"""
        current_price = current.get('price', 0)
        prev_price = prev.get('price', 0)

        if prev_price <= 0 or current_price <= 0:
            return None

        rise_percent = (current_price - prev_price) / prev_price * 100

        if rise_percent >= 3:
            return {
                'rise_percent': rise_percent,
                'time': 5,
                'from_price': prev_price,
                'to_price': current_price,
            }

        return None

    def _detect_rapid_fall(self, current: Dict, prev: Dict) -> Optional[Dict]:
        """检测快速下跌（5分钟内跌幅超3%）"""
        current_price = current.get('price', 0)
        prev_price = prev.get('price', 0)

        if prev_price <= 0 or current_price <= 0:
            return None

        fall_percent = (prev_price - current_price) / prev_price * 100

        if fall_percent >= 3:
            return {
                'fall_percent': fall_percent,
                'time': 5,
                'from_price': prev_price,
                'to_price': current_price,
            }

        return None

    def _detect_large_buy(self, quote: Dict) -> Optional[Dict]:
        """检测大单买入（单笔买入金额超500万）"""
        buy_price = quote.get('buy_price', 0)
        buy_volume = quote.get('buy_volume', 0)

        if buy_price <= 0 or buy_volume <= 0:
            return None

        # 买入金额（元）
        amount = buy_price * buy_volume

        if amount >= 5000000:
            return {
                'amount': amount,
                'amount_str': f"{amount/10000:.2f}万",
                'price': buy_price,
                'volume': buy_volume,
            }

        return None

    def _detect_large_sell(self, quote: Dict) -> Optional[Dict]:
        """检测大单卖出（单笔卖出金额超500万）"""
        sell_price = quote.get('sell_price', 0)
        sell_volume = quote.get('sell_volume', 0)

        if sell_price <= 0 or sell_volume <= 0:
            return None

        amount = sell_price * sell_volume

        if amount >= 5000000:
            return {
                'amount': amount,
                'amount_str': f"{amount/10000:.2f}万",
                'price': sell_price,
                'volume': sell_volume,
            }

        return None

    def _detect_high_turnover(self, turnover_rate: float) -> bool:
        """检测换手率异常（超过15%）"""
        return turnover_rate >= 15

    def _detect_volume_surge(self, quote: Dict) -> Optional[Dict]:
        """检测成交量突然放大（当前成交量超过昨日5日均量的2倍）"""
        volume = quote.get('volume', 0)

        if volume <= 0:
            return None

        stock_name = quote.get('name', '')
        if stock_name not in self._price_history:
            return None

        history = self._price_history[stock_name]
        if len(history) < 5:
            return None

        avg_volume = sum(h.get('volume', 0) for h in history) / len(history)

        if avg_volume > 0 and volume >= avg_volume * 2:
            return {
                'current_volume': volume,
                'avg_volume': avg_volume,
                'ratio': volume / avg_volume,
            }

        return None

    def _update_price_history(self, stock_name: str, quote: Dict):
        """更新价格历史"""
        if stock_name not in self._price_history:
            self._price_history[stock_name] = []

        self._price_history[stock_name].append(quote)

        if len(self._price_history[stock_name]) > 20:
            self._price_history[stock_name] = self._price_history[stock_name][-20:]


class ShortTermSprite:
    """短线精灵主控制器"""

    def __init__(self, config: Dict):
        self.config = config
        self.fetcher = StockRealTimeFetcher()
        self.detector = AnomalyDetector(config.get('anomaly', {}))
        self._prev_quotes = {}
        self._last_push_time = {}

    def monitor(self, stocks: List[Dict], callback=None):
        """
        开始监控股票异动

        Args:
            stocks: 股票列表
            callback: 异动回调函数，接收异常列表
        """
        interval = self.config.get('interval', 5)

        logger.info(f"短线精灵开始监控 {len(stocks)} 只股票，间隔 {interval} 秒")

        try:
            while True:
                # 检查是否在交易时间内
                if not self._is_trading_time():
                    logger.info("当前非交易时间，暂停监控")
                    time.sleep(60)
                    continue

                # 获取实时行情
                quotes = self.fetcher.fetch_multiple_realtime_quotes(stocks)

                # 检测异动
                all_anomalies = []
                for stock_name, quote in quotes.items():
                    prev_quote = self._prev_quotes.get(stock_name)
                    anomalies = self.detector.detect_anomalies(stock_name, quote, prev_quote)

                    for anomaly in anomalies:
                        # 去重：同类型异动1分钟内不重复推送
                        if self._should_push(stock_name, anomaly['type']):
                            all_anomalies.append(anomaly)
                            self._last_push_time[f"{stock_name}_{anomaly['type']}"] = time.time()

                    self._prev_quotes[stock_name] = quote

                # 回调处理
                if all_anomalies and callback:
                    callback(all_anomalies)

                time.sleep(interval)

        except KeyboardInterrupt:
            logger.info("短线精灵监控结束")

    def _is_trading_time(self) -> bool:
        """判断是否在交易时间内"""
        now = datetime.now().time()

        morning_start = dt_time(9, 30)
        morning_end = dt_time(11, 30)
        afternoon_start = dt_time(13, 0)
        afternoon_end = dt_time(15, 0)

        return (morning_start <= now <= morning_end) or (afternoon_start <= now <= afternoon_end)

    def _should_push(self, stock_name: str, anomaly_type: str) -> bool:
        """判断是否应该推送该异动"""
        key = f"{stock_name}_{anomaly_type}"
        last_time = self._last_push_time.get(key, 0)
        return time.time() - last_time >= 60

    def get_monitor_summary(self) -> Dict:
        """获取监控摘要"""
        return {
            'stocks_count': len(self._prev_quotes),
            'monitoring': True,
        }


def format_anomaly_message(anomalies: List[Dict]) -> str:
    """格式化异动消息"""
    if not anomalies:
        return ""

    lines = [f"[短线精灵] {datetime.now().strftime('%H:%M:%S')}"]

    for anomaly in anomalies:
        level = anomaly.get('level', 'medium')
        level_mark = '!!' if level == 'high' else '!'
        lines.append(f"{level_mark} {anomaly['message']}")

    return '\n'.join(lines)


if __name__ == '__main__':
    config = {
        'interval': 5,
    }

    stocks = [
        {'code': '600183', 'name': '生益科技', 'market': 'sh'},
        {'code': '600519', 'name': '贵州茅台', 'market': 'sh'},
        {'code': '000001', 'name': '平安银行', 'market': 'sz'},
    ]

    sprite = ShortTermSprite(config)

    def on_anomaly(anomalies):
        message = format_anomaly_message(anomalies)
        print(message)

    sprite.monitor(stocks, on_anomaly)