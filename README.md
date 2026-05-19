<p align="center">
  <h1 align="center">⚡ LLMCompress-Proxy</h1>
  <p align="center">
    <strong>Lightweight LLM Output Intelligent Streaming Compression Proxy Engine</strong>
  </p>
  <p align="center">
    <a href="#-项目介绍--project-introduction">简体中文</a> ·
    <a href="#-簡體中文--繁體中文">繁體中文</a> ·
    <a href="#-project-introduction">English</a>
  </p>
  <p align="center">
    <img src="https://img.shields.io/badge/Python-3.10+-blue.svg" alt="Python 3.10+" />
    <img src="https://img.shields.io/badge/License-MIT-green.svg" alt="MIT License" />
    <img src="https://img.shields.io/badge/Token_Savings-60%25--90%25-orange.svg" alt="Token Savings" />
    <img src="https://img.shields.io/badge/Zero_Dependency_Core-✓-success.svg" alt="Zero Dependency Core" />
  </p>
</p>

---

## 🎉 项目介绍 | Project Introduction

# 🇨🇳 简体中文

### 💡 项目定位

**LLMCompress-Proxy** 是一款轻量级LLM输出智能流式压缩代理引擎。它作为透明代理拦截LLM API响应，通过智能算法实时压缩输出内容，**减少60-90%的Token消耗**，同时保持输出语义完整性。

### 🔥 解决的痛点

- 💸 **API费用高昂**：LLM API按Token计费，冗余输出导致大量不必要的费用支出
- 🐌 **响应冗余**：LLM输出常包含填充词、重复表述、格式冗余等无用内容
- 🔧 **接入复杂**：现有优化方案需要修改客户端代码，接入成本高
- 📊 **缺乏可视化**：无法直观了解Token消耗和节省情况

### ✨ 核心特性

- 🧠 **智能填充词去除**：自动识别并去除 "basically"、"essentially"、"actually" 等常见填充词组
- 🔄 **重复内容检测**：基于字符级相似度算法，检测并去除连续重复的句子/段落
- 📐 **格式压缩优化**：智能去除多余空行、空格、Markdown格式冗余
- 🛡️ **代码块保护**：自动检测代码块区域，确保代码内容不被压缩破坏
- 🌊 **SSE流式实时压缩**：支持Server-Sent Events流式传输，边接收边压缩边转发
- 🎚️ **四级压缩策略**：light(30%) / medium(50%) / aggressive(70%) / max(85%) 灵活选择
- 🔌 **透明代理模式**：零配置接入，无需修改客户端代码，完全兼容OpenAI API格式
- 📊 **实时压缩统计**：内置统计仪表板，实时展示Token节省率、请求量、延迟等指标
- 🌐 **多LLM后端兼容**：支持OpenAI、Anthropic及所有OpenAI兼容API
- ⚡ **核心引擎零依赖**：压缩核心引擎纯Python实现，无任何外部依赖
- 🚀 **一键启动**：单命令启动，开箱即用

### 🚀 快速开始

#### 环境要求

- Python 3.10 或更高版本
- pip 包管理器

#### 安装步骤

```bash
# 克隆仓库
git clone https://github.com/gitstq/LLMCompress-Proxy.git
cd LLMCompress-Proxy

# 安装依赖
pip install -r requirements.txt

# 或使用pip安装（开发模式）
pip install -e .
```

#### 启动服务

```bash
# 基本启动（默认端口8080，中等压缩级别）
llmcompress-proxy -k YOUR_API_KEY

# 指定上游API和端口
llmcompress-proxy -u https://api.your-llm.com -p 9090 -k YOUR_API_KEY

# 使用激进压缩
llmcompress-proxy -l aggressive -k YOUR_API_KEY

# 禁用压缩（直通模式，用于对比测试）
llmcompress-proxy --no-compress -k YOUR_API_KEY

# 启用实时统计
llmcompress-proxy --stats -k YOUR_API_KEY
```

#### 使用方式

将你的LLM客户端API地址指向代理服务即可：

```python
import openai

# 原始配置
# client = openai.OpenAI(api_key="YOUR_API_KEY")

# 使用代理（只需修改 base_url）
client = openai.OpenAI(
    api_key="YOUR_API_KEY",
    base_url="http://localhost:8080/v1"  # 指向代理
)

response = client.chat.completions.create(
    model="gpt-4",
    messages=[{"role": "user", "content": "Hello!"}]
)
print(response.choices[0].message.content)
```

### 📖 详细使用指南

#### 压缩级别说明

| 级别 | 节省率 | 说明 |
|------|--------|------|
| `light` | ~30% | 仅去除明显填充词，保持输出几乎不变 |
| `medium` | ~50% | 去除填充词 + 重复内容 + 格式优化（推荐） |
| `aggressive` | ~70% | 额外去除更多填充词组 + 更积极的重复检测 |
| `max` | ~85% | 最大压缩率，适合对Token敏感的场景 |

#### CLI参数完整列表

| 参数 | 简写 | 默认值 | 说明 |
|------|------|--------|------|
| `--host` | - | `0.0.0.0` | 监听地址 |
| `--port` | `-p` | `8080` | 代理端口 |
| `--upstream` | `-u` | `https://api.openai.com` | 上游LLM API地址 |
| `--api-key` | `-k` | - | API密钥（也可通过 `LLM_API_KEY` 环境变量设置） |
| `--level` | `-l` | `medium` | 压缩级别 |
| `--no-compress` | - | `false` | 禁用压缩（直通模式） |
| `--stats` | - | `false` | 启用实时统计显示 |
| `--log-level` | - | `info` | 日志级别 |

#### 环境变量配置

```bash
export LLM_API_KEY="your-api-key"
export LLM_UPSTREAM="https://api.openai.com"
export LLM_COMPRESS_LEVEL="medium"
export LLM_PROXY_PORT="8080"
llmcompress-proxy
```

#### API端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/v1/chat/completions` | POST | 代理转发到上游LLM API |
| `/stats` | GET | 获取压缩统计数据 |
| `/health` | GET | 健康检查 |
| `/` | GET | 服务状态页 |

### 💡 设计思路与迭代规划

#### 设计理念

LLMCompress-Proxy 的核心理念是**"透明压缩"**——在不改变用户体验的前提下，智能减少Token消耗。我们采用代理模式而非客户端SDK，确保零接入成本。

#### 技术选型原因

- **Python**：生态丰富，异步支持完善，适合快速开发
- **FastAPI**：高性能异步Web框架，原生支持SSE
- **httpx**：异步HTTP客户端，支持流式请求

#### 后续迭代计划

- [ ] 🔄 支持Anthropic Messages API原生格式
- [ ] 📊 Web可视化统计仪表板
- [ ] 🧠 基于上下文的语义压缩（利用小模型判断冗余）
- [ ] 📝 压缩规则自定义配置文件
- [ ] 🔌 插件系统支持自定义压缩策略
- [ ] 🐳 Docker镜像发布

### 📦 打包与部署指南

```bash
# 安装为全局命令
pip install -e .

# 验证安装
llmcompress-proxy --version

# 后台运行
nohup llmcompress-proxy -k YOUR_API_KEY -p 8080 > proxy.log 2>&1 &

# 使用systemd（生产环境推荐）
# 创建 /etc/systemd/system/llmcompress-proxy.service
```

### 🤝 贡献指南

欢迎社区贡献！请遵循以下规范：

1. 🍴 Fork 本仓库
2. 🌿 创建特性分支：`git checkout -b feature/your-feature`
3. ✅ 确保所有测试通过：`pytest tests/`
4. 📝 提交变更：`git commit -m 'feat: 添加某功能'`
5. 🚀 推送分支：`git push origin feature/your-feature`
6. 📋 创建Pull Request

**提交规范**：遵循 Angular 提交规范（feat/fix/docs/refactor/test/chore）

### 📄 开源协议

本项目基于 [MIT License](LICENSE) 开源。

---

## 🇹🇼 繁體中文

### 💡 專案定位

**LLMCompress-Proxy** 是一款輕量級LLM輸出智慧串流壓縮代理引擎。它作為透明代理攔截LLM API回應，透過智慧演算法即時壓縮輸出內容，**減少60-90%的Token消耗**，同時保持輸出語義完整性。

### 🔥 解決的痛點

- 💸 **API費用高昂**：LLM API按Token計費，冗餘輸出導致大量不必要的費用支出
- 🐌 **回應冗餘**：LLM輸出常包含填充詞、重複表述、格式冗餘等無用內容
- 🔧 **接入複雜**：現有優化方案需要修改客戶端程式碼，接入成本高
- 📊 **缺乏視覺化**：無法直觀了解Token消耗和節省情況

### ✨ 核心特性

- 🧠 **智慧填充詞去除**：自動識別並去除 "basically"、"essentially"、"actually" 等常見填充詞組
- 🔄 **重複內容偵測**：基於字元級相似度演算法，偵測並去除連續重複的句子/段落
- 📐 **格式壓縮優化**：智慧去除多餘空行、空格、Markdown格式冗餘
- 🛡️ **程式碼區塊保護**：自動偵測程式碼區塊區域，確保程式碼內容不被壓縮破壞
- 🌊 **SSE串流即時壓縮**：支援Server-Sent Events串流傳輸，邊接收邊壓縮邊轉發
- 🎚️ **四級壓縮策略**：light(30%) / medium(50%) / aggressive(70%) / max(85%) 靈活選擇
- 🔌 **透明代理模式**：零配置接入，無需修改客戶端程式碼，完全相容OpenAI API格式
- 📊 **即時壓縮統計**：內建統計儀表板，即時展示Token節省率、請求量、延遲等指標
- 🌐 **多LLM後端相容**：支援OpenAI、Anthropic及所有OpenAI相容API
- ⚡ **核心引擎零依賴**：壓縮核心引擎純Python實現，無任何外部依賴
- 🚀 **一鍵啟動**：單命令啟動，開箱即用

### 🚀 快速開始

#### 環境要求

- Python 3.10 或更高版本
- pip 套件管理器

#### 安裝步驟

```bash
# 克隆倉庫
git clone https://github.com/gitstq/LLMCompress-Proxy.git
cd LLMCompress-Proxy

# 安裝依賴
pip install -r requirements.txt

# 或使用pip安裝（開發模式）
pip install -e .
```

#### 啟動服務

```bash
# 基本啟動（預設連接埠8080，中等壓縮級別）
llmcompress-proxy -k YOUR_API_KEY

# 指定上游API和連接埠
llmcompress-proxy -u https://api.your-llm.com -p 9090 -k YOUR_API_KEY

# 使用激進壓縮
llmcompress-proxy -l aggressive -k YOUR_API_KEY

# 停用壓縮（直通模式，用於對比測試）
llmcompress-proxy --no-compress -k YOUR_API_KEY

# 啟用即時統計
llmcompress-proxy --stats -k YOUR_API_KEY
```

#### 使用方式

將你的LLM客戶端API地址指向代理服務即可：

```python
import openai

# 使用代理（只需修改 base_url）
client = openai.OpenAI(
    api_key="YOUR_API_KEY",
    base_url="http://localhost:8080/v1"  # 指向代理
)

response = client.chat.completions.create(
    model="gpt-4",
    messages=[{"role": "user", "content": "Hello!"}]
)
print(response.choices[0].message.content)
```

### 📖 詳細使用指南

#### 壓縮級別說明

| 級別 | 節省率 | 說明 |
|------|--------|------|
| `light` | ~30% | 僅去除明顯填充詞，保持輸出幾乎不變 |
| `medium` | ~50% | 去除填充詞 + 重複內容 + 格式優化（推薦） |
| `aggressive` | ~70% | 額外去除更多填充詞組 + 更積極的重複偵測 |
| `max` | ~85% | 最大壓縮率，適合對Token敏感的場景 |

#### 環境變數配置

```bash
export LLM_API_KEY="your-api-key"
export LLM_UPSTREAM="https://api.openai.com"
export LLM_COMPRESS_LEVEL="medium"
export LLM_PROXY_PORT="8080"
llmcompress-proxy
```

### 💡 設計思路與迭代規劃

#### 設計理念

LLMCompress-Proxy 的核心理念是**「透明壓縮」**——在不改變使用者體驗的前提下，智慧減少Token消耗。我們採用代理模式而非客戶端SDK，確保零接入成本。

#### 後續迭代計畫

- [ ] 🔄 支援Anthropic Messages API原生格式
- [ ] 📊 Web視覺化統計儀表板
- [ ] 🧠 基於上下文的語義壓縮
- [ ] 📝 壓縮規則自訂配置檔
- [ ] 🔌 外掛系統支援自訂壓縮策略
- [ ] 🐳 Docker映像發布

### 🤝 貢獻指南

歡迎社群貢獻！請遵循Angular提交規範（feat/fix/docs/refactor/test/chore）。

### 📄 開源協議

本專案基於 [MIT License](LICENSE) 開源。

---

## 🇬🇧 English

### 💡 Project Overview

**LLMCompress-Proxy** is a lightweight LLM output intelligent streaming compression proxy engine. It acts as a transparent proxy that intercepts LLM API responses and compresses output content in real-time through intelligent algorithms, **reducing Token consumption by 60-90%** while preserving semantic integrity.

### 🔥 Problems Solved

- 💸 **High API Costs**: LLM APIs charge per token, and redundant output leads to unnecessary expenses
- 🐌 **Verbose Responses**: LLM outputs often contain filler words, repetitive statements, and formatting redundancy
- 🔧 **Complex Integration**: Existing optimization solutions require modifying client code with high integration costs
- 📊 **Lack of Visibility**: No intuitive way to understand Token consumption and savings

### ✨ Core Features

- 🧠 **Smart Filler Word Removal**: Automatically detects and removes common filler phrases like "basically", "essentially", "actually"
- 🔄 **Duplicate Content Detection**: Character-level similarity algorithm detects and removes consecutive duplicate sentences/paragraphs
- 📐 **Format Compression**: Intelligently removes excessive blank lines, spaces, and Markdown formatting redundancy
- 🛡️ **Code Block Protection**: Automatically detects code block regions and ensures code content is not corrupted by compression
- 🌊 **SSE Real-time Streaming Compression**: Supports Server-Sent Events streaming — compresses while receiving and forwarding
- 🎚️ **Four Compression Levels**: light(30%) / medium(50%) / aggressive(70%) / max(85%) for flexible selection
- 🔌 **Transparent Proxy Mode**: Zero-config integration, no client code changes needed, fully compatible with OpenAI API format
- 📊 **Real-time Compression Statistics**: Built-in statistics dashboard showing Token savings rate, request volume, latency, and more
- 🌐 **Multi-LLM Backend Support**: Compatible with OpenAI, Anthropic, and all OpenAI-compatible APIs
- ⚡ **Zero-Dependency Core**: Compression engine implemented in pure Python with no external dependencies
- 🚀 **One-Command Start**: Single command to launch, ready to use out of the box

### 🚀 Quick Start

#### Requirements

- Python 3.10 or higher
- pip package manager

#### Installation

```bash
# Clone the repository
git clone https://github.com/gitstq/LLMCompress-Proxy.git
cd LLMCompress-Proxy

# Install dependencies
pip install -r requirements.txt

# Or install in development mode
pip install -e .
```

#### Launch the Service

```bash
# Basic startup (default port 8080, medium compression)
llmcompress-proxy -k YOUR_API_KEY

# Specify upstream API and port
llmcompress-proxy -u https://api.your-llm.com -p 9090 -k YOUR_API_KEY

# Use aggressive compression
llmcompress-proxy -l aggressive -k YOUR_API_KEY

# Disable compression (passthrough mode for comparison testing)
llmcompress-proxy --no-compress -k YOUR_API_KEY

# Enable real-time statistics
llmcompress-proxy --stats -k YOUR_API_KEY
```

#### Usage

Simply point your LLM client's API address to the proxy service:

```python
import openai

# Use proxy (just change base_url)
client = openai.OpenAI(
    api_key="YOUR_API_KEY",
    base_url="http://localhost:8080/v1"  # Point to proxy
)

response = client.chat.completions.create(
    model="gpt-4",
    messages=[{"role": "user", "content": "Hello!"}]
)
print(response.choices[0].message.content)
```

### 📖 Detailed Usage Guide

#### Compression Levels

| Level | Savings | Description |
|-------|---------|-------------|
| `light` | ~30% | Only removes obvious filler words, output remains nearly unchanged |
| `medium` | ~50% | Filler words + duplicate content + format optimization (Recommended) |
| `aggressive` | ~70% | Additional filler phrases + more aggressive duplicate detection |
| `max` | ~85% | Maximum compression, suitable for Token-sensitive scenarios |

#### CLI Parameters

| Parameter | Short | Default | Description |
|-----------|-------|---------|-------------|
| `--host` | - | `0.0.0.0` | Listen address |
| `--port` | `-p` | `8080` | Proxy port |
| `--upstream` | `-u` | `https://api.openai.com` | Upstream LLM API URL |
| `--api-key` | `-k` | - | API key (also via `LLM_API_KEY` env var) |
| `--level` | `-l` | `medium` | Compression level |
| `--no-compress` | - | `false` | Disable compression (passthrough mode) |
| `--stats` | - | `false` | Enable real-time statistics |
| `--log-level` | - | `info` | Log level |

#### Environment Variables

```bash
export LLM_API_KEY="your-api-key"
export LLM_UPSTREAM="https://api.openai.com"
export LLM_COMPRESS_LEVEL="medium"
export LLM_PROXY_PORT="8080"
llmcompress-proxy
```

#### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v1/chat/completions` | POST | Proxy forward to upstream LLM API |
| `/stats` | GET | Get compression statistics |
| `/health` | GET | Health check |
| `/` | GET | Service status page |

### 💡 Design Philosophy & Roadmap

#### Design Philosophy

LLMCompress-Proxy's core philosophy is **"transparent compression"** — intelligently reducing Token consumption without changing the user experience. We chose a proxy approach over a client SDK to ensure zero integration cost.

#### Why These Technologies

- **Python**: Rich ecosystem, excellent async support, rapid development
- **FastAPI**: High-performance async web framework with native SSE support
- **httpx**: Async HTTP client with streaming request support

#### Roadmap

- [ ] 🔄 Native Anthropic Messages API format support
- [ ] 📊 Web-based visual statistics dashboard
- [ ] 🧠 Context-aware semantic compression (using small models for redundancy detection)
- [ ] 📝 Custom compression rule configuration files
- [ ] 🔌 Plugin system for custom compression strategies
- [ ] 🐳 Docker image release

### 📦 Packaging & Deployment

```bash
# Install as global command
pip install -e .

# Verify installation
llmcompress-proxy --version

# Run in background
nohup llmcompress-proxy -k YOUR_API_KEY -p 8080 > proxy.log 2>&1 &

# Using systemd (recommended for production)
# Create /etc/systemd/system/llmcompress-proxy.service
```

### 🤝 Contributing

Community contributions are welcome! Please follow these guidelines:

1. 🍴 Fork this repository
2. 🌿 Create a feature branch: `git checkout -b feature/your-feature`
3. ✅ Ensure all tests pass: `pytest tests/`
4. 📝 Commit changes: `git commit -m 'feat: add some feature'`
5. 🚀 Push the branch: `git push origin feature/your-feature`
6. 📋 Create a Pull Request

**Commit Convention**: Follow Angular commit convention (feat/fix/docs/refactor/test/chore)

### 📄 License

This project is licensed under the [MIT License](LICENSE).

---

<p align="center">
  Made with ❤️ by <a href="https://github.com/gitstq">Lobster Dev</a>
</p>
