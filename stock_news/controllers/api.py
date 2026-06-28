"""
API控制器 - 处理所有HTTP请求
"""

import threading
import time
from datetime import datetime
from flask import jsonify, request, send_from_directory

from controllers import api_bp
from services import StockService, NewsService, SpriteService
from models.config import StockConfig
from utils.validators import validate_stock_code, validate_market, validate_stock_name, infer_market_from_code
from utils.exceptions import (
    StockCodeValidationError,
    MarketValidationError,
    StockNameValidationError,
    APIError,
    MonitorError
)
from utils.logger import get_logger
from utils.middleware import api_response


logger = get_logger(__name__)

# 全局状态
_anomaly_history = []
_quote_history = {}
_monitor_running = False
_monitor_thread = None

# 初始化服务
stock_service = StockService()
news_service = NewsService()
config = StockConfig()
sprite_service = SpriteService(config.config)  # 传入完整配置


def _init_services():
    """初始化服务（延迟导入避免循环依赖）"""
    global stock_service, news_service, sprite_service, config
    stock_service = StockService()
    news_service = NewsService()
    sprite_service = SpriteService()
    config = StockConfig()


def _monitor_loop():
    """监控循环"""
    global _monitor_running, _anomaly_history, _quote_history

    stocks = config.get_stocks()
    interval = config.get_sprite_config().get('interval', 5)

    while _monitor_running:
        quotes = sprite_service.get_realtime_quotes(stocks)

        for stock_name, quote in quotes.items():
            prev_quote = _quote_history.get(stock_name)
            anomalies = sprite_service.detect_anomalies(stock_name, quote, prev_quote)
            _quote_history[stock_name] = quote

            for anomaly in anomalies:
                _anomaly_history.append({
                    'stock': stock_name,
                    'type': anomaly['type'],
                    'level': anomaly['level'],
                    'message': anomaly['message'],
                    'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                })

        if len(_anomaly_history) > 50:
            _anomaly_history = _anomaly_history[-50:]

        time.sleep(interval)


@api_bp.route('/stocks', methods=['GET'])
def get_stocks():
    """获取自选股票列表"""
    stocks = stock_service.get_all_stocks()
    return jsonify({'code': 0, 'data': stocks})


@api_bp.route('/stocks', methods=['POST'])
def add_stock():
    """添加自选股票"""
    try:
        data = request.get_json()
        code = data.get('code', '').strip()
        name = data.get('name', '').strip()
        market = data.get('market', '').strip()

        # 参数验证
        validate_stock_code(code)
        validate_stock_name(name)
        
        # 如果没有提供market，自动推断
        if not market:
            market = infer_market_from_code(code)
        else:
            validate_market(market)

        logger.info(f'添加股票: {name}({market.upper()}{code})')
        
        success = stock_service.add_stock(code, name, market)
        if success:
            logger.info(f'股票添加成功: {name}({market.upper()}{code})')
            return api_response(
                data={'code': code, 'name': name, 'market': market},
                message='添加成功'
            )
        else:
            logger.warning(f'股票已存在: {name}({market.upper()}{code})')
            return api_response(
                code=-1,
                message='该股票已存在'
            )
    
    except (StockCodeValidationError, MarketValidationError, StockNameValidationError) as e:
        logger.warning(f'参数验证失败: {e.message}')
        raise
    except Exception as e:
        logger.error(f'添加股票失败: {str(e)}')
        raise APIError(f'添加股票失败: {str(e)}')


@api_bp.route('/stocks/<code>', methods=['DELETE'])
def delete_stock(code):
    """删除自选股票"""
    try:
        market = request.args.get('market', 'sh')
        
        # 参数验证
        validate_stock_code(code)
        validate_market(market)
        
        logger.info(f'删除股票: {market.upper()}{code}')
        
        success = stock_service.remove_stock(code, market)
        if success:
            logger.info(f'股票删除成功: {market.upper()}{code}')
            return api_response(message='删除成功')
        else:
            logger.warning(f'股票不存在: {market.upper()}{code}')
            return api_response(code=-1, message='股票不存在')
    
    except (StockCodeValidationError, MarketValidationError) as e:
        logger.warning(f'参数验证失败: {e.message}')
        raise
    except Exception as e:
        logger.error(f'删除股票失败: {str(e)}')
        raise APIError(f'删除股票失败: {str(e)}')


@api_bp.route('/stocks/<code>', methods=['PUT'])
def update_stock(code):
    """更新股票名称"""
    try:
        data = request.get_json()
        name = data.get('name', '').strip()
        market = data.get('market', 'sh').strip()

        # 参数验证
        validate_stock_code(code)
        validate_stock_name(name)
        validate_market(market)
        
        logger.info(f'更新股票: {name}({market.upper()}{code})')

        success = stock_service.update_stock(code, name, market)
        if success:
            logger.info(f'股票更新成功: {name}({market.upper()}{code})')
            return api_response(message='更新成功')
        else:
            logger.warning(f'股票不存在: {market.upper()}{code}')
            return api_response(code=-1, message='股票不存在')
    
    except (StockCodeValidationError, MarketValidationError, StockNameValidationError) as e:
        logger.warning(f'参数验证失败: {e.message}')
        raise
    except Exception as e:
        logger.error(f'更新股票失败: {str(e)}')
        raise APIError(f'更新股票失败: {str(e)}')


@api_bp.route('/stocks/news', methods=['GET'])
def get_stocks_news():
    """获取所有股票新闻"""
    stocks = stock_service.get_all_stocks()
    news = news_service.fetch_multiple_stocks_news(stocks)
    return jsonify({'code': 0, 'data': news})


@api_bp.route('/stocks/realtime', methods=['GET'])
def get_stocks_realtime():
    """获取股票实时行情"""
    global _anomaly_history, _quote_history

    stocks = stock_service.get_all_stocks()
    quotes = sprite_service.get_realtime_quotes(stocks)

    result = {}
    for stock_name, quote in quotes.items():
        prev_quote = _quote_history.get(stock_name)
        anomalies = sprite_service.detect_anomalies(stock_name, quote, prev_quote)
        _quote_history[stock_name] = quote

        result[stock_name] = {
            'quote': quote,
            'anomalies': anomalies,
        }

        for anomaly in anomalies:
            _anomaly_history.append({
                'stock': stock_name,
                'type': anomaly['type'],
                'level': anomaly['level'],
                'message': anomaly['message'],
                'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            })

        if len(_anomaly_history) > 50:
            _anomaly_history = _anomaly_history[-50:]

    return jsonify({'code': 0, 'data': result})


@api_bp.route('/anomalies', methods=['GET'])
def get_anomalies():
    """获取异动记录"""
    return jsonify({'code': 0, 'data': _anomaly_history})


@api_bp.route('/stock/news/<code>', methods=['GET'])
def get_single_stock_news(code):
    """获取单只股票新闻"""
    market = request.args.get('market', 'sh')
    news = news_service.fetch_news(code, market)
    return jsonify({'code': 0, 'data': news})


@api_bp.route('/stock/realtime/<code>', methods=['GET'])
def get_single_stock_realtime(code):
    """获取单只股票实时行情"""
    market = request.args.get('market', 'sh')
    quote = sprite_service.get_single_quote(code, market)
    return jsonify({'code': 0, 'data': quote})


@api_bp.route('/config', methods=['GET'])
def get_config():
    """获取配置信息"""
    return jsonify({'code': 0, 'data': {
        'schedule': config.get_schedule(),
        'push': config.get_push_config(),
        'sprite': config.get_sprite_config(),
    }})


@api_bp.route('/monitor/start', methods=['POST'])
def start_monitor():
    """启动监控"""
    global _monitor_running, _monitor_thread

    try:
        if _monitor_running:
            logger.warning('监控已在运行')
            return api_response(code=-1, message='监控已在运行')

        _monitor_running = True
        _monitor_thread = threading.Thread(target=_monitor_loop, daemon=True)
        _monitor_thread.start()
        
        logger.info('监控已启动')
        return api_response(message='监控已启动')
    
    except Exception as e:
        logger.error(f'启动监控失败: {str(e)}')
        raise MonitorError(f'启动监控失败: {str(e)}')


@api_bp.route('/monitor/stop', methods=['POST'])
def stop_monitor():
    """停止监控"""
    global _monitor_running
    
    try:
        _monitor_running = False
        logger.info('监控已停止')
        return api_response(message='监控已停止')
    
    except Exception as e:
        logger.error(f'停止监控失败: {str(e)}')
        raise MonitorError(f'停止监控失败: {str(e)}')


@api_bp.route('/monitor/status', methods=['GET'])
def monitor_status():
    """监控状态"""
    return jsonify({'code': 0, 'data': {
        'running': _monitor_running,
        'anomaly_count': len(_anomaly_history),
    }})