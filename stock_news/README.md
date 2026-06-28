# 股票新闻推送

根据自选股票每天自动推送公司相关新闻。

## 支持的推送方式

| 方式 | 配置项 | 说明 |
|------|--------|------|
| 控制台 | `method: console` | 直接输出到终端 |
| 邮件 | `method: email` | 通过SMTP发送邮件 |
| Telegram | `method: telegram` | 通过Telegram机器人推送 |
| 钉钉 | `method: dingtalk` | 通过钉钉群机器人推送 |
| 飞书 | `method: feishu` | 通过飞书群机器人推送 |
| 企业微信 | `method: wechat` | 通过企业微信群机器人推送 |
| 微信公众号 | `method: wechat_mp` | 通过微信公众号模板消息推送 |

## 安装依赖

```bash
pip install -r requirements.txt
```

## 配置

编辑 `config.yaml` 文件：

1. **自选股票** - 添加你想要追踪的股票代码和市场标识
   - `sh` - 上海证券交易所
   - `sz` - 深圳证券交易所

2. **推送方式** - 设置 `push.method` 为你想要的方式

3. **定时时间** - 设置 `schedule.hour` 和 `schedule.minute`

4. **配置推送渠道** - 根据选择的推送方式填写相应的配置

### 微信公众号配置说明

1. 登录微信公众平台 (https://mp.weixin.qq.com)
2. 获取 AppID 和 AppSecret
3. 申请一个模板消息，模板示例：
   - 标题：股票新闻推送
   - 关键词：first, keyword1, keyword2, remark
4. 获取用户的 OpenID（可通过公众号授权或客服消息获取）

## 使用方法

### 立即执行一次

```bash
python stock_news.py --mode once
```

### 启动定时推送

```bash
python stock_news.py --mode schedule
```

程序会每天在设定的时间自动执行。

### 指定配置文件

```bash
python stock_news.py --mode once --config /path/to/config.yaml
```

## 示例输出

```
============================================================
📰 股票新闻推送 - 2024-01-15 08:30:00
============================================================

🏢 平安银行(sh000001)
--------------------------------------------------
1. [01-15 08:00] 关于2024年度第一次临时股东大会的通知
   🔗 https://www.eastmoney.com/...

2. [01-14 15:30] 2023年度业绩预告
   🔗 https://www.eastmoney.com/...

🏢 贵州茅台(sh600519)
--------------------------------------------------
1. [01-15 09:00] 关于部分产品提价的公告
   🔗 https://www.eastmoney.com/...
```
