"""应用配置。

前后端分离后，所有环境相关的东西集中在这里：
- 服务端口与 API 前缀
- CORS 白名单（前端独立部署时必须显式配置）
- LLM 供应商、模型、密钥
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "税无遗策 API"
    app_version: str = "0.2.0"
    api_prefix: str = "/api/v1"
    debug: bool = False

    # 管理后台：只用于首次启动时种子一个管理员账号。
    # 建好后改这里不会覆盖已有密码（避免部署时把线上管理员密码重置）。
    admin_username: str = "admin"
    admin_password: str = ""

    # 前端地址白名单，逗号分隔。局域网演示时把 http://192.168.x.x:5173 加进来
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # 允许公网页面访问本机/局域网后端（Chrome 私有网络访问限制的放行开关）。
    # 仅本地演示时打开，生产环境必须保持 false。
    allow_private_network: bool = False

    # LLM：成本优先，默认 deepseek-flash
    # 同时兼容 TAX_AGENT_*（agents/base.py 使用）与 LLM_* 两套命名
    llm_provider: str = Field(
        default="deepseek",
        validation_alias=AliasChoices("TAX_AGENT_PROVIDER", "LLM_PROVIDER"),
    )
    llm_model: str = Field(
        default="deepseek-flash",
        validation_alias=AliasChoices("TAX_AGENT_MODEL", "LLM_MODEL"),
    )
    llm_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("DEEPSEEK_API_KEY", "LLM_API_KEY"),
    )
    llm_base_url: str = Field(
        default="https://api.deepseek.com",
        validation_alias=AliasChoices("DEEPSEEK_BASE_URL", "LLM_BASE_URL"),
    )

    # 模型调用超时与重试：问答要等生成，45 秒是体感上限；重试 1 次足够
    llm_timeout: float = 45.0
    llm_max_retries: int = 1

    # LLM 成本估算（人民币 / 百万 tokens）。这里只是管理后台的"看板口径"，
    # 不是计费账单；不同厂商价格会变，改这里就能同步看板。
    llm_cost_input_per_1m: float = 1.5
    llm_cost_output_per_1m: float = 4.5

    # 规则库版本（展示用）
    rule_set_version: str = "2026.11.1"

    # 短信验证码登录。
    # provider=none 时接口直接返回 503（未开通），不会静默失败；
    # provider=mock 仅用于本地/演示：验证码写进服务端日志，并在 sms_dev_mode 下随响应返回。
    # provider=pnvs 是阿里云「短信认证服务」，个人实名即可用，免资质/签名/模板，
    # 只需要平台赠送的签名与模板；发送失败不计费。
    # 生产必须改 aliyun / pnvs 并配置对应密钥，且 sms_dev_mode 保持 false——
    # 否则任何人都能拿到别人手机号的验证码。
    sms_provider: str = "none"          # none | mock | http | aliyun | pnvs
    sms_dev_mode: bool = False
    sms_code_ttl_seconds: int = 300
    sms_resend_interval_seconds: int = 60
    sms_daily_limit_per_phone: int = 10
    sms_sign_name: str = ""
    sms_template_code: str = ""
    sms_access_key_id: str = ""
    sms_access_key_secret: str = ""
    # provider=http 时的通用网关
    sms_http_url: str = ""
    sms_http_token: str = ""

    # 文字识别（扫描录入）。
    # 默认 none：接口存在但明确报未开通，避免用户传了图片却拿到空结果。
    # 故意不提供 mock 驱动：识别结果会变成档案里的数字建议，不能有虚构票据。
    ocr_provider: str = "none"          # none | baidu | http
    ocr_baidu_api_key: str = ""
    ocr_baidu_secret_key: str = ""
    ocr_http_url: str = ""
    ocr_http_token: str = ""
    # 单张图片上限：百度要求 base64 后不超过 8M，原图留 4M 余量
    ocr_max_bytes: int = 4 * 1024 * 1024

    # 邮箱验证码：注册验证、验证码登录、绑定邮箱、找回密码共用一套限频与过期规则。
    # provider=none 时接口明确返回 503，不假装发送成功。
    email_provider: str = "none"        # none | smtp
    email_smtp_host: str = ""
    email_smtp_port: int = 465
    email_smtp_user: str = ""
    email_smtp_password: str = ""       # QQ/163/企业邮箱的 SMTP 授权码，不是登录密码
    email_smtp_from: str = ""           # 发件地址；留空则用 email_smtp_user
    email_smtp_from_name: str = "税无遗策"
    email_smtp_ssl: bool = True         # 465 端口通常为 True
    email_smtp_starttls: bool = False   # 587 端口通常为 True
    email_code_ttl_seconds: int = 300
    email_resend_interval_seconds: int = 60
    email_daily_limit_per_address: int = 10
    # 仅本地调试：验证码写日志，且只有在 DEBUG=true 时才随响应返回
    email_dev_mode: bool = False
    # 新注册必须验证邮箱；设为 false 只用于兼容旧客户端，生产应保持 true
    email_require_for_register: bool = True

    # 注册防刷：图形验证码 + 同 IP 限频。
    # 图形验证码不是绝对安全，但能把"无脑 curl 刷号"挡在门外；
    # IP 限频用于拦住"换邮箱继续刷"的自动化脚本。
    captcha_ttl_seconds: int = 180
    captcha_max_attempts: int = 5
    register_ip_daily_limit: int = 10
    email_send_ip_daily_limit: int = 30

    # 政策问答积分。
    # 每天赠送 150 积分，7 天后过期；150 积分 ≈ DeepSeek ¥0.30 的 API 成本，
    # 即 1 元 = 500 积分。问答按当次 tokens 估算成本换算成积分扣除。
    qa_points_daily_grant: int = 150
    qa_points_expire_days: int = 7
    qa_points_per_cny: float = 500.0
    qa_points_min_charge: int = 1

    @property
    def ocr_enabled(self) -> bool:
        return self.ocr_provider.strip().lower() not in {"", "none"}

    @property
    def email_enabled(self) -> bool:
        return self.email_provider.strip().lower() not in {"", "none"}

    @property
    def sms_enabled(self) -> bool:
        return self.sms_provider.strip().lower() not in {"", "none"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def llm_ready(self) -> bool:
        return bool(self.llm_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
