"""
股票新闻与短线精灵 - Flask应用入口
基于MVC架构
"""

import os
from flask import Flask, send_from_directory
from flask_cors import CORS

from controllers import api_bp
from utils.middleware import error_handler_middleware, log_request_middleware
from utils.logger import setup_logger, get_logger


# 初始化日志系统
setup_logger()
logger = get_logger(__name__)


def create_app():
    """创建Flask应用"""
    app = Flask(__name__)
    CORS(app)
    
    # 注册中间件
    error_handler_middleware(app)
    log_request_middleware(app)
    
    # 注册蓝图
    app.register_blueprint(api_bp)

    # 前端页面路由
    @app.route('/')
    def index():
        return send_from_directory(
            os.path.join(os.path.dirname(__file__), 'static'),
            'index.html'
        )

    logger.info('Flask应用初始化完成')
    return app


if __name__ == '__main__':
    logger.info('启动Flask应用')
    app = create_app()
    app.run(host='0.0.0.0', port=5000, debug=False)