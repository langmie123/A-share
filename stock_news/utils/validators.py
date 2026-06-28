"""
参数验证器 - 用于验证股票代码、市场标识等参数
"""

import re
from typing import Tuple
from utils.exceptions import (
    StockCodeValidationError,
    MarketValidationError,
    StockNameValidationError
)


def validate_stock_code(code: str) -> Tuple[bool, str]:
    """
    验证股票代码格式
    
    Args:
        code: 股票代码
        
    Returns:
        (是否有效, 错误消息)
        
    Raises:
        StockCodeValidationError: 股票代码格式错误
    """
    # 去除前后空格
    code = code.strip()
    
    # 检查是否为空
    if not code:
        raise StockCodeValidationError('股票代码不能为空')
    
    # 检查是否为6位数字
    if not re.match(r'^[0-9]{6}$', code):
        raise StockCodeValidationError(f'股票代码格式错误: {code}，应为6位数字')
    
    # 检查代码有效性范围
    # 上海证券交易所: 600xxx, 601xxx, 603xxx, 605xxx, 688xxx(科创板)
    # 深圳证券交易所: 000xxx, 001xxx, 002xxx, 003xxx, 300xxx(创业板), 301xxx
    valid_prefixes = [
        '600', '601', '603', '605', '688',  # 上海
        '000', '001', '002', '003', '300', '301'  # 深圳
    ]
    
    prefix = code[:3]
    if prefix not in valid_prefixes:
        raise StockCodeValidationError(f'股票代码前缀无效: {code}，应为600/601/603/605/688/000/001/002/003/300/301开头')
    
    return True, ''


def validate_market(market: str) -> Tuple[bool, str]:
    """
    验证市场标识
    
    Args:
        market: 市场标识
        
    Returns:
        (是否有效, 错误消息)
        
    Raises:
        MarketValidationError: 市场标识错误
    """
    market = market.strip().lower()
    
    if not market:
        raise MarketValidationError('市场标识不能为空')
    
    if market not in ('sh', 'sz'):
        raise MarketValidationError(f'市场标识错误: {market}，应为 sh(上海) 或 sz(深圳)')
    
    return True, ''


def validate_stock_name(name: str) -> Tuple[bool, str]:
    """
    验证股票名称
    
    Args:
        name: 股票名称
        
    Returns:
        (是否有效, 错误消息)
        
    Raises:
        StockNameValidationError: 股票名称错误
    """
    name = name.strip()
    
    if not name:
        raise StockNameValidationError('股票名称不能为空')
    
    # 检查长度 (股票名称通常不超过20字符)
    if len(name) > 20:
        raise StockNameValidationError(f'股票名称过长: {name}，应不超过20个字符')
    
    # 检查是否包含特殊字符 (允许中文、字母、数字、空格)
    if not re.match(r'^[\u4e00-\u9fa5a-zA-Z0-9\s]+$', name):
        raise StockNameValidationError(f'股票名称包含非法字符: {name}')
    
    return True, ''


def infer_market_from_code(code: str) -> str:
    """
    根据股票代码推断市场
    
    Args:
        code: 股票代码
        
    Returns:
        市场标识 ('sh' 或 'sz')
    """
    code = code.strip()
    prefix = code[:3]
    
    # 上海证券交易所
    if prefix in ('600', '601', '603', '605', '688'):
        return 'sh'
    
    # 深圳证券交易所
    if prefix in ('000', '001', '002', '003', '300', '301'):
        return 'sz'
    
    # 默认返回上海
    return 'sh'