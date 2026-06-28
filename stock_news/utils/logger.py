"""
日志系统 - 统一的日志配置和管理
"""

import logging
import os
from datetime import datetime


def setup_logger(log_dir: str = None, log_level: str = 'INFO'):
    """
    设置全局日志配置
    
    Args:
        log_dir: 日志文件目录，默认为项目根目录下的logs文件夹
        log_level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    if log_dir is None:
        log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
    
    # 创建日志目录
    os.makedirs(log_dir, exist_ok=True)
    
    # 设置日志格式
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # 设置日志级别
    level = getattr(logging, log_level.upper(), logging.INFO)
    
    # 配置根日志器
    logging.basicConfig(
        level=level,
        format=log_format,
        datefmt=date_format,
        handlers=[
            # 控制台输出
            logging.StreamHandler(),
            # 文件输出 - 所有日志
            logging.FileHandler(
                os.path.join(log_dir, f'app_{datetime.now().strftime("%Y%m%d")}.log'),
                encoding='utf-8'
            ),
            # 文件输出 - 错误日志
            logging.FileHandler(
                os.path.join(log_dir, f'error_{datetime.now().strftime("%Y%m%d")}.log'),
                encoding='utf-8',
                mode='a'
            )
        ]
    )
    
    # 设置错误日志处理器只记录ERROR及以上级别
    error_handler = logging.FileHandler(
        os.path.join(log_dir, f'error_{datetime.now().strftime("%Y%m%d")}.log'),
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(logging.Formatter(log_format, date_format))
    
    # 添加到根日志器
    root_logger = logging.getLogger()
    root_logger.addHandler(error_handler)
    
    return root_logger


def get_logger(name: str = None):
    """
    获取日志器
    
    Args:
        name: 日志器名称，通常使用模块名
        
    Returns:
        Logger实例
    """
    return logging.getLogger(name or 'stock_news')


# 初始化日志系统
setup_logger()