import streamlit as st
import pandas as pd

from main import run_workflow, parse_app_store_url


st.set_page_config(
    page_title="LaienTech iOS Review Agent",
    layout="wide",
)

st.title("LaienTech iOS 应用审查分析与版本规划 Agent")

st.caption(
    "Review → Requirement → Test Case 全链路可追溯；"
    "评论数据固定来自美国 App Store。"
)


st.subheader("1. 输入")

app_url = st.text_input(
    "App Store 链接",
    value=(
        "https://apps.apple.com/us/app/"
        "workout-for-women-home-gym/id839285684"
    ),
)

user_goal = st.text_area(
    "分析目标",
    value="识别主要问题、功能需求，并形成版本规划、测试用例和追溯闭环。",
)

constraints = st.text_area(
    "限制条件",
    value="评论必须来自美国 App Store；关注低评分、Bug、订阅体验和功能需求。",
)

review_num = st.number_input(
    "抓取评论数量",
    min_value=20,
    max_value=500,
    value=300,
    step=20,
)

batch_size = st.number_input(
    "AI 批量分析大小",
    min_value=5,
    max_value=30,
    value=15,
    step=5,
)


try:
    app_id, link_country = parse_app_store_url(app_url)

    st.info(
        f"App ID：{app_id}｜输入链接区域：{link_country.upper()}｜"
        f"实际评论数据源：US"
    )

except Exception as e:
    st.warning(str(e))


if st.button("开始", type="primary"):
    try:
        with st.status(
            "正在执行完整 Agent 流程",
            expanded=True,
        ) as status:

            st.write("阶段 1/10：确定目标和分析范围")
            st.write("阶段 2/10：抓取美国 App Store 评论")
            st.write("阶段 3/10：评论清洗、过滤、去重")
            st.write("阶段 4/10：AI 动态分类和证据提取")
            st.write("阶段 5/10：识别问题、不确定性和数据限制")

            result = run_workflow(
                app_url=app_url,
                count=int(review_num),
                batch_size=int(batch_size),
                user_goal=user_goal,
                constraints=constraints,
            )

            st.write("阶段 6/10：生成 Requirement ID")
            st.write("阶段 7/10：生成 Test Case ID")
            st.write("阶段 8/10：执行 Review → REQ → TC Traceability")
            st.write("阶段 9/10：计算覆盖率和孤立项")
            st.write("阶段 10/10：生成最终交付物")

            status.update(
                label="全部完成",
                state="complete",
            )


        cleaning = result["cleaning"]
        stats = result["statistics"]
        trace = result["traceability"]


        st.subheader("2. 执行概览")

        c1, c2, c3, c4, c5 = st.columns(5)

        c1.metric("原始评论", cleaning["raw_count"])
        c2.metric("清洗后评论", cleaning["clean_count"])
        c3.metric("需求数", len(result["requirements"]))
        c4.metric("测试用例数", len(result["test_cases"]))
        c5.metric("全链路覆盖率", f"{trace['full_chain_coverage']:.1%}")


        st.subheader("3. Reviews")

        review_rows = []

        for item in result["analysis"]:
            src = item["source_review"]

            review_rows.append({
                "Review ID": src["review_id"],
                "日期": src.get("date"),
                "评分": src.get("rating"),
                "评论": src.get("content"),
                "情感": item.get("sentiment"),
                "动态主题": "；".join(item.get("topics", [])),
                "问题": "；".join(item.get("complaint", [])),
                "需求": "；".join(item.get("feature_request", [])),
                "证据": item.get("evidence"),
                "不确定": item.get("is_uncertain"),
            })

        st.dataframe(
            pd.DataFrame(review_rows),
            use_container_width=True,
        )


        st.subheader("4. Requirements")

        req_rows = []

        for req in result["requirements"]:
            req_rows.append({
                "REQ ID": req["requirement_id"],
                "需求": req["title"],
                "优先级": req["priority"],
                "出现次数": req["occurrence_count"],
                "来源 Review": "，".join(req["source_review_ids"]),
                "假设": req["is_hypothesis"],
            })

        st.dataframe(
            pd.DataFrame(req_rows),
            use_container_width=True,
        )


        st.subheader("5. Test Cases")

        tc_rows = []

        for tc in result["test_cases"]:
            tc_rows.append({
                "TC ID": tc["test_case_id"],
                "关联 REQ": tc.get("requirement_id"),
                "标题": tc["title"],
                "类型": tc["type"],
                "来源 Review": "，".join(tc.get("source_review_ids") or []),
                "预期结果": tc["expected_result"],
            })

        st.dataframe(
            pd.DataFrame(tc_rows),
            use_container_width=True,
        )


        st.subheader("6. Traceability Matrix")

        st.dataframe(
            pd.DataFrame(trace["matrix"]),
            use_container_width=True,
        )


        st.subheader("7. Coverage Report")

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Review → REQ",
            f"{trace['review_to_requirement_coverage']:.1%}",
        )

        c2.metric(
            "REQ → TC",
            f"{trace['requirement_to_test_case_coverage']:.1%}",
        )

        c3.metric(
            "Review → REQ → TC",
            f"{trace['full_chain_coverage']:.1%}",
        )

        st.json({
            "orphan_requirements": trace["orphan_requirements"],
            "uncovered_requirements": trace["uncovered_requirements"],
            "orphan_test_cases": trace["orphan_test_cases"],
        })


        st.subheader("8. PRD")

        with open("PRD.md", "r", encoding="utf-8") as f:
            st.markdown(f.read())


        st.subheader("9. Test Cases 文档")

        with open("test_cases.md", "r", encoding="utf-8") as f:
            st.markdown(f.read())


        st.subheader("10. 最终交付")

        st.success(
            "已生成 output_result.json、PRD.md、test_cases.md、"
            "traceability_report.md"
        )

        for file_name, label, mime in [
            ("output_result.json", "下载完整 JSON", "application/json"),
            ("PRD.md", "下载 PRD", "text/markdown"),
            ("test_cases.md", "下载测试用例", "text/markdown"),
            (
                "traceability_report.md",
                "下载 Traceability Report",
                "text/markdown",
            ),
        ]:
            with open(file_name, "rb") as f:
                st.download_button(
                    label,
                    data=f,
                    file_name=file_name,
                    mime=mime,
                )

    except Exception as e:
        st.error("执行失败")
        st.write(str(e))
        st.info(
            "请检查网络、API Key、模型名称、App Store 链接和依赖环境。"
        )
        st.exception(e)
