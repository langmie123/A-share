"""
Flask中间件 - 错误处理和请求日志
"""

import traceback
from functools import wraps
from flask import jsonify, request
from utils.logger import get_logger
from utils.exceptions import APIError


logger = get_logger(__name__)


def error_handler_middleware(app):
    """
    注册全局错误处理中间件
    
    Args:
        app: Flask应用实例
    """
    
    @app.errorhandler(APIError)
    def handle_api_error(error):
        """处理API自定义异常"""
        logger.error(f'API错误: {error.message}', extra={
            'code': error.code,
            'status_code': error.status_code,
            'path': request.path,
            'method': request.method
        })
        response = jsonify(error.to_dict())
        response.status_code = error.status_code
        return response
    
    @app.errorhandler(404)
    def handle_404_error(error):
        """处理404错误"""
        logger.warning(f'404错误: {request.path}')
        return jsonify({
            'code': -404,
            'message': '请求的资源不存在',
            'path': request.path
        }), 404
    
    @app.errorhandler(500)
    def handle_500_error(error):
        """处理500错误"""
        logger.error(f'500错误: {str(error)}', extra={
            'traceback': traceback.format_exc(),
            'path': request.path,
            'method': request.method
        })
        return jsonify({
            'code': -500,
            'message': '服务器内部错误',
            'detail': str(error)
        }), 500
    
    @app.errorhandler(Exception)
    def handle_generic_error(error):
        """处理所有未捕获的异常"""
        logger.error(f'未处理的异常: {str(error)}', extra={
            'traceback': traceback.format_exc(),
            'path': request.path,
            'method': request.method
        })
        return jsonify({
            'code': -1,
            'message': '系统错误，请稍后重试',
            'detail': str(error)
        }), 500


def log_request_middleware(app):
    """
    注册请求日志中间件
    
    Args:
        app: Flask应用实例
    """
    
    @app.before_request
    def before_request():
        """请求前日志"""
        logger.info(f'请求开始: {request.method} {request.path}', extra={
            'query_args': dict(request.args),
            'request_data': request.get_json(silent=True) or {}
        })
    
    @app.after_request
    def after_request(response):
        """请求后日志"""
        logger.info(f'请求完成: {request.method} {request.path}', extra={
            'status_code': response.status_code
        })
        return response


def api_response(data=None, message='操作成功', code=0):
    """
    统一的API响应格式
    
    Args:
        data: 返回的数据
        message: 返回的消息
        code: 返回的代码 (0表示成功)
        
    Returns:
        Flask响应对象
    """
    return jsonify({
        'code': code,
        'message': message,
        'data': data
    })