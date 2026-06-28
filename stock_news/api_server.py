"""
股票新闻和短线精灵 Flask API服务
提供RESTful接口供前端调用
"""

import json
import threading
import time
import os
from datetime import datetime

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from stock_news import StockNewsConfig, StockNewsFetcher, NewsPusher
from short_term_sprite import StockRealTimeFetcher, AnomalyDetector

app = Flask(__name__)
CORS(app)

config = StockNewsConfig()
news_fetcher = StockNewsFetcher()
realtime_fetcher = StockRealTimeFetcher()
anomaly_detector = AnomalyDetector()

_anomaly_history = []
_quote_history = {}
_monitor_running = False
_monitor_thread = None


@app.route('/')
def index():
    return send_from_directory(os.path.dirname(os.path.abspath(__file__)), 'index.html')


@app.route('/api/stocks', methods=['GET'])
def get_stocks():
    stocks = config.get_stocks()
    return jsonify({'code': 0, 'data': stocks})


@app.route('/api/stocks', methods=['POST'])
def add_stock():
    data = request.get_json()
    code = data.get('code', '').strip()
    name = data.get('name', '').strip()
    market = data.get('market', 'sh').strip()

    if not code or not name:
        return jsonify({'code': -1, 'message': '股票代码和名称不能为空'})

    if market not in ('sh', 'sz'):
        return jsonify({'code': -1, 'message': '市场只能是 sh 或 sz'})

    success = config.add_stock(code, name, market)
    if success:
        return jsonify({'code': 0, 'message': '添加成功', 'data': {'code': code, 'name': name, 'market': market}})
    else:
        return jsonify({'code': -1, 'message': '该股票已存在'})


@app.route('/api/stocks/<code>', methods=['DELETE'])
def delete_stock(code):
    market = request.args.get('market', 'sh')
    success = config.remove_stock(code, market)
    if success:
        return jsonify({'code': 0, 'message': '删除成功'})
    else:
        return jsonify({'code': -1, 'message': '股票不存在'})


@app.route('/api/stocks/<code>', methods=['PUT'])
def update_stock(code):
    data = request.get_json()
    name = data.get('name', '').strip()
    market = data.get('market', 'sh').strip()

    if not name:
        return jsonify({'code': -1, 'message': '股票名称不能为空'})

    success = config.update_stock(code, name, market)
    if success:
        return jsonify({'code': 0, 'message': '更新成功'})
    else:
        return jsonify({'code': -1, 'message': '股票不存在'})


@app.route('/api/stocks/news', methods=['GET'])
def get_stocks_news():
    stocks = config.get_stocks()
    news = news_fetcher.fetch_multiple_stocks_news(stocks)
    return jsonify({'code': 0, 'data': news})


@app.route('/api/stocks/realtime', methods=['GET'])
def get_stocks_realtime():
    global _anomaly_history, _quote_history
    stocks = config.get_stocks()
    quotes = realtime_fetcher.fetch_multiple_realtime_quotes(stocks)

    result = {}
    for stock_name, quote in quotes.items():
        prev_quote = _quote_history.get(stock_name)
        anomalies = anomaly_detector.detect_anomalies(stock_name, quote, prev_quote)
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


@app.route('/api/anomalies', methods=['GET'])
def get_anomalies():
    return jsonify({'code': 0, 'data': _anomaly_history})


@app.route('/api/stock/news/<code>', methods=['GET'])
def get_single_stock_news(code):
    market = request.args.get('market', 'sh')
    news = news_fetcher.fetch_news(code, market)
    return jsonify({'code': 0, 'data': news})


@app.route('/api/stock/realtime/<code>', methods=['GET'])
def get_single_stock_realtime(code):
    market = request.args.get('market', 'sh')
    quote = realtime_fetcher.fetch_realtime_quote(code, market)
    return jsonify({'code': 0, 'data': quote})


@app.route('/api/config', methods=['GET'])
def get_config():
    return jsonify({'code': 0, 'data': {
        'schedule': config.get_schedule(),
        'push': config.get_push_config(),
        'sprite': config.config.get('sprite', {}),
    }})


def monitor_loop():
    global _monitor_running, _anomaly_history, _quote_history
    stocks = config.get_stocks()
    interval = config.config.get('sprite', {}).get('interval', 5)

    while _monitor_running:
        quotes = realtime_fetcher.fetch_multiple_realtime_quotes(stocks)

        for stock_name, quote in quotes.items():
            prev_quote = _quote_history.get(stock_name)
            anomalies = anomaly_detector.detect_anomalies(stock_name, quote, prev_quote)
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


@app.route('/api/monitor/start', methods=['POST'])
def start_monitor():
    global _monitor_running, _monitor_thread
    if _monitor_running:
        return jsonify({'code': -1, 'message': '监控已在运行'})

    _monitor_running = True
    _monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
    _monitor_thread.start()
    return jsonify({'code': 0, 'message': '监控已启动'})


@app.route('/api/monitor/stop', methods=['POST'])
def stop_monitor():
    global _monitor_running
    _monitor_running = False
    return jsonify({'code': 0, 'message': '监控已停止'})


@app.route('/api/monitor/status', methods=['GET'])
def monitor_status():
    return jsonify({'code': 0, 'data': {
        'running': _monitor_running,
        'anomaly_count': len(_anomaly_history),
    }})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)