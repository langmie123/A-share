"""
Controllers层 - API路由控制器
"""

from flask import Blueprint

api_bp = Blueprint('api', __name__, url_prefix='/api')

from controllers.api import *