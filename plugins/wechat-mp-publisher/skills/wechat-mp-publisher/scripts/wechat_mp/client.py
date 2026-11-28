# -*- coding: utf-8 -*-
"""
AlchemyIQ 炼金智术 - 微信公众号 API 客户端

用法:
    from wechat_mp import WeChatMPClient

    client = WeChatMPClient()
    print(client.get_access_token())
    print(client.get_account_info())
"""

from __future__ import annotations

import json
import logging
import os
import time
import threading
from pathlib import Path
from typing import Any, Dict, Optional, Union

import requests

logger = logging.getLogger("wechat_mp")

BASE_URL = "https://api.weixin.qq.com/cgi-bin"
# datacube/* 等部分接口挂在根路径下，不在 /cgi-bin/ 里
ROOT_URL = "https://api.weixin.qq.com"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"
TOKEN_CACHE_FILE = DATA_DIR / "token_cache.json"


class WeChatError(Exception):
    """微信 API 调用异常。"""

    def __init__(self, errcode: int, errmsg: str, method: str = "", detail: Any = None):
        self.errcode = errcode
        self.errmsg = errmsg
        self.method = method
        self.detail = detail
        msg = f"[{method}] errcode={errcode}, errmsg={errmsg}"
        if detail:
            msg += f", detail={detail}"
        super().__init__(msg)


class IPNotWhitelistedError(WeChatError):
    """调用来源 IP 不在公众号后台白名单中 (errcode=40164)。"""

    def __init__(self, errmsg: str, method: str = ""):
        super().__init__(40164, errmsg, method)
        self.hint = (
            "请登录 https://mp.weixin.qq.com -> 设置与开发 -> 基本配置 -> "
            "IP白名单，把本机出口公网 IP 加入其中。"
        )


class ApiUnauthorizedError(WeChatError):
    """接口未授权 (errcode=48001)。

    常见于订阅号（非认证/非服务号）调用 freepublish/*、datacube/* 等接口。
    此时应降级处理，而不是当作致命错误。
    """

    def __init__(self, errmsg: str, method: str = ""):
        super().__init__(48001, errmsg, method)
        self.hint = (
            "当前账号类型无该接口权限（订阅号常见）。"
            "freepublish/* 无法自动群发，请改用 draft/add 存草稿后到 mp.weixin.qq.com 手动发布；"
            "datacube/* 统计请改用 data/manual_stats.csv 手动录入。"
        )


def _load_credentials() -> Dict[str, str]:
    """读取 AppID / AppSecret（环境变量优先，回退 公众号API.txt）。"""
    from wechat_mp.credentials import load_credentials

    return load_credentials()


class WeChatMPClient:
    """微信公众号 API 客户端（access_token 自动获取 / 缓存 / 刷新）。"""

    def __init__(
        self,
        appid: Optional[str] = None,
        secret: Optional[str] = None,
        base_url: str = BASE_URL,
        timeout: int = 20,
        session: Optional[requests.Session] = None,
    ):
        creds = _load_credentials()
        self.appid = (appid or creds["appid"]).strip()
        self.secret = (secret or creds["secret"]).strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = session or requests.Session()
        headers = getattr(self.session, "headers", None)
        if isinstance(headers, dict):
            headers.update({"User-Agent": "AlchemyIQ-WeChatMP/1.0"})
        self._token: Optional[str] = None
        self._token_expire_at: float = 0.0
        self._lock = threading.RLock()

    # ------------------------------------------------------------------
    # access_token
    # ------------------------------------------------------------------
    def _cache_load(self) -> None:
        try:
            if not TOKEN_CACHE_FILE.exists():
                return
            data = json.loads(TOKEN_CACHE_FILE.read_text(encoding="utf-8"))
            if data.get("appid") != self.appid:
                return
            if float(data.get("expire_at", 0)) > time.time():
                self._token = data.get("access_token")
                self._token_expire_at = float(data.get("expire_at", 0))
        except Exception as exc:  # pragma: no cover
            logger.debug("读取 token 缓存失败: %s", exc)

    def _cache_save(self, token: str, expire_in: int) -> None:
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            payload = {
                "appid": self.appid,
                "access_token": token,
                "expire_at": time.time() + max(expire_in - 300, 60),
            }
            TOKEN_CACHE_FILE.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception as exc:  # pragma: no cover
            logger.debug("写入 token 缓存失败: %s", exc)

    def _fetch_token(self, force_refresh: bool = False) -> Dict[str, Any]:
        """调用 stable_token 接口获取 access_token。"""
        payload = {
            "grant_type": "client_credential",
            "appid": self.appid,
            "secret": self.secret,
            "force_refresh": bool(force_refresh),
        }
        try:
            resp = self.session.post(
                f"{self.base_url}/stable_token", json=payload, timeout=self.timeout
            )
        except requests.RequestException as exc:
            raise WeChatError(-1, f"网络请求失败: {exc}", "stable_token") from exc

        data = self._safe_json(resp)
        if data.get("errcode"):
            errcode = int(data["errcode"])
            errmsg = data.get("errmsg", "")
            if errcode == 40164:
                raise IPNotWhitelistedError(errmsg, "stable_token")
            if errcode == 48001:
                raise ApiUnauthorizedError(errmsg, "stable_token")
            if errcode in (40013, 40125, 40001, 41002):
                raise WeChatError(errcode, errmsg, "stable_token")
            raise WeChatError(errcode, errmsg, "stable_token")

        if "access_token" not in data:
            raise WeChatError(-1, f"响应缺少 access_token: {data}", "stable_token")
        return data

    @staticmethod
    def _safe_json(resp: requests.Response) -> Dict[str, Any]:
        """解析 JSON 响应。

        微信返回的 Content-Type 是 text/plain，没有 charset，
        requests 会按 ISO-8859-1 猜测编码，导致中文变乱码。
        这里强制按 UTF-8 解码。
        """
        raw = resp.content
        try:
            return json.loads(raw.decode("utf-8"))
        except UnicodeDecodeError:
            pass
        except ValueError:
            raise WeChatError(
                resp.status_code, f"响应不是合法 JSON: {raw[:300]!r}", "http"
            )
        try:
            return json.loads(raw.decode("utf-8", errors="replace"))
        except ValueError:
            raise WeChatError(
                resp.status_code, f"响应不是合法 JSON: {raw[:300]!r}", "http"
            )

    def get_access_token(self, force_refresh: bool = False) -> str:
        """返回有效 access_token（带本地缓存，过期自动刷新）。"""
        with self._lock:
            if not force_refresh:
                if self._token and time.time() < self._token_expire_at:
                    return self._token
                self._cache_load()
                if self._token and time.time() < self._token_expire_at:
                    return self._token

            data = self._fetch_token(force_refresh=force_refresh)
            self._token = data["access_token"]
            self._token_expire_at = time.time() + int(data.get("expires_in", 7200))
            self._cache_save(self._token, int(data.get("expires_in", 7200)))
            logger.info("access_token 获取成功，有效期 %ss", data.get("expires_in"))
            return self._token

    # ------------------------------------------------------------------
    # 通用请求
    # ------------------------------------------------------------------
    def _request(
        self,
        method: str,
        endpoint: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        payload: Optional[Any] = None,
        files: Optional[Dict[str, Any]] = None,
        http_method: Optional[str] = None,
        retry_on_token_error: bool = True,
    ) -> Dict[str, Any]:
        if endpoint.startswith("root:"):
            url = f"{ROOT_URL}/{endpoint[5:].lstrip('/')}"
        else:
            url = f"{self.base_url}/{endpoint.lstrip('/')}"
        token = self.get_access_token()
        params = dict(params or {})
        params["access_token"] = token

        # 统一 HTTP 方法：显式传入的 http_method 优先，否则用 method
        http_method = (http_method or method).upper()

        try:
            if http_method.upper() == "GET":
                resp = self.session.get(url, params=params, timeout=self.timeout)
            elif http_method.upper() == "POST":
                # 微信 API 的 POST 接口（如 draft/add）要求 JSON body；
                # 文件上传 (files) 则必须用 multipart form，不能同时指定 json。
                if files:
                    resp = self.session.post(
                        url, params=params, data=payload, files=files, timeout=self.timeout
                    )
                else:
                    resp = self.session.post(
                        url, params=params,
                        data=_json_body(payload),
                        headers={"Content-Type": "application/json; charset=utf-8"},
                        timeout=self.timeout,
                    )
            else:
                if files:
                    resp = self.session.request(
                        http_method.upper(), url, params=params, data=payload, files=files,
                        timeout=self.timeout,
                    )
                else:
                    resp = self.session.request(
                        http_method.upper(), url, params=params,
                        data=_json_body(payload),
                        headers={"Content-Type": "application/json; charset=utf-8"},
                        timeout=self.timeout,
                    )
        except requests.RequestException as exc:
            raise WeChatError(-1, f"网络请求失败: {exc}", endpoint) from exc

        data = self._safe_json(resp)

        # token 失效 / 过期 -> 强制刷新后重试一次
        if retry_on_token_error and int(data.get("errcode", 0)) in (40001, 40014, 42001):
            logger.warning("access_token 失效，正在强制刷新并重试 (%s)", endpoint)
            self.get_access_token(force_refresh=True)
            return self._request(
                method, endpoint, params=params, payload=payload, files=files,
                http_method=http_method, retry_on_token_error=False,
            )

        if "errcode" in data and int(data["errcode"]) != 0:
            errcode = int(data["errcode"])
            errmsg = data.get("errmsg", "")
            if errcode == 40164:
                raise IPNotWhitelistedError(errmsg, endpoint)
            if errcode == 48001:
                raise ApiUnauthorizedError(errmsg, endpoint)
            raise WeChatError(errcode, errmsg, endpoint, data.get("errmsg"))

        return data

    def get(self, endpoint: str, **kwargs) -> Dict[str, Any]:
        return self._request("GET", endpoint, **kwargs)

    def post(self, endpoint: str, payload: Any = None, **kwargs) -> Dict[str, Any]:
        return self._request("POST", endpoint, payload=payload, **kwargs)

    # ------------------------------------------------------------------
    # 账号 / 素材
    # ------------------------------------------------------------------
    def get_account_info(self) -> Dict[str, Any]:
        """获取公众号基础信息（昵称、原始 ID、主体等）。"""
        return self.get("account/getaccountbasicinfo")

    def get_callback_ip(self) -> List[str]:
        """获取服务器 IP 白名单（已配置的 IP 列表）。"""
        data = self.get("getcallbackip")
        return data.get("ip_list", [])

    def clear_quota(self) -> Dict[str, Any]:
        """清零调用额度（每月重置）。注意：官方接口需 POST 调用。"""
        return self.post("clear_quota", payload={})

    def upload_permanent_image(self, image_path: str, thumb_media_id: Optional[str] = None) -> Dict[str, Any]:
        """上传永久图片素材。"""
        path = Path(image_path)
        if not path.exists():
            raise FileNotFoundError(f"图片不存在: {image_path}")
        with open(path, "rb") as fh:
            files = {"media": (path.name, fh.read(), "image/jpeg")}
            return self._request(
                "POST", "material/add_material", payload=None, files=files,
                params={"type": "image", **(params_extra(thumb_media_id))},
            )

    def upload_permanent_video(self, video_path: str, title: str, description: str = "") -> Dict[str, Any]:
        """上传永久视频素材。"""
        path = Path(video_path)
        if not path.exists():
            raise FileNotFoundError(f"视频不存在: {video_path}")
        with open(path, "rb") as fh:
            files = {"media": (path.name, fh.read(), "video/mp4")}
            return self._request(
                "POST", "material/add_material", payload=None, files=files,
                params={"type": "video", "title": title, "introduction": description},
            )

    def upload_permanent_thumb(self, thumb_path: str) -> Dict[str, Any]:
        """上传永久图文封面缩略图。"""
        path = Path(thumb_path)
        if not path.exists():
            raise FileNotFoundError(f"缩略图不存在: {thumb_path}")
        with open(path, "rb") as fh:
            files = {"media": (path.name, fh.read(), "image/jpeg")}
            return self._request(
                "POST", "material/add_material", payload=None, files=files,
                params={"type": "thumb"},
            )

    def get_material_list(self, material_type: str = "news", offset: int = 0, count: int = 20) -> Dict[str, Any]:
        """获取素材列表。material_type: news/image/video/audio/voice."""
        return self.get("material/batchget_material",
                       params={"type": material_type, "offset": offset, "count": count})

    def get_material_count(self) -> Dict[str, Any]:
        """获取各类型素材数量统计。"""
        return self.get("material/get_materialcount")

    def del_material(self, media_id: str) -> Dict[str, Any]:
        """删除永久素材。"""
        return self.post("material/del_material", payload={"media_id": media_id})

    # ------------------------------------------------------------------
    # 图文草稿 / 发布
    # ------------------------------------------------------------------
    def add_news_article(
        self,
        articles: list,
        *,
        title: Optional[str] = None,
        author: str = "",
        digest: str = "",
        content: str = "",
        content_source_url: str = "",
        need_open_comment: int = 0,
        only_fans_can_comment: int = 0,
    ) -> Dict[str, Any]:
        """新增图文素材（草稿）。articles 为 article 列表。"""
        payload = {"articles": articles}
        if title is not None:
            payload.update(
                title=title, author=author, digest=digest, content=content,
                content_source_url=content_source_url,
                need_open_comment=need_open_comment,
                only_fans_can_comment=only_fans_can_comment,
            )
        return self.post("material/add_news_article", payload=payload)

    def update_news_article(
        self,
        media_id: str,
        index: int,
        articles: list,
        title: Optional[str] = None,
        author: str = "",
        digest: str = "",
        content: str = "",
        content_source_url: str = "",
    ) -> Dict[str, Any]:
        """修改图文素材。"""
        payload = {"media_id": media_id, "index": index, "articles": articles}
        if title is not None:
            payload.update(
                title=normalize_title(title), author=normalize_author(author),
                digest=digest, content=content, content_source_url=content_source_url,
            )
        return self.post("material/update_news_article", payload=payload)

    def publish_now(self, media_id: str) -> Dict[str, Any]:
        """发布图文（立即发布）。"""
        return self.post("freepublish/publish", payload={"media_id": media_id})

    def freepublish_batchget(self, offset: int = 0, no_content: int = 1, count: int = 20) -> Dict[str, Any]:
        """获取已发布内容列表。注意：官方接口需 POST 调用。"""
        return self.post("freepublish/batchget",
                         payload={"offset": offset, "no_content": no_content, "count": count})

    def freepublish_get(self, article_id: str) -> Dict[str, Any]:
        """获取已发布图文详情。注意：官方接口需 POST 调用。"""
        return self.post("freepublish/get", payload={"article_id": article_id})

    def del_freepublish(self, article_id: str) -> Dict[str, Any]:
        """删除已发布图文。"""
        return self.post("freepublish/del", payload={"article_id": article_id})

    # ------------------------------------------------------------------
    # 草稿箱
    # ------------------------------------------------------------------
    def draft_add(
        self,
        articles: list,
        title: Optional[str] = None,
        author: str = "",
        digest: str = "",
        content: str = "",
        content_source_url: str = "",
    ) -> Dict[str, Any]:
        """新增草稿。"""
        payload = {"articles": articles}
        if title is not None:
            payload.update(
                title=normalize_title(title), author=normalize_author(author),
                digest=digest, content=content, content_source_url=content_source_url,
            )
        return self.post("draft/add", payload=payload)

    def draft_batchget(self, offset: int = 0, no_content: int = 0, count: int = 20) -> Dict[str, Any]:
        """获取草稿列表。注意：官方接口需 POST 调用。"""
        return self.post("draft/batchget",
                         payload={"offset": offset, "no_content": no_content, "count": count})

    def draft_get(self, media_id: str) -> Dict[str, Any]:
        """获取草稿详情。注意：官方接口需 POST 调用。"""
        return self.post("draft/get", payload={"media_id": media_id})

    def draft_update(
        self,
        media_id: str,
        index: int,
        articles: Union[list, dict],
        title: Optional[str] = None,
        author: str = "",
        digest: str = "",
        content: str = "",
        content_source_url: str = "",
    ) -> Dict[str, Any]:
        """修改草稿。

        注意：与 draft/add 不同，draft/update 的 articles 必须是 **单个 dict**
        （不是 list），否则返回 errcode=47001 data format error。
        """
        if isinstance(articles, list):
            if not articles:
                raise ValueError("draft_update 需要至少一个 article")
            articles = articles[0]

        article = dict(articles)
        if title is not None:
            article.update(
                title=normalize_title(title),
                author=normalize_author(author),
                digest=digest,
                content=content,
                content_source_url=content_source_url,
            )

        payload = {"media_id": media_id, "index": index, "articles": article}
        return self.post("draft/update", payload=payload)

    def draft_del(self, media_id: str) -> Dict[str, Any]:
        """删除草稿。"""
        return self.post("draft/delete", payload={"media_id": media_id})

    # ------------------------------------------------------------------
    # 用户 / 统计
    # ------------------------------------------------------------------
    def get_user_info(self, openid: str, lang: str = "zh_CN") -> Dict[str, Any]:
        """获取用户基本信息。"""
        return self.get("user/info", params={"openid": openid, "lang": lang})

    def get_batch_user_info(self, openids: list, lang: str = "zh_CN") -> Dict[str, Any]:
        """批量获取用户基本信息。"""
        return self.post("user/info/batchget",
                         payload={"user_list": openids}, params={"lang": lang})

    def get_follower_list(self, next_openid: str = "") -> Dict[str, Any]:
        """获取关注者列表。"""
        params = {"next_openid": next_openid} if next_openid else {}
        return self.get("user/get", params=params)

    # 注意：datacube/* 系列接口在部分账号类型下返回 errcode=48001（api unauthorized），
    # 此时应降级到 data/manual_stats.csv 手动统计，不要视为程序错误。
    def get_user_cumulate(self, begin_date: str, end_date: str) -> Dict[str, Any]:
        """获取累计用户数据。"""
        return self.post("root:datacube/getusercumulate",
                         payload={"begin_date": begin_date, "end_date": end_date})

    def get_article_total(self, begin_date: str, end_date: str) -> Dict[str, Any]:
        """获取图文群发每日数据总览（新版接口 getarticletotaldetail）。"""
        return self.post("root:datacube/getarticletotaldetail",
                         payload={"begin_date": begin_date, "end_date": end_date})

    def get_article_read_total(self, begin_date: str, end_date: str) -> Dict[str, Any]:
        """获取图文群发每日阅读数据（新版接口 getarticleread）。"""
        return self.post("root:datacube/getarticleread",
                         payload={"begin_date": begin_date, "end_date": end_date})

    def get_share_timeline(self, begin_date: str, end_date: str) -> Dict[str, Any]:
        """获取图文群发每日分享转发数据。"""
        return self.post("root:datacube/getarticleshare",
                         payload={"begin_date": begin_date, "end_date": end_date})

    # ------------------------------------------------------------------
    # 菜单
    # ------------------------------------------------------------------
    def set_menu(self, menu: Dict[str, Any]) -> Dict[str, Any]:
        """设置自定义菜单。menu = {"button": [...]}"""
        return self.post("menu/create", payload=menu)

    def get_menu(self) -> Dict[str, Any]:
        """获取自定义菜单。"""
        return self.get("menu/get")

    def del_menu(self) -> Dict[str, Any]:
        """删除自定义菜单。注意：官方接口需 POST 调用。"""
        return self.post("menu/delete", payload={})

    # ------------------------------------------------------------------
    # JSSDK
    # ------------------------------------------------------------------
    def get_jsapi_ticket(self) -> str:
        """获取 jsapi_ticket（用于网页 JS-SDK 签名）。"""
        with self._lock:
            ticket = getattr(self, "_jsapi_ticket", None)
            expire_at = getattr(self, "_jsapi_ticket_expire_at", 0)
            if ticket and time.time() < expire_at:
                return ticket
            data = self.get("ticket/getticket", params={"type": "jsapi"})
            self._jsapi_ticket = data["ticket"]
            self._jsapi_ticket_expire_at = time.time() + int(data.get("expires_in", 7200)) - 300
            return self._jsapi_ticket

    def sign_jsapi(self, url: str, ticket: Optional[str] = None) -> Dict[str, str]:
        """生成 JS-SDK 签名所需的 signature / nonceStr / timestamp。"""
        import hashlib

        ticket = ticket or self.get_jsapi_ticket()
        nonce_str = f"{int(time.time() * 1000)}{abs(hash(str(time.time())))}"
        timestamp = str(int(time.time()))
        raw = "".join(sorted([f"jsapi_ticket={ticket}", f"noncestr={nonce_str}",
                             f"timestamp={timestamp}", f"url={url}"]))
        signature = hashlib.sha1(raw.encode("utf-8")).hexdigest()
        return {
            "appId": self.appid,
            "nonceStr": nonce_str,
            "timestamp": timestamp,
            "url": url,
            "signature": signature,
            "jsapi_ticket": ticket,
        }

    # ------------------------------------------------------------------
    # 消息 / 客服
    # ------------------------------------------------------------------
    def send_customer_service_message(
        self, touser: str, msgtype: str = "text", text: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """发送客服消息（48 小时内可发）。"""
        payload: Dict[str, Any] = {"touser": touser, "msgtype": msgtype}
        if text is not None:
            payload["text"] = text
        return self.post("message/custom/send", payload=payload)

    def add_template_message(self, template_id_short: str) -> Dict[str, Any]:
        """添加模板消息（返回模板ID）。"""
        return self.post("template/api_add_template",
                         payload={"template_id_short": template_id_short})

    def send_template_message(
        self,
        touser: str,
        template_id: str,
        data: Dict[str, Any],
        url: str = "",
        miniprogram: Optional[Dict[str, Any]] = None,
        client_msg_id: str = "",
    ) -> Dict[str, Any]:
        """发送模板消息。"""
        payload: Dict[str, Any] = {
            "touser": touser,
            "template_id": template_id,
            "data": data,
        }
        if url:
            payload["url"] = url
        if miniprogram:
            payload["miniprogram"] = miniprogram
        if client_msg_id:
            payload["client_msg_id"] = client_msg_id
        return self.post("message/template/send", payload=payload)

    def get_remaining_quota(self) -> Dict[str, Any]:
        """获取接口调用次数剩余额度。

        注意：微信对该接口的 body 格式未完全公开，不同账号返回码不一致
        （47001 data format error / 76021 cgi_path not found）。
        这里把已知异常码降级为带说明的 dict，不抛异常。
        """
        try:
            return self.post("openapi/quota/get", payload={})
        except WeChatError as exc:
            if exc.errcode in (47001, 76021, 43002):
                logger.warning("查询额度失败（errcode=%s），该账号不支持此接口", exc.errcode)
                return {
                    "available": False,
                    "errcode": exc.errcode,
                    "errmsg": exc.errmsg,
                    "hint": "当前账号不支持 openapi/quota/get 接口，忽略即可。",
                }
            raise

    # ------------------------------------------------------------------
    # 评论管理
    # ------------------------------------------------------------------
    def comment_open(self, msg_data_id: int, open_comment: int = 1) -> Dict[str, Any]:
        """打开/关闭已群发图文的评论。"""
        return self.post("comment/open",
                         payload={"msg_data_id": msg_data_id, "open_comment": open_comment})

    def comment_list(self, msg_data_id: int, index: int = 0, limit: int = 50) -> Dict[str, Any]:
        """读取评论列表。"""
        return self.post("comment/list",
                         payload={"msg_data_id": msg_data_id, "index": index, "limit": limit})

    def comment_delete(self, comment_id: str, msg_data_id: int, index: int = 0) -> Dict[str, Any]:
        """删除评论。"""
        return self.post("comment/delete",
                         payload={"comment_id": comment_id, "msg_data_id": msg_data_id, "index": index})


def _json_body(payload: Any) -> bytes:
    """把 payload 序列化成 UTF-8 JSON 字节。

    **关键**：必须用 ensure_ascii=False。否则中文会被转义成反斜杠 u 序列字符串，
    微信服务端会把转义后的文本原样存进字段，导致后台显示成
    十六进制转义串而不是中文（草稿标题/作者/摘要都会中招）。
    """
    if payload is None:
        payload = {}
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def normalize_title(title: str, limit: int = 64) -> str:
    """公众号 title 字段限长 64 **字节**（UTF-8），中文每字 3 字节。

    超长时按字节截断且不切断多字节字符。
    """
    if not title:
        return ""
    raw = title.encode("utf-8")
    if len(raw) <= limit:
        return title
    cut = raw[:limit]
    while cut:
        try:
            return cut.decode("utf-8")
        except UnicodeDecodeError:
            cut = cut[:-1]
    return ""


def normalize_author(author: str, limit: int = 8) -> str:
    """公众号 author 字段限长 8 **字节**（UTF-8），中文每字 3 字节。

    超长时按字节截断且不切断多字节字符。
    """
    if not author:
        return ""
    raw = author.encode("utf-8")
    if len(raw) <= limit:
        return author
    cut = raw[:limit]
    # 回退到合法的 UTF-8 边界
    while cut:
        try:
            return cut.decode("utf-8")
        except UnicodeDecodeError:
            cut = cut[:-1]
    return ""


def params_extra(thumb_media_id: Optional[str]) -> Dict[str, str]:
    """构造附加查询参数。"""
    return {"thumb_media_id": thumb_media_id} if thumb_media_id else {}


__all__ = [
    "WeChatMPClient",
    "WeChatError",
    "IPNotWhitelistedError",
    "ApiUnauthorizedError",
    "normalize_author",
    "normalize_title",
]
