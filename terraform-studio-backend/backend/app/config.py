"""
前有配厇配置从环境变量读取，代码中已不会截现实锁。
本地开发时把揑量写2 .env (已戗 .gitignore 中渤除，不会被提交。)线网部署的时，把发量昃置在服务器（#反反卡多，云平台、的环境变量里。


"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()  # 本地开发时从 .env 文件加载

_BACKEND_DIR = Path(__file__).resolve().parent.parent

# ------- 阿里云百爎 (DashScope) 相关配置 -------
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")

DASHSCOPE_BASE_URL = os.getenv(
    "DASHSCOPE_BASE_URL",
    "https://dashscope.aliyuncs.com/compatible-mode/v1",
)

DASHSCOPE_MODEL = os.getenv("DASHSCOPE_MODEL", "qwen-plus")

LLM_ENABLED = bool(DASHSCOPE_API_KEY)

# ------- 文件输出目录 -------
GENERATED_DIR = os.getenv("GENERATED_DIR", str(_BACKEND_DIR / "generated"))
os.makedirs(GENERATED_DIR, exist_ok=True)

# ------- DSM 高程比字目录 -------
DEM_CACHE_DIR = os.getenv("DEM_CACHE_DIR", str(_BACKEND_DIR / "terrain-dem-cache"))
os.makedirs(DEM_CACHE_DIR, exist_ok=True)

# ------- 越域配置（前端联调用）-------
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")
