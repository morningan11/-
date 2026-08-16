# TerraForm Studio · 地形塑造

AI 地形生成教学工具：输入自然语言描述，生成可预览、可下载的三维地形模型（STL / OBJ）。

## 项目组成

- `index.html`：前端页面，使用 Three.js 实时预览地形网格，并调用后端生成 / 下载模型。
- `terraform-studio-backend/`：FastAPI 后端，负责「自然语言 -> 地形参数 -> 高程网格 -> 三维模型」整条链路。
  - 接入阿里云百炼 DashScope 做自然语言解析；未配置密钥时自动降级为本地规则解析。
  - 支持接入 AWS SRTM 真实高程数据（`dem_client.py`）。
- `_touchterrain/`、`tt_main/`：TouchTerrain（CAGEO 版）参考源码，后端 `app/vendor/touchterrain/` 复用了其部分算法。

## 后端运行

```bash
cd terraform-studio-backend/backend
python -m venv venv

# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env   # Windows 使用: copy .env.example .env
# 按需填写 DASHSCOPE_API_KEY 等；不填也可以规则解析方式运行

uvicorn app.main:app --reload --port 8000
```

打开 http://localhost:8000 查看前端页面，http://localhost:8000/docs 查看接口文档。

## 主要接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查 |
| POST | `/api/parse` | 文本 -> 结构化地形参数 |
| POST | `/api/generate` | 文本 -> 地形模型（返回预览网格 + 下载链接） |
| GET | `/api/download/{id}/{stl|obj}` | 下载生成的模型文件 |

## 注意

- `.env` 不提交到仓库，密钥请配置在服务器环境变量中。
- 生成模型、DEM 缓存、`__pycache__` 等运行时产物已通过 `.gitignore` 排除。
