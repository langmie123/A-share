"""
配置模型 - 管理应用配置
"""

import os
from pathlib import Path
from typing import List, Dict
import yaml
import logging

from models.database import StockDatabase

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class StockConfig:
    """配置文件管理 - 使用SQLite存储股票数据"""

    def __init__(self, config_path: str = None):
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config.yaml"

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
                'method': 'console',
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

        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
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

    def get_sprite_config(self) -> Dict:
        """获取短线精灵配置"""
        return self.config.get('sprite', {})
    
    def get_logging_config(self) -> Dict:
        """获取日志配置"""
        return self.config.get('logging', {
            'level': 'INFO',
            'max_size': 10,
            'backup_count': 5
        })

    def add_stock(self, code: str, name: str, market: str = 'sh') -> bool:
        """添加自选股票 - 写入数据库"""
        return self.db.add_stock(code, name, market)

    def remove_stock(self, code: str, market: str = 'sh') -> bool:
        """移除自选股票 - 从数据库删除"""
        return self.db.remove_stock(code, market)

    def update_stock(self, code: str, name: str, market: str = 'sh') -> bool:
        """更新股票名称 - 更新数据库"""
        return self.db.update_stock(code, name, market)