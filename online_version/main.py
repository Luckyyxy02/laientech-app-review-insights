import os
import re
import json
from collections import Counter
from pathlib import Path
from typing import List, Dict, Any, Tuple

from dotenv import load_dotenv
from app_store_scraper import AppStore
from openai import OpenAI


load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

if not OPENAI_API_KEY:
    raise RuntimeError(
        "未检测到 OPENAI_API_KEY。请将 env.txt 复制并改名为 .env，然后填写有效 API Key。"
    )

client = OpenAI(
    api_key=OPENAI_API_KEY,
    base_url=OPENAI_BASE_URL,
)

REVIEW_COUNTRY = "us"


PROMPT_CLASSIFY_BATCH = """
你是产品分析专家，请动态分析下面一批美国 App Store 用户评论。

必须严格输出 JSON 数组，不允许输出 Markdown，不允许输出额外文字。

规则：
1. 输出数组长度必须与输入评论数量一致，顺序完全一致。
2. 不依赖固定关键词表或预定义议题分类，应动态归纳。
3. 每个元素必须包含：
   sentiment: "positive" | "negative" | "neutral"
   topics: string[]
   praise: string[]
   complaint: string[]
   feature_request: string[]
   evidence: string
   is_uncertain: boolean
4. topics 为评论涉及的产品主题。
5. praise 为明确认可点。
6. complaint 为明确问题、Bug 或不满。
7. feature_request 为明确新增或改进需求。
8. evidence 用简短中文说明判断依据，不得编造。
9. 证据不足或表达模糊时 is_uncertain=true。
10. 不允许补充评论未表达的事实。
"""


def parse_app_store_url(app_url: str) -> Tuple[str, str]:
    if not app_url or not app_url.strip():
        raise ValueError("App Store 链接不能为空。")

    app_url = app_url.strip()

    id_match = re.search(r"/id(\d+)", app_url)
    if not id_match:
        raise ValueError("无法从链接中解析 App ID，请检查链接格式。")

    app_id = id_match.group(1)

    country_match = re.search(r"apps\.apple\.com/([a-zA-Z]{2})/", app_url)
    link_country = country_match.group(1).lower() if country_match else "unknown"

    return app_id, link_country


def fetch_reviews(app_id: str, how_many: int = 300):
    app = AppStore(
        country=REVIEW_COUNTRY,
        app_id=app_id,
    )
    app.review(how_many=how_many)
    return app.reviews


def clean_reviews(raw_reviews) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    clean_list = []
    seen = set()

    stats = {
        "raw_count": len(raw_reviews),
        "removed_empty_or_short": 0,
        "removed_duplicates": 0,
        "clean_count": 0,
    }

    for r in raw_reviews:
        content = (r.get("review") or "").strip()

        if len(content) < 5:
            stats["removed_empty_or_short"] += 1
            continue

        content = re.sub(r"\s+", " ", content)

        if content in seen:
            stats["removed_duplicates"] += 1
            continue
        seen.add(content)

        rating = r.get("rating")
        date_obj = r.get("date")
        date_text = (
            date_obj.strftime("%Y-%m-%d")
            if hasattr(date_obj, "strftime")
            else str(date_obj or "")
        )

        clean_list.append({
            "review_id": f"REV-{len(clean_list)+1:04d}",
            "rating": rating,
            "content": content,
            "date": date_text,
        })

    stats["clean_count"] = len(clean_list)
    return clean_list, stats


def _extract_json_array(text: str):
    text = (text or "").strip()

    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

    start = text.find("[")
    end = text.rfind("]")

    if start == -1 or end == -1:
        raise ValueError("模型返回中未找到 JSON 数组。")

    return json.loads(text[start:end + 1])


def analyze_reviews_batch(
    reviews: List[Dict[str, Any]],
    batch_size: int = 15,
) -> List[Dict[str, Any]]:
    analyzed = []

    for start in range(0, len(reviews), batch_size):
        batch = reviews[start:start + batch_size]

        payload = [
            {
                "review_id": item["review_id"],
                "rating": item.get("rating"),
                "content": item["content"],
            }
            for item in batch
        ]

        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": PROMPT_CLASSIFY_BATCH,
                },
                {
                    "role": "user",
                    "content": "请分析以下评论：\n"
                    + json.dumps(payload, ensure_ascii=False),
                },
            ],
            temperature=0.1,
        )

        parsed = _extract_json_array(
            response.choices[0].message.content
        )

        if len(parsed) != len(batch):
            raise ValueError(
                f"AI 返回 {len(parsed)} 条结果，但当前批次输入 {len(batch)} 条。"
            )

        for source_review, result in zip(batch, parsed):
            result.setdefault("sentiment", "neutral")
            result.setdefault("topics", [])
            result.setdefault("praise", [])
            result.setdefault("complaint", [])
            result.setdefault("feature_request", [])
            result.setdefault("evidence", "")
            result.setdefault("is_uncertain", False)
            result["source_review"] = source_review
            analyzed.append(result)

    return analyzed


def aggregate(all_analyzed: List[Dict[str, Any]]) -> Dict[str, Any]:
    stat = {
        "total": len(all_analyzed),
        "positive": 0,
        "negative": 0,
        "neutral": 0,
        "uncertain_count": 0,
        "topics": [],
        "praise": [],
        "complaint": [],
        "feature_request": [],
    }

    for item in all_analyzed:
        sentiment = item.get("sentiment", "neutral")
        if sentiment not in {"positive", "negative", "neutral"}:
            sentiment = "neutral"

        stat[sentiment] += 1

        if item.get("is_uncertain"):
            stat["uncertain_count"] += 1

        stat["topics"].extend(item.get("topics") or [])
        stat["praise"].extend(item.get("praise") or [])
        stat["complaint"].extend(item.get("complaint") or [])
        stat["feature_request"].extend(item.get("feature_request") or [])

    return stat


def top_items(items: List[str], limit: int = 10):
    cleaned = [str(x).strip() for x in items if str(x).strip()]
    return Counter(cleaned).most_common(limit)


def build_requirements(
    analyzed: List[Dict[str, Any]],
    max_requirements: int = 8,
) -> List[Dict[str, Any]]:
    counter = Counter()

    for item in analyzed:
        for request in item.get("feature_request") or []:
            request = str(request).strip()
            if request:
                counter[request] += 1

    requirements = []

    for idx, (request_text, count) in enumerate(
        counter.most_common(max_requirements),
        start=1,
    ):
        linked_reviews = []

        for item in analyzed:
            if request_text in (item.get("feature_request") or []):
                src = item["source_review"]

                linked_reviews.append({
                    "review_id": src["review_id"],
                    "date": src.get("date"),
                    "rating": src.get("rating"),
                    "content": src.get("content"),
                    "evidence": item.get("evidence", ""),
                })

        priority = "P0" if idx <= 2 else ("P1" if idx <= 5 else "P2")

        requirements.append({
            "requirement_id": f"REQ-{idx:03d}",
            "title": request_text,
            "priority": priority,
            "occurrence_count": count,
            "source_review_ids": [x["review_id"] for x in linked_reviews],
            "source_reviews": linked_reviews,
            "is_hypothesis": len(linked_reviews) == 0,
        })

    return requirements


def build_test_cases(
    requirements: List[Dict[str, Any]],
    analyzed: List[Dict[str, Any]],
    max_problem_cases: int = 6,
) -> List[Dict[str, Any]]:
    cases = []
    case_no = 1

    for req in requirements:
        cases.append({
            "test_case_id": f"TC-{case_no:03d}",
            "requirement_id": req["requirement_id"],
            "title": f"验证需求：{req['title']}",
            "type": "feature",
            "precondition": "已进入与该需求相关的功能页面。",
            "steps": [
                f"执行与“{req['title']}”对应的用户操作。",
                "检查功能结果和异常状态。",
            ],
            "expected_result": "功能符合需求定义，流程可完成且无阻塞。",
            "source_review_ids": req["source_review_ids"],
        })
        case_no += 1

    complaints = []
    for item in analyzed:
        for complaint in item.get("complaint") or []:
            complaint = str(complaint).strip()
            if complaint:
                complaints.append(complaint)

    for complaint, _count in Counter(complaints).most_common(max_problem_cases):
        source_ids = []

        for item in analyzed:
            if complaint in (item.get("complaint") or []):
                source_ids.append(item["source_review"]["review_id"])

        cases.append({
            "test_case_id": f"TC-{case_no:03d}",
            "requirement_id": None,
            "title": f"问题回归：{complaint}",
            "type": "regression",
            "precondition": "安装目标测试版本。",
            "steps": [
                f"复现与“{complaint}”相关的典型场景。",
                "连续执行关键操作并观察稳定性。",
            ],
            "expected_result": "问题不再出现，功能运行稳定。",
            "source_review_ids": source_ids,
        })
        case_no += 1

    return cases


def build_traceability(
    reviews: List[Dict[str, Any]],
    requirements: List[Dict[str, Any]],
    test_cases: List[Dict[str, Any]],
) -> Dict[str, Any]:
    review_ids = {r["review_id"] for r in reviews}
    requirement_ids = {r["requirement_id"] for r in requirements}
    test_case_ids = {t["test_case_id"] for t in test_cases}

    requirement_links = []
    for req in requirements:
        for rev_id in req["source_review_ids"]:
            requirement_links.append({
                "review_id": rev_id,
                "requirement_id": req["requirement_id"],
            })

    test_links = []
    for tc in test_cases:
        if tc.get("requirement_id"):
            test_links.append({
                "test_case_id": tc["test_case_id"],
                "requirement_id": tc["requirement_id"],
            })

    covered_requirements = {
        x["requirement_id"]
        for x in test_links
    }

    traced_requirements = {
        x["requirement_id"]
        for x in requirement_links
    }

    req_total = len(requirement_ids)
    tc_total = len(test_case_ids)

    req_to_review_coverage = (
        len(traced_requirements) / req_total
        if req_total else 1.0
    )

    req_to_tc_coverage = (
        len(covered_requirements) / req_total
        if req_total else 1.0
    )

    fully_traced_requirements = (
        traced_requirements & covered_requirements
    )

    full_chain_coverage = (
        len(fully_traced_requirements) / req_total
        if req_total else 1.0
    )

    orphan_requirements = sorted(
        requirement_ids - traced_requirements
    )

    uncovered_requirements = sorted(
        requirement_ids - covered_requirements
    )

    orphan_test_cases = sorted(
        tc["test_case_id"]
        for tc in test_cases
        if not tc.get("requirement_id")
        and not tc.get("source_review_ids")
    )

    matrix = []

    for tc in test_cases:
        req_id = tc.get("requirement_id")

        if req_id:
            req = next(
                (r for r in requirements if r["requirement_id"] == req_id),
                None,
            )

            if req:
                for rev_id in req["source_review_ids"] or [None]:
                    matrix.append({
                        "review_id": rev_id,
                        "requirement_id": req_id,
                        "test_case_id": tc["test_case_id"],
                        "status": (
                            "FULL"
                            if rev_id
                            else "HYPOTHESIS"
                        ),
                    })
        else:
            for rev_id in tc.get("source_review_ids") or [None]:
                matrix.append({
                    "review_id": rev_id,
                    "requirement_id": None,
                    "test_case_id": tc["test_case_id"],
                    "status": "REVIEW_TO_TC" if rev_id else "ORPHAN",
                })

    return {
        "review_count": len(review_ids),
        "requirement_count": req_total,
        "test_case_count": tc_total,
        "review_to_requirement_coverage": round(req_to_review_coverage, 4),
        "requirement_to_test_case_coverage": round(req_to_tc_coverage, 4),
        "full_chain_coverage": round(full_chain_coverage, 4),
        "orphan_requirements": orphan_requirements,
        "uncovered_requirements": uncovered_requirements,
        "orphan_test_cases": orphan_test_cases,
        "matrix": matrix,
    }


def build_investigation(stats: Dict[str, Any]) -> Dict[str, Any]:
    total = max(stats.get("total", 0), 1)

    return {
        "positive_ratio": round(stats.get("positive", 0) / total, 4),
        "negative_ratio": round(stats.get("negative", 0) / total, 4),
        "uncertain_ratio": round(stats.get("uncertain_count", 0) / total, 4),
        "top_topics": top_items(stats.get("topics", []), 10),
        "top_praise": top_items(stats.get("praise", []), 8),
        "top_complaints": top_items(stats.get("complaint", []), 8),
        "top_feature_requests": top_items(stats.get("feature_request", []), 8),
        "limitations": [
            "App Store 评论属于自愿反馈样本，不能代表全部用户。",
            "仅使用美国 App Store 评论，不代表其他国家或地区用户。",
            "低频需求和高不确定反馈需要额外证据验证。",
        ],
    }


def generate_prd(
    app_id: str,
    stats: Dict[str, Any],
    requirements: List[Dict[str, Any]],
    user_goal: str,
    constraints: str,
    output_path: str = "PRD.md",
):
    lines = [
        f"# App {app_id} 产品需求文档（PRD）",
        "",
        "> 数据源：美国 App Store 用户评论",
        "",
        "## 1. 分析目标",
        user_goal or "识别用户问题、需求，并形成版本规划与测试依据。",
        "",
        "## 2. 限制条件",
        constraints or "无额外限制。",
        "",
        "## 3. 数据概况",
        f"- 有效评论：{stats.get('total', 0)}",
        f"- 正向：{stats.get('positive', 0)}",
        f"- 负向：{stats.get('negative', 0)}",
        f"- 中性：{stats.get('neutral', 0)}",
        f"- 不确定：{stats.get('uncertain_count', 0)}",
        "",
        "## 4. 需求清单",
    ]

    if not requirements:
        lines.append("- 暂无足够明确的需求。")

    for req in requirements:
        lines += [
            f"### {req['requirement_id']} [{req['priority']}] {req['title']}",
            f"- 出现次数：{req['occurrence_count']}",
            f"- 来源评论 ID：{', '.join(req['source_review_ids']) or '无'}",
            f"- 是否假设：{'是' if req['is_hypothesis'] else '否'}",
            "",
        ]

    lines += [
        "## 5. 版本规划",
        "",
        "### V1.0",
        "- 优先处理 P0 需求。",
        "- 优先处理高频稳定性和流程阻塞问题。",
        "",
        "### V2.0",
        "- 处理 P1 需求。",
        "- 根据新评论重新验证优先级。",
        "",
        "### 后续版本",
        "- P2 和低频需求保持观察。",
    ]

    Path(output_path).write_text("\n".join(lines), encoding="utf-8")


def generate_test_cases_md(
    test_cases: List[Dict[str, Any]],
    output_path: str = "test_cases.md",
):
    lines = [
        "# 测试用例",
        "",
        "> 测试用例与需求、原始评论保持可追溯关系。",
        "",
    ]

    for tc in test_cases:
        lines += [
            f"## {tc['test_case_id']} {tc['title']}",
            f"- 类型：{tc['type']}",
            f"- 关联需求：{tc.get('requirement_id') or '无（问题回归）'}",
            f"- 来源评论 ID：{', '.join(tc.get('source_review_ids') or []) or '无'}",
            f"- 前置条件：{tc['precondition']}",
            "- 步骤：",
        ]

        for step in tc["steps"]:
            lines.append(f"  - {step}")

        lines += [
            f"- 预期结果：{tc['expected_result']}",
            "",
        ]

    Path(output_path).write_text("\n".join(lines), encoding="utf-8")


def generate_traceability_report(
    traceability: Dict[str, Any],
    output_path: str = "traceability_report.md",
):
    lines = [
        "# Traceability Coverage Report",
        "",
        f"- Review 数：{traceability['review_count']}",
        f"- Requirement 数：{traceability['requirement_count']}",
        f"- Test Case 数：{traceability['test_case_count']}",
        f"- Review → REQ 覆盖率：{traceability['review_to_requirement_coverage']:.2%}",
        f"- REQ → TC 覆盖率：{traceability['requirement_to_test_case_coverage']:.2%}",
        f"- Review → REQ → TC 全链路覆盖率：{traceability['full_chain_coverage']:.2%}",
        "",
        "## 未追溯需求",
        str(traceability["orphan_requirements"]),
        "",
        "## 未被测试覆盖的需求",
        str(traceability["uncovered_requirements"]),
        "",
        "## 孤立测试用例",
        str(traceability["orphan_test_cases"]),
    ]

    Path(output_path).write_text("\n".join(lines), encoding="utf-8")


def run_workflow(
    app_url: str,
    count: int = 300,
    batch_size: int = 15,
    user_goal: str = "",
    constraints: str = "",
):
    app_id, link_country = parse_app_store_url(app_url)

    raw = fetch_reviews(
        app_id=app_id,
        how_many=count,
    )

    clean, cleaning_stats = clean_reviews(raw)

    analyzed = analyze_reviews_batch(
        clean,
        batch_size=batch_size,
    )

    stats = aggregate(analyzed)
    investigation = build_investigation(stats)

    requirements = build_requirements(analyzed)
    test_cases = build_test_cases(
        requirements=requirements,
        analyzed=analyzed,
    )

    traceability = build_traceability(
        reviews=clean,
        requirements=requirements,
        test_cases=test_cases,
    )

    output = {
        "app_id": app_id,
        "input_link_country": link_country,
        "review_country": REVIEW_COUNTRY,
        "user_goal": user_goal,
        "constraints": constraints,
        "requested_count": count,
        "cleaning": cleaning_stats,
        "statistics": stats,
        "investigation": investigation,
        "reviews": clean,
        "analysis": analyzed,
        "requirements": requirements,
        "test_cases": test_cases,
        "traceability": traceability,
    }

    with open("output_result.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    generate_prd(
        app_id=app_id,
        stats=stats,
        requirements=requirements,
        user_goal=user_goal,
        constraints=constraints,
        output_path="PRD.md",
    )

    generate_test_cases_md(
        test_cases=test_cases,
        output_path="test_cases.md",
    )

    generate_traceability_report(
        traceability=traceability,
        output_path="traceability_report.md",
    )

    return output


if __name__ == "__main__":
    url = (
        "https://apps.apple.com/us/app/"
        "workout-for-women-home-gym/id839285684"
    )

    result = run_workflow(
        app_url=url,
        count=100,
        batch_size=15,
        user_goal="识别用户问题、需求并形成可追溯版本规划。",
        constraints="只使用美国 App Store 评论。",
    )

    print(json.dumps(result["traceability"], ensure_ascii=False, indent=2))
