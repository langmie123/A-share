"""
股票新闻推送项目
每天自动抓取自选股票的最新新闻并推送到指定渠道
"""

import os
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Dict
import logging
import json
import re

import yaml
import requests
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from stock_db import StockDatabase

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class StockNewsConfig:
    """配置文件管理 - 使用SQLite存储股票数据"""

    def __init__(self, config_path: str = None):
        if config_path is None:
            config_path = Path(__file__).parent / "config.yaml"

        self.config_path = Path(config_path)
        self.db = StockDatabase()
        self._load_config()

    def _load_config(self):
        """加载配置文件"""
        if not self.config_path.exists():
            self._create_default_config()

        with open(self.config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self._migrate_stocks_to_db()

    def _migrate_stocks_to_db(self):
        """将YAML中的股票数据迁移到数据库"""
        yaml_stocks = self.config.get('stocks', [])
        db_stocks = self.db.get_stocks()

        db_codes = {(s['code'], s['market']) for s in db_stocks}

        migrated = False
        for stock in yaml_stocks:
            code = stock.get('code', '')
            name = stock.get('name', '')
            market = stock.get('market', 'sh')
            if code and name and (code, market) not in db_codes:
                self.db.add_stock(code, name, market)
                migrated = True

        if migrated:
            logger.info("已将YAML股票数据迁移到数据库")

    def _create_default_config(self):
        """创建默认配置文件"""
        default_config = {
            'stocks': [
                {'code': '000001', 'name': '平安银行', 'market': 'sh'},
                {'code': '600519', 'name': '贵州茅台', 'market': 'sh'},
            ],
            'push': {
                'enabled': True,
                'method': 'console',  # console, email, telegram, dingtalk, feishu
            },
            'schedule': {
                'hour': 8,
                'minute': 30,
            },
            'email': {
                'smtp_host': 'smtp.qq.com',
                'smtp_port': 587,
                'sender': 'your_email@qq.com',
                'password': 'your_app_password',
                'receivers': ['receiver@example.com'],
            },
            'telegram': {
                'bot_token': 'your_bot_token',
                'chat_id': 'your_chat_id',
            },
            'dingtalk': {
                'webhook': 'your_webhook_url',
            },
            'feishu': {
                'webhook': 'your_webhook_url',
            },
            'wechat': {
                'webhook': 'your_wechat_webhook_url',
            },
            'wechat_mp': {
                'app_id': 'your_app_id',
                'app_secret': 'your_app_secret',
                'template_id': 'your_template_id',
                'openids': ['user_openid1', 'user_openid2'],
            },
            'sprite': {
                'interval': 5,
                'enabled': True,
                'large_order_threshold': 5000000,
                'rapid_change_threshold': 3,
                'turnover_threshold': 15,
            },
        }

        with open(self.config_path, 'w', encoding='utf-8') as f:
            yaml.dump(default_config, f, allow_unicode=True)

        logger.info(f"已创建默认配置文件: {self.config_path}")

    def get_stocks(self) -> List[Dict]:
        """获取自选股票列表 - 从数据库读取"""
        db_stocks = self.db.get_stocks()
        return [{'code': s['code'], 'name': s['name'], 'market': s['market']} for s in db_stocks]

    def get_push_config(self) -> Dict:
        """获取推送配置"""
        return self.config.get('push', {})

    def get_schedule(self) -> Dict:
        """获取定时任务配置"""
        return self.config.get('schedule', {})

    def get_email_config(self) -> Dict:
        """获取邮件配置"""
        return self.config.get('email', {})

    def get_telegram_config(self) -> Dict:
        """获取Telegram配置"""
        return self.config.get('telegram', {})

    def get_dingtalk_config(self) -> Dict:
        """获取钉钉配置"""
        return self.config.get('dingtalk', {})

    def get_feishu_config(self) -> Dict:
        """获取飞书配置"""
        return self.config.get('feishu', {})

    def get_wechat_config(self) -> Dict:
        """获取微信配置"""
        return self.config.get('wechat', {})

    def get_wechat_mp_config(self) -> Dict:
        """获取微信公众号配置"""
        return self.config.get('wechat_mp', {})

    def add_stock(self, code: str, name: str, market: str = 'sh') -> bool:
        """添加自选股票 - 写入数据库"""
        return self.db.add_stock(code, name, market)

    def remove_stock(self, code: str, market: str = 'sh') -> bool:
        """移除自选股票 - 从数据库删除"""
        return self.db.remove_stock(code, market)

    def update_stock(self, code: str, name: str, market: str = 'sh') -> bool:
        """更新股票名称 - 更新数据库"""
        return self.db.update_stock(code, name, market)


class StockNewsFetcher:
    """股票新闻抓取器 - 使用东方财富搜索接口"""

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
                "uid": "",
                "keyword": stock_code,
                "type": ["cmsArticleWebOld"],
                "client": "web",
                "clientType": "web",
                "clientVersion": "curr",
                "param": {
                    "cmsArticleWebOld": {
                        "searchScope": "default",
                        "sort": "default",
                        "pageIndex": 1,
                        "pageSize": 10,
                        "preTag": "",
                        "postTag": "",
                    }
                },
            }
            params = {
                "cb": "jQuery35101792940631092459_1764599530165",
                "param": json.dumps(inner_param, ensure_ascii=False),
                "_": str(int(datetime.now().timestamp() * 1000)),
            }
            headers = {
                "accept": "*/*",
                "accept-language": "zh-CN,zh;q=0.9",
                "referer": f"https://so.eastmoney.com/news/s?keyword={stock_code}",
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            }

            response = requests.get(url, params=params, headers=headers, timeout=15)

            if response.status_code != 200:
                logger.error(f"接口状态码: {response.status_code}")
                return self._generate_default_news(stock_code, market)

            text = response.text

            # 解析JSONP格式
            match = re.search(r'jQuery\d+_\d+\((.*)\)', text, re.DOTALL)
            if not match:
                logger.warning(f"无法解析JSONP: {text[:100]}")
                return self._generate_default_news(stock_code, market)

            json_str = match.group(1)
            data = json.loads(json_str)

            news_list = []
            articles = data.get("result", {}).get("cmsArticleWebOld", [])
            for item in articles:
                title = item.get("title", "")
                code = item.get("code", "")
                url = f"http://finance.eastmoney.com/a/{code}.html" if code else ""

                news_list.append({
                    "title": title,
                    "publish_time": item.get("date", ""),
                    "notice_url": url,
                    "source": item.get("mediaName", "东方财富"),
                })

            logger.info(f"获取股票 {stock_code} 的 {len(news_list)} 条新闻")
            return news_list if news_list else self._generate_default_news(stock_code, market)

        except Exception as e:
            logger.error(f"获取股票 {stock_code} 新闻失败: {e}")
            return self._generate_default_news(stock_code, market)

    def _generate_default_news(self, stock_code: str, market: str) -> List[Dict]:
        """生成默认新闻链接"""
        market_code = '1' if market.upper() == 'SH' else '0'
        secid = f"{market_code}.{stock_code}"

        return [{
            'title': f'{stock_code} 最新公告和新闻',
            'publish_time': datetime.now().strftime('%Y-%m-%d'),
            'notice_url': f'https://data.eastmoney.com/notices/stock/{secid}.html',
            'source': '东方财富',
        }]

    def fetch_multiple_stocks_news(self, stocks: List[Dict]) -> Dict[str, List[Dict]]:
        """批量获取多只股票的新闻"""
        all_news = {}

        for stock in stocks:
            code = stock.get('code', '')
            name = stock.get('name', code)
            market = stock.get('market', 'sh')

            news = self.fetch_news(code, market)
            if news:
                all_news[f"{name}({stock['market']}{code})"] = news

        return all_news


class NewsPusher:
    """新闻推送器"""

    def __init__(self, config: StockNewsConfig):
        self.config = config

    def push_to_console(self, news_data: Dict[str, List[Dict]]):
        """输出到控制台"""
        print("\n" + "=" * 60)
        print(f"[股票新闻推送] - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 60)

        if not news_data:
            print("今日暂无相关新闻")
            return

        for stock_name, news_list in news_data.items():
            print(f"\n[股票] {stock_name}")
            print("-" * 50)
            for i, news in enumerate(news_list[:5], 1):  # 每只股票最多5条
                title = news.get('title', '无标题')
                publish_time = news.get('publish_time', '')
                if publish_time:
                    try:
                        # 转换时间戳
                        time_str = datetime.fromtimestamp(
                            int(publish_time) / 1000
                        ).strftime('%m-%d %H:%M')
                    except:
                        time_str = publish_time
                else:
                    time_str = ''

                url = news.get('notice_url', '')
                print(f"  {i}. [{time_str}] {title}")
                if url:
                    print(f"     链接: {url}")

        print("\n" + "=" * 60)

    def push_to_email(self, news_data: Dict[str, List[Dict]]):
        """发送邮件推送"""
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart

        email_config = self.config.get_email_config()

        # 构建邮件内容
        html_content = self._build_html_content(news_data)

        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"📰 股票新闻推送 - {datetime.now().strftime('%Y-%m-%d')}"
        msg['From'] = email_config.get('sender', '')
        msg['To'] = ', '.join(email_config.get('receivers', []))

        msg.attach(MIMEText(html_content, 'html', 'utf-8'))

        try:
            smtp = smtplib.SMTP(email_config['smtp_host'], email_config['smtp_port'])
            smtp.starttls()
            smtp.login(email_config['sender'], email_config['password'])
            smtp.sendmail(
                email_config['sender'],
                email_config['receivers'],
                msg.as_string()
            )
            smtp.quit()
            logger.info("邮件发送成功")
        except Exception as e:
            logger.error(f"邮件发送失败: {e}")

    def push_to_telegram(self, news_data: Dict[str, List[Dict]]):
        """发送Telegram推送"""
        telegram_config = self.config.get_telegram_config()
        bot_token = telegram_config.get('bot_token')
        chat_id = telegram_config.get('chat_id')

        if not bot_token or not chat_id:
            logger.error("Telegram配置不完整")
            return

        # 构建消息内容
        message = self._build_telegram_message(news_data)

        try:
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            data = {
                'chat_id': chat_id,
                'text': message,
                'parse_mode': 'HTML'
            }
            response = requests.post(url, data=data, timeout=10)
            result = response.json()

            if result.get('ok'):
                logger.info("Telegram消息发送成功")
            else:
                logger.error(f"Telegram发送失败: {result}")
        except Exception as e:
            logger.error(f"Telegram发送异常: {e}")

    def push_to_dingtalk(self, news_data: Dict[str, List[Dict]]):
        """发送钉钉推送"""
        dingtalk_config = self.config.get_dingtalk_config()
        webhook = dingtalk_config.get('webhook')

        if not webhook:
            logger.error("钉钉webhook未配置")
            return

        message = self._build_dingtalk_message(news_data)

        try:
            headers = {'Content-Type': 'application/json'}
            response = requests.post(webhook, json=message, headers=headers, timeout=10)
            result = response.json()

            if result.get('errcode') == 0:
                logger.info("钉钉消息发送成功")
            else:
                logger.error(f"钉钉发送失败: {result}")
        except Exception as e:
            logger.error(f"钉钉发送异常: {e}")

    def push_to_feishu(self, news_data: Dict[str, List[Dict]]):
        """发送飞书推送"""
        feishu_config = self.config.get_feishu_config()
        webhook = feishu_config.get('webhook')

        if not webhook:
            logger.error("飞书webhook未配置")
            return

        message = self._build_feishu_message(news_data)

        try:
            headers = {'Content-Type': 'application/json'}
            response = requests.post(webhook, json=message, headers=headers, timeout=10)
            result = response.json()

            if result.get('code') == 0 or result.get('StatusCode') == 0:
                logger.info("飞书消息发送成功")
            else:
                logger.error(f"飞书发送失败: {result}")
        except Exception as e:
            logger.error(f"飞书发送异常: {e}")

    def push_to_wechat(self, news_data: Dict[str, List[Dict]]):
        """发送企业微信推送"""
        wechat_config = self.config.get_wechat_config()
        webhook = wechat_config.get('webhook')

        if not webhook:
            logger.error("企业微信webhook未配置")
            return

        message = self._build_wechat_message(news_data)

        try:
            headers = {'Content-Type': 'application/json'}
            response = requests.post(webhook, json=message, headers=headers, timeout=10)
            result = response.json()

            if result.get('errcode') == 0:
                logger.info("企业微信消息发送成功")
            else:
                logger.error(f"企业微信发送失败: {result}")
        except Exception as e:
            logger.error(f"企业微信发送异常: {e}")

    def push_to_wechat_mp(self, news_data: Dict[str, List[Dict]]):
        """发送微信公众号模板消息推送"""
        mp_config = self.config.get_wechat_mp_config()
        app_id = mp_config.get('app_id')
        app_secret = mp_config.get('app_secret')
        template_id = mp_config.get('template_id')
        openids = mp_config.get('openids', [])

        if not all([app_id, app_secret, template_id, openids]):
            logger.error("微信公众号配置不完整")
            return

        # 获取access_token
        access_token = self._get_wechat_mp_access_token(app_id, app_secret)
        if not access_token:
            return

        # 构建消息内容
        template_data = self._build_wechat_mp_template_data(news_data)

        # 发送给所有用户
        for openid in openids:
            try:
                url = f"https://api.weixin.qq.com/cgi-bin/message/template/send?access_token={access_token}"
                message = {
                    'touser': openid,
                    'template_id': template_id,
                    'data': template_data
                }
                response = requests.post(url, json=message, timeout=10)
                result = response.json()

                if result.get('errcode') == 0:
                    logger.info(f"微信公众号消息发送成功 to {openid}")
                else:
                    logger.error(f"微信公众号发送失败: {result}")
            except Exception as e:
                logger.error(f"微信公众号发送异常: {e}")

    def _get_wechat_mp_access_token(self, app_id: str, app_secret: str) -> str:
        """获取微信公众号access_token"""
        try:
            url = "https://api.weixin.qq.com/cgi-bin/token"
            params = {
                'grant_type': 'client_credential',
                'appid': app_id,
                'secret': app_secret
            }
            response = requests.get(url, params=params, timeout=10)
            result = response.json()

            if 'access_token' in result:
                return result['access_token']
            else:
                logger.error(f"获取access_token失败: {result}")
                return None
        except Exception as e:
            logger.error(f"获取access_token异常: {e}")
            return None

    def _build_wechat_mp_template_data(self, news_data: Dict[str, List[Dict]]) -> Dict:
        """构建微信公众号模板消息数据"""
        # 构建简短的新闻摘要
        news_parts = []
        for stock_name, news_list in list(news_data.items())[:3]:
            title = news_list[0].get('title', '无标题')[:20] if news_list else '无标题'
            news_parts.append(f"{stock_name}: {title}")

        content = '\n'.join(news_parts) if news_parts else '今日暂无相关新闻'

        now = datetime.now()
        return {
            'first': {
                'value': f"📰 股票新闻推送",
                'color': '#173177'
            },
            'keyword1': {
                'value': now.strftime('%Y年%m月%d日 %H:%M'),
                'color': '#173177'
            },
            'keyword2': {
                'value': '自选股票动态',
                'color': '#173177'
            },
            'remark': {
                'value': content,
                'color': '#666666'
            }
        }

    def _build_html_content(self, news_data: Dict[str, List[Dict]]) -> str:
        """构建HTML邮件内容"""
        html = f"""
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{ font-family: Arial, sans-serif; }}
                .header {{ background: #1a73e8; color: white; padding: 20px; text-align: center; }}
                .stock-section {{ margin: 20px 0; padding: 15px; background: #f5f5f5; border-radius: 8px; }}
                .stock-name {{ color: #1a73e8; font-size: 18px; font-weight: bold; margin-bottom: 10px; }}
                .news-item {{ padding: 10px 0; border-bottom: 1px solid #ddd; }}
                .news-title {{ color: #333; }}
                .news-time {{ color: #999; font-size: 12px; }}
                .news-link {{ color: #1a73e8; text-decoration: none; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>📰 股票新闻推送</h1>
                <p>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            </div>
        """

        for stock_name, news_list in news_data.items():
            html += f"""
            <div class="stock-section">
                <div class="stock-name">🏢 {stock_name}</div>
            """
            for news in news_list[:5]:
                title = news.get('title', '无标题')
                url = news.get('notice_url', '#')
                publish_time = news.get('publish_time', '')
                if publish_time:
                    try:
                        time_str = datetime.fromtimestamp(
                            int(publish_time) / 1000
                        ).strftime('%m-%d %H:%M')
                    except:
                        time_str = publish_time
                else:
                    time_str = ''

                html += f"""
                <div class="news-item">
                    <div class="news-title"><a href="{url}" class="news-link">{title}</a></div>
                    <div class="news-time">{time_str}</div>
                </div>
                """

            html += "</div>"

        html += "</body></html>"
        return html

    def _build_telegram_message(self, news_data: Dict[str, List[Dict]]) -> str:
        """构建Telegram消息"""
        lines = [f"📰 <b>股票新闻推送</b>\n{datetime.now().strftime('%Y-%m-%d %H:%M')}\n"]

        for stock_name, news_list in news_data.items():
            lines.append(f"\n🏢 <b>{stock_name}</b>")
            lines.append("-" * 30)
            for i, news in enumerate(news_list[:5], 1):
                title = news.get('title', '无标题')[:50]  # 限制长度
                url = news.get('notice_url', '')
                lines.append(f"{i}. {title}")
                if url:
                    lines.append(f"   🔗 {url}")

        return "\n".join(lines)

    def _build_dingtalk_message(self, news_data: Dict[str, List[Dict]]) -> Dict:
        """构建钉钉消息"""
        content = [f"📰 股票新闻推送\n{datetime.now().strftime('%Y-%m-%d %H:%M')}\n"]

        for stock_name, news_list in news_data.items():
            content.append(f"🏢 {stock_name}")
            for i, news in enumerate(news_list[:3], 1):
                title = news.get('title', '无标题')[:40]
                content.append(f"{i}. {title}")
            content.append("")

        return {
            'msgtype': 'text',
            'text': {'content': '\n'.join(content)}
        }

    def _build_feishu_message(self, news_data: Dict[str, List[Dict]]) -> Dict:
        """构建飞书消息"""
        elements = []

        elements.append({
            'tag': 'markdown',
            'content': f"**📰 股票新闻推送**\n{datetime.now().strftime('%Y-%m-%d %H:%M')}"
        })

        for stock_name, news_list in news_data.items():
            news_text = "\n".join([
                f"• {news.get('title', '无标题')[:40]}"
                for news in news_list[:3]
            ])
            elements.append({
                'tag': 'markdown',
                'content': f"**🏢 {stock_name}**\n{news_text}"
            })

        return {
            'msg_type': 'post',
            'content': {
                'post': {
                    'zh_cn': {
                        'title': '股票新闻推送',
                        'content': [[elem] for elem in elements]
                    }
                }
            }
        }

    def _build_wechat_message(self, news_data: Dict[str, List[Dict]]) -> Dict:
        """构建企业微信消息"""
        content_parts = [f"📰 股票新闻推送\n{datetime.now().strftime('%Y-%m-%d %H:%M')}\n"]

        for stock_name, news_list in news_data.items():
            content_parts.append(f"🏢 {stock_name}")
            for i, news in enumerate(news_list[:3], 1):
                title = news.get('title', '无标题')[:40]
                url = news.get('notice_url', '')
                if url:
                    content_parts.append(f"{i}. {title}\n   {url}")
                else:
                    content_parts.append(f"{i}. {title}")
            content_parts.append("")

        content = "\n".join(content_parts)

        return {
            'msgtype': 'text',
            'text': {'content': content}
        }

    def push(self, news_data: Dict[str, List[Dict]]):
        """根据配置推送新闻"""
        push_config = self.config.get_push_config()

        if not push_config.get('enabled', True):
            logger.info("推送已禁用")
            return

        method = push_config.get('method', 'console')
        logger.info(f"开始推送新闻，使用方式: {method}")

        if method == 'console':
            self.push_to_console(news_data)
        elif method == 'email':
            self.push_to_email(news_data)
        elif method == 'telegram':
            self.push_to_telegram(news_data)
        elif method == 'dingtalk':
            self.push_to_dingtalk(news_data)
        elif method == 'feishu':
            self.push_to_feishu(news_data)
        elif method == 'wechat':
            self.push_to_wechat(news_data)
        elif method == 'wechat_mp':
            self.push_to_wechat_mp(news_data)
        else:
            logger.warning(f"未知的推送方式: {method}")


class StockNewsApp:
    """股票新闻推送应用"""

    def __init__(self):
        self.config = StockNewsConfig()
        self.fetcher = StockNewsFetcher()
        self.pusher = NewsPusher(self.config)

    def run(self):
        """执行一次新闻抓取和推送"""
        logger.info("开始执行股票新闻抓取和推送")

        stocks = self.config.get_stocks()
        if not stocks:
            logger.warning("自选股票列表为空，请编辑 config.yaml 添加股票")
            return

        news_data = self.fetcher.fetch_multiple_stocks_news(stocks)
        self.pusher.push(news_data)

        logger.info("执行完成")

    def run_schedule(self):
        """启动定时调度"""
        schedule_config = self.config.get_schedule()
        hour = schedule_config.get('hour', 8)
        minute = schedule_config.get('minute', 30)

        logger.info(f"启动定时任务，每天 {hour:02d}:{minute:02d} 执行")

        scheduler = BlockingScheduler()
        scheduler.add_job(
            self.run,
            CronTrigger(hour=hour, minute=minute),
            id='stock_news_task',
            replace_existing=True
        )

        try:
            scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            logger.info("定时任务已停止")
            scheduler.shutdown()


def main():
    """主入口"""
    import argparse

    parser = argparse.ArgumentParser(description='股票新闻推送工具')
    parser.add_argument(
        '--mode',
        choices=['once', 'schedule', 'sprite'],
        default='once',
        help='运行模式: once(立即执行一次)、schedule(定时执行)、sprite(短线精灵实时监控)'
    )
    parser.add_argument(
        '--config',
        default=None,
        help='配置文件路径'
    )

    args = parser.parse_args()

    if args.config:
        config = StockNewsConfig(args.config)
    else:
        config = StockNewsConfig()

    if args.mode == 'sprite':
        from short_term_sprite import ShortTermSprite, format_anomaly_message

        sprite_config = config.config.get('sprite', {})

        stocks = config.get_stocks()
        push_config = config.get_push_config()
        pusher = NewsPusher(config)

        def on_anomaly(anomalies):
            message = format_anomaly_message(anomalies)
            print(message)

            if push_config.get('enabled', True):
                method = push_config.get('method', 'console')
                if method == 'console':
                    pass
                elif method == 'wechat':
                    pusher.push_to_wechat({'短线精灵': anomalies})
                elif method == 'dingtalk':
                    pusher.push_to_dingtalk({'短线精灵': anomalies})
                elif method == 'feishu':
                    pusher.push_to_feishu({'短线精灵': anomalies})
                elif method == 'email':
                    pusher.push_to_email({'短线精灵': anomalies})

        sprite = ShortTermSprite(sprite_config)
        sprite.monitor(stocks, on_anomaly)
    else:
        app = StockNewsApp()

        if args.mode == 'schedule':
            app.run_schedule()
        else:
            app.run()


if __name__ == '__main__':
    main()
