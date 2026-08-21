# LaienTech iOS Review Agent - Traceability Final

## 核心能力

该版本不仅完成评论分析，还实现：

- Review ID
- Requirement ID
- Test Case ID
- Review → REQ → TC 全链路追溯
- Traceability Matrix
- Coverage Report
- Orphan Requirement 检查
- Uncovered Requirement 检查
- Orphan Test Case 检查
- JSON Schema
- Acceptance Criteria
- Streamlit UI

## 美国区数据规则

无论输入：

```text
https://apps.apple.com/us/...
```

还是：

```text
https://apps.apple.com/cn/...
```

实际评论抓取都固定：

```python
country="us"
```

## 运行

1. 安装依赖

```bash
pip install -r requirements.txt
```

2. 将 `env.txt` 复制并改名为 `.env`

3. 填写 OpenAI API Key

4. 启动

```bash
streamlit run app.py
```

## 真实运行输出

```text
output_result.json
PRD.md
test_cases.md
traceability_report.md
```

## Traceability 定义

完整链路：

```text
Review
  ↓
Requirement
  ↓
Test Case
```

例如：

```text
REV-0012
  ↓
REQ-002
  ↓
TC-002
```

## Coverage

程序自动计算：

- Review → REQ Coverage
- REQ → TC Coverage
- Review → REQ → TC Full Chain Coverage

并识别：

- 没有 Review 证据的需求
- 没有 Test Case 覆盖的需求
- 没有来源或需求关联的 Test Case
