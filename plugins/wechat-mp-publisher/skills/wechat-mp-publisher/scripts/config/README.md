# 公众号配置文件

把从微信公众平台获取的账号信息放在这里（**不要提交到 git**）。

`config.json` 示例：

```json
{
  "wechat_name": "你的公众号名称",
  "author": "作者名",
  "digest_words": 120
}
```

凭证（AppID / AppSecret）请用环境变量：

```bash
export WECHAT_APPID=wx1234567890abcdef
export WECHAT_APPSECRET=your_app_secret
```

或者在本目录放一个 `公众号API.txt`（已被 .gitignore 排除）：

```
AppID: wx1234567890abcdef
AppSecret: your_app_secret
```
