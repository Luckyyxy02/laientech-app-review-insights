# LaienTech Offline Demo

这是一个无需 OpenAI API Key、无需联网的 Streamlit 离线演示版本。

## 作用
- 展示完整 UI
- 展示 Review → Requirement → Test Case
- 展示 Traceability Matrix
- 展示 Coverage Report
- 展示 PRD / Test Cases

## 重要说明
离线模式使用内置示例评论，仅用于演示流程和工程设计。
它不应被描述为本次运行实时抓取的 App Store 数据。

## 运行步骤

1. 安装 Python 3.9+
2. 打开终端进入此文件夹
3. 安装依赖：

```bash
pip install -r requirements.txt
```

4. 启动：

```bash
streamlit run app.py
```

5. 浏览器打开后点击“开始离线演示”

无需 `.env`，无需 API Key。
