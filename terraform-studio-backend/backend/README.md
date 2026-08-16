# TerraForm Studio · 后端服务

面向教学/科普场景的「自然语言 → 三维地形模型」后端。整体链路：

```
前端输入文字
     │
     ▼
POST /api/generate ──▶ app/llm_client.py      文本 → 结构化地形参数 (TerrainParams)
     │                  (调用阿里云百炼 DashScope，未配置密钥时自动降级为规则解析)
     ▼
              app/terrain_generator.py         参数 → 高程网格 (numpy 数组)
     │                  (Perlin噪声 + 地貌形状模板：山峰/海岛/峡谷/沙丘/高原)
     ▼
              app/mesh_export.py               高程网格 → STL / OBJ 三维模型文件
     │
     ▼
   返回：预览用的低精度高程网格(JSON) + 模型下载链接
```

## 目录结构

```
backend/
  app/
    main.py              FastAPI 路由
    config.py             环境变量配置（不含任何真实密钥）
    schemas.py             数据结构 (TerrainParams / 请求响应体)
    llm_client.py           自然语言解析（真实LLM + 规则降级）
    terrain_generator.py     地形高程生成算法
    mesh_export.py           网格构建与 STL/OBJ 导出
  generated/               生成的模型文件输出目录（运行时产生，不提交到git）
  requirements.txt
  .env.example              环境变量样例，复制为 .env 后填写
```

## 本地运行

```bash
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# 编辑 .env，填入你自己的 DASHSCOPE_API_KEY / DASHSCOPE_BASE_URL

uvicorn app.main:app --reload --port 8000
```

打开 http://localhost:8000/docs 可以看到自动生成的接口文档并直接测试。

**没有配置密钥也能跑**：`llm_client.py` 在检测不到 `DASHSCOPE_API_KEY` 时，
会自动切换到本地关键词规则解析器（覆盖珠峰/泰山/黄山/富士山/大峡谷/撒哈拉/青藏高原
等常见地名，以及山/岛/峡谷/沙丘/高原等地貌关键词）。这样前端同学在拿到真实密钥之前
就可以正常联调整条链路；接入真实密钥后解析会更准确、能理解更复杂自由的描述。

## ⚠️ 密钥安全（务必注意）

1. **之前在对话里发出来的那个 API Key 已经暴露，请先去阿里云百炼控制台把它吊销，重新创建一个新的。**
2. 密钥只允许出现在服务器端的环境变量 / `.env` 文件里（`.env` 已加入 `.gitignore`），
   **永远不要**把密钥写进前端代码、写进 git 仓库，或者贴在任何聊天工具里。
3. `.env.example` 里的 `DASHSCOPE_BASE_URL` 需要换成你自己账号在百炼控制台"API参考"
   页面看到的、带有你的业务空间ID(WorkspaceId)和所在地域的完整地址，例如：
   `https://<你的WorkspaceId>.cn-beijing.maas.aliyuncs.com/compatible-mode/v1`
   不同地域/不同账号的地址不同，直接照抄文档里的示例地址会连不上。
4. 部署到服务器/云平台时，在平台的"环境变量"设置里配置 `DASHSCOPE_API_KEY`，不要把
   `.env` 文件本身传到生产服务器的公开目录。

## 主要接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查，返回当前是否启用了真实LLM |
| POST | `/api/parse` | 只做第一步：文本 → 结构化地形参数，方便前端先展示"AI理解到了什么" |
| POST | `/api/generate` | 完整流程：文本 → 参数 → 建模 → 返回预览网格 + STL/OBJ 下载链接 |
| GET | `/api/download/{id}/{stl\|obj}` | 下载生成的模型文件 |

`POST /api/generate` 请求体：

```json
{ "description": "珠穆朗玛峰，陡峭岩壁与冰川槽谷，山顶常年积雪", "resolution": 128 }
```

返回示例（节选）：

```json
{
  "id": "60444f54caee",
  "params": {
    "landform_type": "mountain",
    "location_name": "珠穆朗玛峰",
    "peak_height_m": 8849,
    "ruggedness": 0.9,
    "...": "..."
  },
  "preview_grid_size": 48,
  "preview_heights": [[...], [...]],
  "download": { "stl": "/api/download/60444f54caee/stl", "obj": "/api/download/60444f54caee/obj" }
}
```

前端可以直接用 `preview_heights` 这个二维数组在 Three.js 里搭一个 `PlaneGeometry` 做实时旋转预览
（不需要等 STL 生成完），"生成教具/打印"的时候再引导用户下载 STL。

## 已知的简化 / 后续可以做的事

这是把整条链路先跑通的第一版，几个明确可以继续深入的方向：

- **真实高程数据比对**：目前地形形状是程序化模板 + 噪声生成的，风格化程度较高。
  要做到"数据意义上准确"（比如给珠峰的模型标注出真实经纬度对应的等高线），
  需要接入公开高程数据集（如 SRTM/ASTER，可通过 opentopodata.org 等服务按经纬度查询），
  用真实高程作为地形基底，再叠加细节噪声做打印可视化优化。`terrain_generator.py` 里
  预留了后续接入这类"真实数据基底"的位置。
- **异步任务队列**：现在生成是同步计算，128×128 网格在 1 秒内能完成；如果以后要做
  更高精度（比如 512×512 甚至更高）或者接入真实高程数据查询（有网络延迟），建议改成
  任务队列 + 轮询/WebSocket 推送进度，避免前端请求超时。
- **模型持久化**：目前生成的文件直接落盘在 `generated/` 目录，量大了需要换成对象存储
  （比如阿里云 OSS）并定期清理。
- **鉴权/限流**：现在接口完全开放，正式上线前需要加用户鉴权和调用频率限制，避免被刷。

## 部署建议

任意支持 Python 的服务器/容器都可以，最简单的方式：

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

生产环境建议在前面挂 Nginx 做反向代理 + HTTPS，并把 `CORS_ORIGINS` 收紧为你真实的前端域名，
不要一直用 `*`。
