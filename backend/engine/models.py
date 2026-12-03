"""确定性推演引擎的数据契约。

设计原则：所有输入输出都用 Pydantic 模型约束，任何 Agent 只能通过这些
结构体与引擎交互，不得直接传递裸 dict —— 这是"结构化输出"的第一道闸门。
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Industry(str, Enum):
    MANUFACTURING = "制造业"
    SCI_TECH = "科学研究和技术服务业"
    SOFTWARE = "软件和信息技术服务业"
    ECOLOGY = "生态保护和环境治理业"
    REAL_ESTATE = "房地产开发经营业"
    OTHER = "其他"


class CreditGrade(str, Enum):
    A = "A"
    B = "B"
    M = "M"
    C = "C"
    D = "D"


class DeductionInput(BaseModel):
    """单项扣分记录。"""

    item_id: str = Field(description="对应 credit_rules.json 中的扣分指标 ID，如 D03")
    months: float = Field(default=0, ge=0, description="按月的扣分月数")
    times: float = Field(default=0, ge=0, description="按次的扣分次数")


class EnterpriseProfile(BaseModel):
    """企业侧输入。字段刻意保持最小，避免要求用户提供敏感明细。"""

    name: str = Field(default="示例企业", max_length=50)
    industry: Industry = Industry.MANUFACTURING
    established_years: float = Field(default=5, ge=0, description="实际生产经营年限")
    prior_grade: CreditGrade | None = Field(default=None, description="上一评价年度等级")
    start_score_tier: Literal["S1", "S2", "S3"] = "S1"

    # 信用侧
    deductions: list[DeductionInput] = Field(default_factory=list)
    zero_declaration_months: int = Field(default=0, ge=0, description="增值税应纳税额为0的月数")
    zero_declaration_reason: Literal["留抵", "加计抵减", "季节性", "政策性减免", "非正常"] = "留抵"
    has_direct_d: bool = False
    can_account_accurately: bool = True

    # 退税侧
    excess_input_credit: float = Field(default=0, ge=0, description="期末留抵税额（元）")
    new_excess_credit: float = Field(default=0, ge=0, description="新增留抵税额（元）")
    input_ratio: float = Field(default=1.0, ge=0, le=1, description="进项构成比例")
    has_fraud_record: bool = False
    tax_penalty_times: int = Field(default=0, ge=0)
    enjoyed_immediate_refund: bool = False

    # 现金流侧
    social_insurance_arrears: float = Field(default=0, ge=0, description="社保欠缴金额（元）")


class DeductionDetail(BaseModel):
    item_id: str
    name: str
    deduct: float
    months: float
    times: float
    points: float
    clause: str


class CreditResult(BaseModel):
    """信用推演结果。"""

    start_score: float
    total_deduction: float
    raw_score: float
    final_score: float
    grade: CreditGrade
    deduction_details: list[DeductionDetail]
    blocks_a: list[str] = Field(default_factory=list, description="阻断评为A级的情形")
    notes: list[str] = Field(default_factory=list)
    policy_citations: list[str] = Field(default_factory=list)


class EligibilityItem(BaseModel):
    id: str
    name: str
    passed: bool
    condition: str
    detail: str = ""


class RefundResult(BaseModel):
    """留抵退税测算结果。"""

    eligible: bool
    industry_tier: str
    refundable_amount: float
    tier_description: str
    eligibility: list[EligibilityItem]
    blocked_reasons: list[str] = Field(default_factory=list)
    calculation_trace: list[str] = Field(default_factory=list)
    policy_citations: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


class PathOption(BaseModel):
    """一条候选决策路径。"""

    id: str
    name: str
    actions: list[str]
    cost: float
    refund: float
    net_cash: float
    final_grade: CreditGrade
    feasible: bool
    timeline_days: int
    notes: list[str] = Field(default_factory=list)


class DecisionResult(BaseModel):
    """联合决策推演结果。"""

    baseline: CreditResult
    refund_without_repair: RefundResult
    paths: list[PathOption]
    recommended_path_id: str | None
    summary: str
    policy_citations: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    generated_at: date = Field(default_factory=date.today)
