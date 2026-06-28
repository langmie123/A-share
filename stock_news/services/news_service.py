"""
新闻服务 - 处理股票新闻抓取业务逻辑
"""

import requests
import re
import json
from typing import List, Dict
from models.config import StockConfig


class NewsService:
    """股票新闻服务"""

    def __init__(self):
        self.config = StockConfig()

    def fetch_news(self, stock_code: str, market: str = 'sh') -> List[Dict]:
        """
        获取指定股票的新闻
        
        Args:
            stock_code: 股票代码 (如 '000001')
            market: 市场标识 ('sh' 或 'sz')
        
        Returns:
            新闻列表
        """
        try:
            url = "https://search-api-web.eastmoney.com/search/jsonp"
            inner_param = {
                "param": json.dumps({
                    "uid": "",
                    "keyword": stock_code,
                    "type": ["cmsArticleWeb"],
                    "client": "web",
                    "clientType": "web",
                    "clientVersion": "curr",
                    "param": {
                        "cmsArticleWeb": {
                            "searchScope": "default",
                            "sort": "default",
                            "pageIndex": 1,
                            "pageSize": 10,
                            "preTag": "<em>",
                            "postTag": "</em>"
                        }
                    }
                }, separators=(',', ':'))
            }

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Referer': 'https://so.eastmoney.com/',
            }

            resp = requests.get(url, params=inner_param, headers=headers, timeout=10)
            resp.encoding = 'utf-8'

            text = resp.text
            text = text.strip('()][')

            data = json.loads(text)
            result = data.get('result', {})

            hits = result.get('hits', {}).get('hits', [])

            news_list = []
            for item in hits:
                source = item.get('_source', {})
                title = source.get('title', '')
                title = re.sub(r'<[^>]+>', '', title)

                news_list.append({
                    'title': title,
                    'source': source.get('source', ''),
                    'publish_time': source.get('publishedAt', ''),
                    'notice_url': source.get('url', ''),
                })

            return news_list

        except Exception as e:
            print(f'获取新闻失败: {e}')
            return []

    def fetch_multiple_stocks_news(self, stocks: List[Dict]) -> Dict[str, List[Dict]]:
        """
        获取多只股票的新闻
        
        Args:
            stocks: 股票列表 [{'code': '600183', 'name': '生益科技', 'market': 'sh'}]
        
        Returns:
            {股票名称: [新闻列表]}
        """
        result = {}

        for stock in stocks:
            code = stock.get('code', '')
            name = stock.get('name', '')
            market = stock.get('market', 'sh')

            if not code or not name:
                continue

            news_list = self.fetch_news(code, market)
            key = f'{name}({market.upper()}{code})'
            result[key] = news_list

        return result