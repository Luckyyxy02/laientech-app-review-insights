import json
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="LaienTech iOS Review Agent - Offline Demo", layout="wide")

DATA_PATH = Path(__file__).with_name("demo_data.json")
data = json.loads(DATA_PATH.read_text(encoding="utf-8"))

st.title("LaienTech iOS 应用审查分析与版本规划 Agent")
st.caption("离线演示模式：无需 API Key、无需联网。完整展示 Review → REQ → TC 追溯闭环。")

st.warning(
    "说明：当前页面使用内置示例评论演示完整流程，不代表实时抓取结果。"
    "正式在线版本应通过美国 App Store 获取真实评论。"
)

app_url = st.text_input(
    "App Store 链接（演示）",
    value="https://apps.apple.com/us/app/workout-for-women-home-gym/id839285684"
)

goal = st.text_area(
    "分析目标",
    value="识别用户主要问题、功能需求，并形成版本规划、测试用例和追溯闭环。"
)

constraints = st.text_area(
    "限制条件",
    value="评论数据应来自美国 App Store；离线演示使用内置美国区示例评论结构。"
)

if st.button("开始离线演示", type="primary"):
    with st.status("正在执行离线 Agent 流程", expanded=True) as status:
        st.write("阶段 1/10：确定目标与分析范围")
        st.write("阶段 2/10：载入美国区示例评论")
        st.write("阶段 3/10：评论清洗与结构化")
        st.write("阶段 4/10：动态分类与证据提取")
        st.write("阶段 5/10：识别问题、需求与不确定性")
        st.write("阶段 6/10：生成 Requirement ID")
        st.write("阶段 7/10：生成 Test Case ID")
        st.write("阶段 8/10：建立 Review → REQ → TC Traceability")
        st.write("阶段 9/10：计算 Coverage")
        st.write("阶段 10/10：生成 PRD、测试用例和最终输出")
        status.update(label="离线演示完成", state="complete")

    st.subheader("执行概览")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Reviews", len(data["reviews"]))
    c2.metric("Requirements", len(data["requirements"]))
    c3.metric("Test Cases", len(data["test_cases"]))
    c4.metric("Full Chain Coverage", f"{data['traceability']['full_chain_coverage']:.0%}")

    st.subheader("Reviews")
    rows = []
    for item in data["analysis"]:
        src = item["source_review"]
        rows.append({
            "Review ID": src["review_id"],
            "日期": src["date"],
            "评分": src["rating"],
            "评论": src["content"],
            "情感": item["sentiment"],
            "动态主题": "；".join(item["topics"]),
            "问题": "；".join(item["complaint"]),
            "需求": "；".join(item["feature_request"]),
            "不确定": item["is_uncertain"],
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True)

    st.subheader("Requirements")
    st.dataframe(pd.DataFrame(data["requirements"]), use_container_width=True)

    st.subheader("Test Cases")
    st.dataframe(pd.DataFrame(data["test_cases"]), use_container_width=True)

    st.subheader("Traceability Matrix")
    st.dataframe(pd.DataFrame(data["traceability"]["matrix"]), use_container_width=True)

    st.subheader("Coverage Report")
    c1, c2, c3 = st.columns(3)
    c1.metric("Review → REQ", f"{data['traceability']['review_to_requirement_coverage']:.0%}")
    c2.metric("REQ → TC", f"{data['traceability']['requirement_to_test_case_coverage']:.0%}")
    c3.metric("Full Chain", f"{data['traceability']['full_chain_coverage']:.0%}")

    st.subheader("PRD 草稿")
    st.markdown(Path(__file__).with_name("sample_PRD.md").read_text(encoding="utf-8"))

    st.subheader("测试用例草稿")
    st.markdown(Path(__file__).with_name("sample_test_cases.md").read_text(encoding="utf-8"))

    st.subheader("最终交付")
    output_bytes = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    st.download_button(
        "下载离线演示完整 JSON",
        data=output_bytes,
        file_name="offline_demo_output.json",
        mime="application/json",
    )
