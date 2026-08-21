# LaienTech iOS Review Agent — Ultimate Source Package

本源码包包含两个版本：

## 1. online_version
正式在线版：
- 输入 US/CN App Store 链接
- 仅解析 App ID
- 评论数据固定抓取美国 App Store
- AI 动态分析
- Review ID / Requirement ID / Test Case ID
- Traceability Matrix
- Coverage Report
- PRD / Test Cases 自动生成
- 需要网络与 OpenAI API Key

## 2. offline_demo
离线演示版：
- 无需 OpenAI API Key
- 无需联网
- 使用内置示例评论演示完整工作流
- 不冒充实时 App Store 数据
- 可展示 Review → REQ → TC、Coverage、PRD、Test Cases

## 正式版启动
进入 online_version：

```bash
pip install -r requirements.txt
```

将 env.txt 复制并改名为 .env，填入 OpenAI API Key，然后：

```bash
streamlit run app.py
```

## 离线版启动
进入 offline_demo：

```bash
pip install -r requirements.txt
streamlit run app.py
```
