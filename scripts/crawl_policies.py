"""政策语料抓取。

只抓公开政策原文，用于规则复杂度分析（PCI）与规则抽取评测。
遵守：单条之间间隔 1.5 秒、失败重试一次、记录抓取时间与内容哈希。

用法：
    python scripts/crawl_policies.py            # 增量抓取
    python scripts/crawl_policies.py --force    # 全量重抓
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
OUT_DIR = Path(__file__).resolve().parent.parent / "backend" / "data" / "policies_corpus"
INDEX = OUT_DIR / "index.json"

# (id, 标题, 面向, 链接)
SOURCES: list[tuple[str, str, str, str]] = [
    # ---- B 端：信用与退税 ----
    ("b-credit-12", "纳税缴费信用管理办法", "b",
     "https://www.chinatax.gov.cn/chinatax/n810219/n810724/c5240873/content.html"),
    ("b-refund-7", "关于完善增值税期末留抵退税政策的公告", "b",
     "https://shanghai.chinatax.gov.cn/zzzb/zcwj/202508/t477459.html"),
    ("b-vat-law", "中华人民共和国增值税法", "b",
     "https://www.gov.cn/govweb/yaowen/liebiao/202412/content_6994557.htm"),
    ("b-einvoice", "关于推广应用全面数字化电子发票的公告", "b",
     "https://shanghai.chinatax.gov.cn/zcfw/zcfgk/swzsgl/202411/t474123.html"),
    ("b-platform-810", "互联网平台企业涉税信息报送规定", "b",
     "https://www.gov.cn/gongbao/2025/issue_12146/202507/content_7030983.html"),
    ("b-labor-2", "关于审理劳动争议案件适用法律问题的解释（二）", "b",
     "https://www.court.gov.cn/zixun/xiangqing/472691.html"),
    ("b-retire", "关于实施渐进式延迟法定退休年龄的决定", "b",
     "https://www.mohrss.gov.cn/wap/zc/fgwj/202411/t20241125_530761.html"),
    ("b-capital-784", "国务院关于实施公司法注册资本登记管理制度的规定", "b",
     "https://www.gov.cn/gongbao/2024/issue_11466/202407/content_6963173.html"),
    ("b-disabled-fund", "关于延续实施残疾人就业保障金优惠政策的公告", "b",
     "https://szs.mof.gov.cn/zt/mlqd_8464/2013yljfcs/202303/t20230327_3874898.htm"),
    ("b-bonus-tax", "关于延续实施全年一次性奖金个人所得税政策的公告", "b",
     "https://www.gov.cn/zhengce/zhengceku/202308/content_6900595.htm"),
    # ---- C 端：个人 ----
    ("c-special-deduction", "个人所得税专项附加扣除暂行办法", "c",
     "https://www.gov.cn/zhengce/content/2018-12/22/content_5351181.htm"),
    ("c-annual-settlement", "个人所得税综合所得汇算清缴管理办法", "c",
     "https://www.chinatax.gov.cn/chinatax/n810341/n810755/c5143178/content.html"),
    ("c-pension", "个人养老金实施办法", "c",
     "https://www.mohrss.gov.cn/SYrlzyhshbzb/zwgk/zc/gfxwj/202211/t20221104_489571.html"),
    ("c-key-groups", "关于进一步支持重点群体创业就业有关税收政策的公告", "c",
     "https://www.gaoping.gov.cn/zwgk/wgk/fwgk/hmhqzcybt/hmzczn/202611/t20261125_2377498.html"),
    ("c-iit-law", "中华人民共和国个人所得税法", "c",
     "https://www.chinatax.gov.cn/chinatax/n810219/n810744/n3752930/n3752974/c3970366/content.html"),
    ("c-flexible-hunan", "湖南省关于进一步推进社会保险事业高质量发展的意见", "c",
     "https://news.qq.com/rain/a/20260911A0DO4L00"),
    # ---- 2026 财政货币（宏观背景） ----
    ("f-budget-2026", "关于2025年中央和地方预算执行情况与2026年中央和地方预算草案的报告", "b",
     "https://www.gov.cn/yaowen/liebiao/202603/content_7062689.htm"),
    ("f-equipment-2026", "关于2026年实施大规模设备更新和消费品以旧换新政策的通知", "b",
     "https://www.gov.cn/zhengce/zhengceku/202512/content_7053236.htm"),
    ("f-sme-loan", "关于实施中小微企业贷款贴息政策的通知", "b",
     "https://jrs.mof.gov.cn/zhengcefabu/phjr/202601/t20260119_3982158.htm"),
    ("f-newquality", "中共中央 国务院关于发展新质生产力的意见", "b",
     "https://www.gov.cn/zhengce/202610/content_7082821.htm"),
    # ---- 2026 财税与产业政策（扩充语料） ----
    ("f-vat-reg", "中华人民共和国增值税法实施条例", "b",
     "https://www.gov.cn/zhengce/content/202512/content_7053149.htm"),
    ("f-export-refund", "关于调整光伏等产品出口退税政策的公告", "b",
     "https://fgk.chinatax.gov.cn/zcfgk/c102416/c5246745/content.html"),
    ("f-gov-procure", "关于在政府采购中实施本国产品标准及相关政策的通知", "b",
     "https://www.gov.cn/gongbao/2025/issue_12346/202510/content_7044731.html"),
    ("f-elder-care", "向中度以上失能老年人发放养老服务消费补贴项目", "c",
     "https://www.gov.cn/zhengce/zhengceku/202507/content_7033332.htm"),
    ("f-private-guarantee", "关于实施民间投资专项担保计划的通知", "b",
     "https://www.gov.cn/zhengce/202601/content_7056655.htm"),
    ("f-gov-fund", "关于加强政府投资基金布局规划和投向指导的工作办法（试行）", "b",
     "https://www.gov.cn/zhengce/zhengceku/202601/content_7054552.htm"),
    ("f-equip-loan", "关于优化实施设备更新贷款财政贴息政策的通知", "b",
     "https://jrs.mof.gov.cn/zhengcefabu/phjr/202601/t20260119_3982162.htm"),
    ("f-service-loan", "关于优化实施服务业经营主体贷款贴息政策的通知", "b",
     "https://www.mof.gov.cn/gkml/caizhengwengao/wg2026/wg202602/202607/P020260724553770724090.pdf"),
    ("f-fiscal-finance", "关于进一步做好财政金融协同促内需政策有关工作的通知", "b",
     "https://jrs.mof.gov.cn/zhengcefabu/phjr/202608/t20260820_3995853.htm"),
    ("f-consumption", "2026 年消费品以旧换新 2500 亿元与消费新场景试点", "b",
     "https://www.mof.gov.cn/zhengwuxinxi/caizhengxinwen/202610/t20261009_4002434.htm"),
    ("f-service-consumption", "关于加快培育服务消费新增长点工作方案的通知", "b",
     "https://www.gov.cn/zhengce/content/202601/content_7056518.htm"),
    ("f-sci-finance", "关于金融支持国际科技创新中心建设的指导意见", "b",
     "https://www.gov.cn/lianbo/202610/content_7083749.htm"),
]


def fetch_html(url: str, retries: int = 1) -> str:
    for attempt in range(retries + 1):
        try:
            r = subprocess.run(
                [EDGE, "--headless=new", "--disable-gpu", "--no-sandbox",
                 "--virtual-time-budget=8000", "--dump-dom", url],
                capture_output=True, timeout=90,
            )
            html = r.stdout.decode("utf-8", errors="ignore")
            if len(html) > 3000:
                return html
        except Exception:
            pass
        if attempt < retries:
            time.sleep(2)
    return ""


# 常见正文容器：gov.cn、税务系统、地方政务站的正文区
CONTENT_CONTAINERS = [
    r'<div[^>]*id="UCAP-CONTENT"[^>]*>([\s\S]*?)</div>\s*</div>',
    r'<div[^>]*class="[^"]*TRS_Editor[^"]*"[^>]*>([\s\S]*?)</div>',
    r'<div[^>]*class="[^"]*article[_-]?content[^"]*"[^>]*>([\s\S]*?)</div>',
    r'<article[^>]*>([\s\S]*?)</article>',
]


def extract_text(html: str) -> str:
    body = re.sub(r"<script[\s\S]*?</script>", " ", html)
    body = re.sub(r"<style[\s\S]*?</style>", " ", body)
    body = re.sub(r"<nav[\s\S]*?</nav>", " ", body)
    body = re.sub(r"<footer[\s\S]*?</footer>", " ", body)

    # 优先从正文容器取，避免只抓到摘要页的导语
    for pattern in CONTENT_CONTAINERS:
        m = re.search(pattern, body, re.S)
        if m and len(m.group(1)) > 1500:
            body = m.group(1)
            break

    paras = re.findall(r"<p[^>]*>([\s\S]*?)</p>", body)
    texts: list[str] = []
    for p in paras:
        t = re.sub(r"<[^>]+>", "", p)
        t = re.sub(r"&nbsp;|&#160;", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        if len(t) >= 12:
            texts.append(t)
    return "\n".join(texts)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="已存在的条目也重新抓取")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    index: list[dict] = []
    if INDEX.exists():
        index = json.loads(INDEX.read_text(encoding="utf-8"))
    done = {item["id"] for item in index}

    for sid, title, audience, url in SOURCES:
        path = OUT_DIR / f"{sid}.txt"
        if path.exists() and not args.force and sid in done:
            print(f"[skip] {sid}")
            continue

        print(f"[fetch] {sid} {title[:28]}…", flush=True)
        html = fetch_html(url)
        text = extract_text(html)
        if len(text) < 300:
            print(f"  ! 正文过短（{len(text)} 字），跳过")
            continue

        path.write_text(text, encoding="utf-8")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        record = {
            "id": sid,
            "title": title,
            "audience": audience,
            "url": url,
            "chars": len(text),
            "paragraphs": text.count("\n") + 1,
            "sha256_16": digest,
            "fetched_at": datetime.now().isoformat(timespec="seconds"),
        }
        index = [item for item in index if item["id"] != sid] + [record]
        INDEX.write_text(
            json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"  ok {len(text)} 字")
        time.sleep(1.5)

    print(f"\n完成：{len(index)} 条语料 -> {OUT_DIR}")


if __name__ == "__main__":
    main()
