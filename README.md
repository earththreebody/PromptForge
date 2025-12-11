# PromptForge

PromptForge 是一个专业的本地提示词管理工具（Prompt IDE），专为开发者和 AI 创作者设计。它提供了一个结构化、版本化且完全离线的环境来管理你的 AI 提示词。

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.12+-blue.svg)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)

## ✨ 核心特性

*   **完全本地化**: 所有数据存储在本地 SQLite 数据库中，无需联网，数据绝对安全。
*   **结构化管理**: 支持无限层级的分组（Groups）和标签（Tags）系统。
*   **变量系统**: 使用 `{{variable}}` 语法定义动态模板，支持默认值和类型定义。
*   **版本控制**: 自动记录提示词的每一次修改，支持版本回溯和对比。
*   **导入/导出**: 支持 JSON 格式的批量导入导出，方便迁移和备份。
*   **自动备份**: 内置自动备份机制，防止数据丢失。
*   **现代化 UI**: 基于 PySide6 构建的现代化界面，支持深色模式，操作流畅。
*   **便携式**: 编译后的 EXE 可随身携带，数据随行。

## 🚀 快速开始

### 运行环境要求

*   Windows 10/11
*   Python 3.12+
*   [uv](https://github.com/astral-sh/uv) (推荐) 或 pip

### 开发环境搭建

1.  **克隆仓库**
    ```bash
    git clone https://github.com/yourusername/PromptForge.git
    cd PromptForge
    ```

2.  **安装依赖**
    使用 `uv` (推荐):
    ```bash
    uv sync
    ```
    或者使用 `pip`:
    ```bash
    pip install -e .
    ```

3.  **运行应用**
    ```bash
    python launcher.py
    ```
    *首次运行时会自动初始化数据库。*

## 📦 编译打包 (Windows)

如果你想生成一个独立的 `.exe` 文件：

1.  确保已安装开发依赖：
    ```bash
    uv sync
    ```

2.  运行构建脚本：
    ```powershell
    .\scripts\build_exe.ps1
    ```

3.  构建完成后，可执行文件位于 `dist/PromptForge.exe`。
    *   首次运行 EXE 会在同级目录创建 `data` 文件夹用于存储数据。
    *   要移动程序，请同时移动 `PromptForge.exe` 和 `data` 文件夹。

## 🛠️ 项目结构

```
PromptForge/
├── src/promptforge/       # 核心源码
│   ├── models/            # SQLAlchemy 数据模型
│   ├── repository/        # 数据库访问层 (DAO)
│   ├── services/          # 业务逻辑层
│   ├── view/              # PySide6 UI 组件
│   ├── viewmodel/         # MVVM ViewModels
│   └── config/            # 配置管理
├── alembic/               # 数据库迁移脚本
├── docs/                  # 设计文档
├── scripts/               # 构建和辅助脚本
├── tests/                 # 单元测试
└── launcher.py            # 启动入口
```

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📄 许可证

本项目采用 [MIT 许可证](LICENSE)。