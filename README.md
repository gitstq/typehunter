<p align="center">
  <h1 align="center">🔍 TypeHunter</h1>
  <p align="center">
    <strong>Lightweight Python Type Hunter CLI Engine</strong><br>
    零依赖 · AST驱动 · 即时结果
  </p>
  <p align="center">
    <a href="#-简体中文">简体中文</a> •
    <a href="#-繁體中文">繁體中文</a> •
    <a href="#-english">English</a>
  </p>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.8+-blue.svg" alt="Python 3.8+">
  <img src="https://img.shields.io/badge/License-MIT-green.svg" alt="MIT License">
  <img src="https://img.shields.io/badge/Zero_Dependencies-✓-success.svg" alt="Zero Dependencies">
  <img src="https://img.shields.io/badge/Rules-11-orange.svg" alt="11 Rules">
</p>

---

<a id="-简体中文"></a>

## 🎉 项目介绍

**TypeHunter** 是一款轻量级 Python 类型猎手命令行工具，基于 Python AST 静态分析引擎，提供零依赖的类型检查、覆盖率分析与自动修复能力。

### 💡 解决的痛点

- **Mypy/Pyright 配置复杂** → TypeHunter 零配置开箱即用
- **缺少类型覆盖率可视化** → TypeHunter 提供函数级覆盖率评分与字母等级
- **类型问题修复繁琐** → TypeHunter 支持 `--fix` 一键自动修复
- **CI/CD 集成困难** → TypeHunter 原生支持 SARIF、JSON、HTML 多格式报告

### 🌟 自研差异化亮点

- **零外部依赖** — 纯 Python 标准库 + ast 模块实现，无需安装任何第三方包
- **智能类型推断** — 自动分析函数体推断返回类型，提供精准修复建议
- **11条内置规则** — 涵盖返回类型缺失、参数类型缺失、Optional简化、Any使用等
- **多格式报告** — 终端彩色输出、JSON、SARIF（CI/CD）、HTML 可视化报告
- **Git 集成** — `--git` 模式仅检查变更文件，适配代码审查流程
- **类型覆盖率分析** — 函数级覆盖率评分，字母等级（A+ ~ F），按文件可视化

---

## ✨ 核心特性

| 特性 | 描述 |
|---|---|
| 🔍 **零配置类型检查** | 无需 pyproject.toml 配置，直接运行即可 |
| 📊 **类型覆盖率评分** | 函数级覆盖率分析，A+ ~ F 字母等级 |
| 🎨 **终端彩色报告** | 美观的 TUI 风格终端输出 |
| 🔧 **自动修复** | `--fix` 一键修复简单类型问题 |
| 📋 **SARIF 输出** | 原生支持 GitHub Code Scanning |
| 📈 **HTML 报告** | 生成精美的暗色主题 HTML 可视化报告 |
| 🚀 **Git 集成** | 仅检查 git 变更文件 |
| ⚡ **极速分析** | 2300+ 行代码 0.28 秒完成检查 |
| 🏗️ **CI/CD 友好** | 退出码、严重级别过滤、忽略规则 |

---

## 🚀 快速开始

### 环境要求

- **Python 3.8+**（无其他依赖）

### 安装

```bash
# 克隆仓库
git clone https://github.com/gitstq/typehunter.git
cd typehunter

# 安装（可选）
pip install -e .
```

### 基本使用

```bash
# 检查当前目录
typehunter .

# 检查指定目录
typehunter src/

# 检查并自动修复
typehunter . --fix

# 仅显示覆盖率评分
typehunter . --score

# 仅检查 git 变更文件
typehunter . --git

# 生成 HTML 报告
typehunter . --html report.html

# 输出 JSON 格式
typehunter . --json

# 输出 SARIF 格式（CI/CD）
typehunter . --sarif

# 创建配置文件
typehunter --init

# 查看所有规则
typehunter --rules
```

### 作为模块使用

```python
from typehunter.checker import TypeChecker
from typehunter.config import Config
from pathlib import Path

config = Config(severity="warning")
checker = TypeChecker(config)
results = checker.check_files([Path("src/my_module.py")])

print(f"发现 {results.total_issues} 个类型问题")
for issue in results.issues:
    print(f"  {issue.file}:{issue.line} [{issue.code}] {issue.message}")
```

---

## 📖 详细使用指南

### 命令行参数

| 参数 | 描述 | 默认值 |
|---|---|---|
| `path` | 检查路径（文件或目录） | `.` |
| `--fix` | 自动修复简单类型问题 | `false` |
| `--json` | 输出 JSON 格式 | `false` |
| `--html FILE` | 生成 HTML 报告 | - |
| `--sarif` | 输出 SARIF 格式 | `false` |
| `--score` | 仅显示覆盖率评分 | `false` |
| `--git` | 仅检查 git 变更文件 | `false` |
| `--ignore PATTERNS` | 逗号分隔的忽略模式 | - |
| `--severity LEVEL` | 最低报告级别 | `info` |
| `--no-color` | 禁用彩色输出 | `false` |
| `--config FILE` | 配置文件路径 | 自动检测 |
| `--init` | 创建默认配置文件 | - |
| `--rules` | 列出所有规则 | - |

### 内置规则

| 代码 | 级别 | 名称 | 描述 |
|---|---|---|---|
| TH100 | ⚠️ Warning | missing-return-type | 函数缺少返回类型注解 |
| TH101 | ℹ️ Info | missing-parameter-type | 参数缺少类型注解 |
| TH102 | 💡 Hint | redundant-optional-union | Optional[Union[X, None]] 可简化 |
| TH103 | 💡 Hint | any-type-usage | 使用 Any 降低类型安全性 |
| TH104 | 💡 Hint | missing-type-comment | 复杂函数缺少类型注释 |
| TH105 | ⚠️ Warning | dynamic-type-usage | 动态类型操作可能隐藏问题 |
| TH106 | ⚠️ Warning | inconsistent-return-type | 返回语句类型不一致 |
| TH107 | ℹ️ Info | missing-class-method-types | 类方法缺少类型注解 |
| TH108 | 💡 Hint | type-alias-suggestion | 重复复杂类型应定义为别名 |
| TH109 | ℹ️ Info | untyped-decorator | 装饰器函数缺少类型注解 |
| TH110 | 💡 Hint | literal-type-suggestion | 考虑使用 Literal 类型 |

### 配置文件

创建 `.typehunter.json` 或在 `pyproject.toml` 中配置：

```json
{
  "severity": "warning",
  "ignore": ["test_*", "*_test.py", "venv/*"],
  "fix": {
    "add_return_type": true,
    "add_parameter_type": true,
    "simplify_optional": true
  },
  "coverage": {
    "minimum_score": 60
  }
}
```

---

## 💡 设计思路与迭代规划

### 设计理念

- **零依赖哲学** — 不引入任何第三方库，确保在任何 Python 环境中都能运行
- **渐进式类型检查** — 不强制要求完美类型注解，而是帮助逐步改善
- **开发者友好** — 清晰的终端输出、精准的修复建议、丰富的报告格式

### 技术选型

- **AST 分析** — 使用 Python 内置 `ast` 模块，无需编译或外部工具
- **纯 Python 实现** — 无 Rust/C 扩展，确保跨平台兼容性
- **数据类驱动** — 使用 `dataclass` 构建清晰的数据模型

### 后续迭代计划

- [ ] VS Code 扩展集成
- [ ] pre-commit hook 支持
- [ ] 类型推断引擎增强（跨文件分析）
- [ ] `from __future__ import annotations` 支持
- [ ] 类型存根（.pyi）生成
- [ ] 与 Mypy/Pyright 配置互操作

---

## 📦 打包与部署

```bash
# 安装为可执行命令
pip install -e .

# 或直接运行
PYTHONPATH=src python -m typehunter .

# 构建 sdist
python -m build --sdist
```

**兼容环境**：Python 3.8+ / Linux / macOS / Windows

---

## 🤝 贡献指南

欢迎贡献！请遵循以下规范：

1. Fork 本仓库
2. 创建特性分支：`git checkout -b feature/my-feature`
3. 提交更改：`git commit -m 'feat: add my feature'`
4. 推送分支：`git push origin feature/my-feature`
5. 提交 Pull Request

**提交规范**：`feat:` / `fix:` / `docs:` / `refactor:` / `test:` / `chore:`

---

## 📄 开源协议

本项目基于 [MIT License](LICENSE) 开源。

---

<a id="-繁體中文"></a>

## 🎉 專案介紹

**TypeHunter** 是一款輕量級 Python 類型獵手命令列工具，基於 Python AST 靜態分析引擎，提供零依賴的類型檢查、覆蓋率分析與自動修復能力。

### 💡 解決的痛點

- **Mypy/Pyright 配置複雜** → TypeHunter 零配置開箱即用
- **缺少類型覆蓋率視覺化** → TypeHunter 提供函數級覆蓋率評分與字母等級
- **類型問題修復繁瑣** → TypeHunter 支援 `--fix` 一鍵自動修復
- **CI/CD 整合困難** → TypeHunter 原生支援 SARIF、JSON、HTML 多格式報告

### 🌟 自研差異化亮點

- **零外部依賴** — 純 Python 標準庫 + ast 模組實現
- **智慧類型推斷** — 自動分析函數體推斷返回類型
- **11條內建規則** — 涵蓋返回類型缺失、參數類型缺失等
- **多格式報告** — 終端彩色輸出、JSON、SARIF、HTML 報告
- **Git 整合** — `--git` 模式僅檢查變更檔案
- **類型覆蓋率分析** — 函數級覆蓋率評分，A+ ~ F 字母等級

---

## ✨ 核心特性

| 特性 | 描述 |
|---|---|
| 🔍 **零配置類型檢查** | 無需設定檔，直接執行即可 |
| 📊 **類型覆蓋率評分** | 函數級覆蓋率分析，A+ ~ F 字母等級 |
| 🎨 **終端彩色報告** | 美觀的 TUI 風格終端輸出 |
| 🔧 **自動修復** | `--fix` 一鍵修復簡單類型問題 |
| 📋 **SARIF 輸出** | 原生支援 GitHub Code Scanning |
| 📈 **HTML 報告** | 生成精美的暗色主題 HTML 報告 |
| 🚀 **Git 整合** | 僅檢查 git 變更檔案 |
| ⚡ **極速分析** | 2300+ 行程式碼 0.28 秒完成檢查 |

---

## 🚀 快速開始

### 環境需求

- **Python 3.8+**（無其他依賴）

### 安裝

```bash
# 克隆倉庫
git clone https://github.com/gitstq/typehunter.git
cd typehunter

# 安裝（可選）
pip install -e .
```

### 基本使用

```bash
# 檢查當前目錄
typehunter .

# 檢查並自動修復
typehunter . --fix

# 僅顯示覆蓋率評分
typehunter . --score

# 生成 HTML 報告
typehunter . --html report.html

# 輸出 SARIF 格式（CI/CD）
typehunter . --sarif
```

---

## 📖 詳細使用指南

### 內建規則

| 代碼 | 級別 | 名稱 | 描述 |
|---|---|---|---|
| TH100 | ⚠️ Warning | missing-return-type | 函數缺少返回類型註解 |
| TH101 | ℹ️ Info | missing-parameter-type | 參數缺少類型註解 |
| TH102 | 💡 Hint | redundant-optional-union | Optional[Union[X, None]] 可簡化 |
| TH103 | 💡 Hint | any-type-usage | 使用 Any 降低類型安全性 |
| TH104 | 💡 Hint | missing-type-comment | 複雜函數缺少類型註釋 |
| TH105 | ⚠️ Warning | dynamic-type-usage | 動態類型操作可能隱藏問題 |
| TH106 | ⚠️ Warning | inconsistent-return-type | 返回語句類型不一致 |
| TH107 | ℹ️ Info | missing-class-method-types | 類方法缺少類型註解 |
| TH108 | 💡 Hint | type-alias-suggestion | 重複複雜類型應定義為別名 |
| TH109 | ℹ️ Info | untyped-decorator | 裝飾器函數缺少類型註解 |
| TH110 | 💡 Hint | literal-type-suggestion | 考慮使用 Literal 類型 |

---

## 💡 設計思路與迭代規劃

### 設計理念

- **零依賴哲學** — 不引入任何第三方庫
- **漸進式類型檢查** — 幫助逐步改善類型註解
- **開發者友好** — 清晰的輸出、精準的修復建議

### 後續迭代計畫

- [ ] VS Code 擴充功能整合
- [ ] pre-commit hook 支援
- [ ] 類型推斷引擎增強
- [ ] 類型存根（.pyi）生成

---

## 📦 打包與部署

```bash
pip install -e .
# 或直接執行
PYTHONPATH=src python -m typehunter .
```

**相容環境**：Python 3.8+ / Linux / macOS / Windows

---

## 🤝 貢獻指南

1. Fork 本倉庫
2. 建立特性分支：`git checkout -b feature/my-feature`
3. 提交變更：`git commit -m 'feat: add my feature'`
4. 推送分支：`git push origin feature/my-feature`
5. 提交 Pull Request

---

## 📄 開源協議

本專案基於 [MIT License](LICENSE) 開源。

---

<a id="-english"></a>

## 🎉 Introduction

**TypeHunter** is a lightweight Python type hunter CLI engine powered by AST static analysis. It provides zero-dependency type checking, coverage analysis, and auto-fix capabilities.

### 💡 Pain Points Solved

- **Complex Mypy/Pyright setup** → TypeHunter works out of the box with zero config
- **No type coverage visibility** → TypeHunter provides function-level coverage scoring with letter grades
- **Tedious type fixes** → TypeHunter supports `--fix` for one-click auto-fixing
- **CI/CD integration friction** → TypeHunter natively supports SARIF, JSON, and HTML reports

### 🌟 Unique Differentiators

- **Zero External Dependencies** — Pure Python stdlib + ast module, no third-party packages
- **Smart Type Inference** — Automatically analyzes function bodies to infer return types
- **11 Built-in Rules** — Covers missing return types, parameter types, Optional simplification, Any usage, etc.
- **Multi-format Reports** — Colorful terminal, JSON, SARIF (CI/CD), and HTML visualization
- **Git Integration** — `--git` mode checks only changed files for code review workflows
- **Type Coverage Analysis** — Function-level coverage scoring with A+ ~ F letter grades

---

## ✨ Core Features

| Feature | Description |
|---|---|
| 🔍 **Zero-config Type Checking** | No config file needed, just run it |
| 📊 **Type Coverage Score** | Function-level coverage analysis with letter grades |
| 🎨 **Colorful Terminal Output** | Beautiful TUI-style terminal display |
| 🔧 **Auto-fix** | `--fix` to automatically fix simple type issues |
| 📋 **SARIF Output** | Native GitHub Code Scanning support |
| 📈 **HTML Reports** | Generate beautiful dark-themed HTML reports |
| 🚀 **Git Integration** | Check only git-changed files |
| ⚡ **Blazing Fast** | 2300+ lines checked in 0.28 seconds |
| 🏗️ **CI/CD Friendly** | Exit codes, severity filtering, ignore patterns |

---

## 🚀 Quick Start

### Requirements

- **Python 3.8+** (no other dependencies)

### Installation

```bash
# Clone the repository
git clone https://github.com/gitstq/typehunter.git
cd typehunter

# Install (optional)
pip install -e .
```

### Basic Usage

```bash
# Check current directory
typehunter .

# Check a specific directory
typehunter src/

# Check and auto-fix
typehunter . --fix

# Show coverage score only
typehunter . --score

# Check only git-changed files
typehunter . --git

# Generate HTML report
typehunter . --html report.html

# Output JSON format
typehunter . --json

# Output SARIF format (CI/CD)
typehunter . --sarif

# Create config file
typehunter --init

# List all rules
typehunter --rules
```

### Programmatic Usage

```python
from typehunter.checker import TypeChecker
from typehunter.config import Config
from pathlib import Path

config = Config(severity="warning")
checker = TypeChecker(config)
results = checker.check_files([Path("src/my_module.py")])

print(f"Found {results.total_issues} type issues")
for issue in results.issues:
    print(f"  {issue.file}:{issue.line} [{issue.code}] {issue.message}")
```

---

## 📖 Detailed Usage Guide

### CLI Arguments

| Argument | Description | Default |
|---|---|---|
| `path` | Path to check (file or directory) | `.` |
| `--fix` | Auto-fix simple type issues | `false` |
| `--json` | Output JSON format | `false` |
| `--html FILE` | Generate HTML report | - |
| `--sarif` | Output SARIF format | `false` |
| `--score` | Show coverage score only | `false` |
| `--git` | Check only git-changed files | `false` |
| `--ignore PATTERNS` | Comma-separated ignore patterns | - |
| `--severity LEVEL` | Minimum severity level | `info` |
| `--no-color` | Disable colored output | `false` |
| `--config FILE` | Configuration file path | Auto-detect |
| `--init` | Create default config file | - |
| `--rules` | List all rules | - |

### Built-in Rules

| Code | Severity | Name | Description |
|---|---|---|---|
| TH100 | ⚠️ Warning | missing-return-type | Function missing return type annotation |
| TH101 | ℹ️ Info | missing-parameter-type | Parameter missing type annotation |
| TH102 | 💡 Hint | redundant-optional-union | Optional[Union[X, None]] can be simplified |
| TH103 | 💡 Hint | any-type-usage | Usage of Any reduces type safety |
| TH104 | 💡 Hint | missing-type-comment | Complex function missing type comment |
| TH105 | ⚠️ Warning | dynamic-type-usage | Dynamic type operations may hide issues |
| TH106 | ⚠️ Warning | inconsistent-return-type | Return statements have inconsistent types |
| TH107 | ℹ️ Info | missing-class-method-types | Class method missing type annotations |
| TH108 | 💡 Hint | type-alias-suggestion | Repeated complex type should be a type alias |
| TH109 | ℹ️ Info | untyped-decorator | Decorator function missing type annotations |
| TH110 | 💡 Hint | literal-type-suggestion | Consider using Literal type |

### Configuration

Create `.typehunter.json` or configure in `pyproject.toml`:

```json
{
  "severity": "warning",
  "ignore": ["test_*", "*_test.py", "venv/*"],
  "fix": {
    "add_return_type": true,
    "add_parameter_type": true,
    "simplify_optional": true
  },
  "coverage": {
    "minimum_score": 60
  }
}
```

---

## 💡 Design Philosophy & Roadmap

### Design Principles

- **Zero-dependency philosophy** — No third-party libraries, works in any Python environment
- **Progressive type checking** — Helps gradually improve type annotations
- **Developer-friendly** — Clear output, precise fix suggestions, rich report formats

### Technology Choices

- **AST Analysis** — Python built-in `ast` module, no compilation or external tools needed
- **Pure Python** — No Rust/C extensions for maximum cross-platform compatibility
- **Dataclass-driven** — Clean data models using Python dataclasses

### Roadmap

- [ ] VS Code extension integration
- [ ] pre-commit hook support
- [ ] Enhanced type inference (cross-file analysis)
- [ ] `from __future__ import annotations` support
- [ ] Type stub (.pyi) generation
- [ ] Mypy/Pyright config interop

---

## 📦 Packaging & Deployment

```bash
# Install as executable command
pip install -e .

# Or run directly
PYTHONPATH=src python -m typehunter .

# Build sdist
python -m build --sdist
```

**Compatible with**: Python 3.8+ / Linux / macOS / Windows

---

## 🤝 Contributing

Contributions are welcome! Please follow these guidelines:

1. Fork this repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit changes: `git commit -m 'feat: add my feature'`
4. Push branch: `git push origin feature/my-feature`
5. Submit a Pull Request

**Commit convention**: `feat:` / `fix:` / `docs:` / `refactor:` / `test:` / `chore:`

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

---

<p align="center">
  Built with ❤️ by <a href="https://github.com/gitstq">gitstq</a>
</p>
