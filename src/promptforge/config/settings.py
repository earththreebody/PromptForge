import sys
from pathlib import Path

# 项目根目录
if getattr(sys, "frozen", False):
    # 打包模式：使用 EXE 所在的目录作为根目录
    PROJECT_DIR = Path(sys.executable).parent
else:
    # 开发模式：使用当前文件路径推断项目根目录
    PROJECT_DIR = Path(__file__).parent.parent.parent.parent

APP_NAME = "PromptForge"
DATA_DIR = PROJECT_DIR / "data"
BACKUP_DIR = PROJECT_DIR / "backups"
DB_NAME = "prompts.db"
DB_PATH = DATA_DIR / DB_NAME
DB_URL = f"sqlite:///{DB_PATH}"

# Ensure directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
