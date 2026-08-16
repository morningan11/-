# TerraForm Studio · 地形塑造

> 一句话，把自然语言变成可以旋转、可以打印的三维地形模型。

TerraForm Studio 是一个面向地理教学、科学普及与创客场景的 AI 地形生成工具。用户只需输入一段中文描述，例如“珠穆朗玛峰，陡峭岩壁与冰川槽谷”“一座被火山湖包围的海岛”“喀斯特峡谷与蜿蜒河谷”，系统就会自动完成语义理解、地貌参数提取、高程网格生成和三维网格建模，并在浏览器中实时预览，同时支持下载 STL / OBJ 模型文件用于 3D 打印或进一步编辑。

## 项目简介

本项目完整打通了“自然语言 → 地形参数 → 高程场 → 三维模型”的全链路，既可以作为地理课堂的互动教具，也可以用于科普展台、创客作品和数字内容创作。

- **前端**：单页交互界面，使用 Three.js 实时渲染地形预览、等高线和可旋转视角。
- **后端**：FastAPI 服务，负责 AI 语义解析、程序化地形生成、真实高程数据接入以及 STL / OBJ 导出。
- **模型输出**：可直接用于 3D 打印的水密三角网格模型。

## 核心亮点

- **自然语言驱动**：不需要学习建模软件，输入一句话即可生成地形。
- **六大基础地貌**：山岳、海岛、峡谷、沙丘、高原、丘陵，覆盖常见教学地貌类型。
- **真实地名与高程常识**：内置大量中外著名山脉、高原、盆地、峡谷、湖泊的坐标与海拔参考。
- **真实高程数据增强**：可按地名接入 AWS SRTM 全球高程数据，让模型更接近真实地形。
- **可打印的模型输出**：生成带底座、水密的 STL / OBJ 文件，适合 3D 打印。
- **实时交互预览**：Three.js 网格预览、海拔标注、等高线叠加。
- **无密钥也能运行**：未配置大模型密钥时自动降级为本地规则解析，保证整条链路可用。

## 支持的地貌类型

| 类型 | 英文标识 | 典型描述示例 |
| --- | --- | --- |
| 山岳 / 山脉 | `mountain` | 珠穆朗玛峰、泰山、黄山、天山、祁连山、秦岭 |
| 海岛 / 火山岛 | `island` | 火山海岛、珊瑚礁、环礁、海滩 |
| 峡谷 | `canyon` | 雅鲁藏布大峡谷、长江三峡、喀斯特河谷 |
| 沙丘 / 沙漠 | `dune` | 撒哈拉、戈壁、沙丘链 |
| 高原 / 台地 | `plateau` | 青藏高原、云贵高原、黄土高原 |
| 丘陵 | `hills` | 低矮起伏的丘陵地貌 |

## 内置的著名地貌（节选）

系统内置了大量中外著名地貌的坐标与海拔参考，包括但不限于：

**山脉与山峰**

珠穆朗玛峰、卓奥友峰、洛子峰、马卡鲁峰、泰山、黄山、华山、恒山、天山、长白山、祁连山、秦岭、太行山、富士山、梅里雪山、玉龙雪山、四姑娘山。

**高原 / 盆地 / 峡谷**

青藏高原、云贵高原、黄土高原、四川盆地、塔里木盆地、柴达木盆地、雅鲁藏布大峡谷、金沙江大峡谷、长江三峡。

**湖泊 / 沙地 / 其他**

青海湖、纳木错、羊卓雍措、泸沽湖、撒哈拉沙漠、戈壁、张家界、九寨沟、黄龙、桂林、阳朔、丹霞山、稻城亚丁。

> 真实高程数据为按需在线获取；若无网络或超时，会自动切换为程序化噪声地形，保证生成流程不中断。

## 工作原理

```text
用户输入文字
      │
      ▼
① 语义解析   llm_client.py
      自然语言 → TerrainParams（地貌类型、地名、海拔、起伏度、尺寸等）
      │
      ▼
② 高程生成   terrain_generator.py / dem_client.py
      真实 SRTM 高程 或 程序化模板 + Perlin 噪声 → 高程网格
      │
      ▼
③ 网格建模   touchterrain_export.py / mesh_export.py
      高程网格 → 水密三角网格 → STL / OBJ
      │
      ▼
④ 前端预览   index.html
      Three.js 实时渲染预览网格、等高线和海拔信息
```

### 各步骤说明

1. **语义解析**：优先调用阿里云百炼 DashScope 大模型，把自由文本转换为结构化地形参数；未配置密钥时自动降级为本地关键词 + 地名库规则解析。
2. **高程生成**：先按地名尝试获取真实 SRTM 高程数据；失败或未匹配时，使用“地貌形状模板 + 多 octave Perlin 噪声”程序化生成。
3. **网格建模**：使用 TouchTerrain 网格引擎或内置规则网格，生成带底座、可打印的水密 STL / OBJ。
4. **前端预览**：后端返回低精度高程网格 JSON，前端用 Three.js 搭建立体地形并支持旋转、缩放、下载。

## 项目结构

```text
.
├── index.html                         # 前端交互界面（Three.js 预览）
├── render.yaml                        # 云平台部署配置（可选）
├── terraform-studio-backend/
│   └── backend/
│       ├── app/
│       │   ├── main.py                # FastAPI 路由与静态服务
│       │   ├── config.py              # 环境变量配置
│       │   ├── schemas.py             # 数据结构
│       │   ├── llm_client.py          # 自然语言 → 地形参数
│       │   ├── dem_client.py          # 真实高程数据接入
│       │   ├── terrain_generator.py   # 程序化高程生成
│       │   ├── touchterrain_export.py # TouchTerrain 网格导出
│       │   ├── mesh_export.py         # 内置规则网格导出
│       │   └── vendor/touchterrain/   # 精简自带的网格引擎
│       ├── generated/                 # 运行时模型输出（已 gitignore）
│       ├── requirements.txt
│       └── .env.example
└── README.md
```

## 快速开始

### 1. 安装依赖

```bash
cd terraform-studio-backend/backend
python -m venv venv

# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 2. 配置环境变量（可选）

```bash
cp .env.example .env       # Windows 使用: copy .env.example .env
```

按需填写 `DASHSCOPE_API_KEY`、`DASHSCOPE_BASE_URL`、`DASHSCOPE_MODEL`。不填写也能以规则解析模式运行。

### 3. 启动服务

```bash
uvicorn app.main:app --reload --port 8000
```

浏览器打开：

- 前端页面：http://localhost:8000
- 接口文档：http://localhost:8000/docs

## 主要接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查 |
| POST | `/api/parse` | 文本 → 结构化地形参数 |
| POST | `/api/generate` | 文本 → 地形模型（返回预览网格 + 下载链接） |
| GET | `/api/download/{id}/{stl\|obj}` | 下载生成的模型文件 |

## 技术栈

- **前端**：原生 HTML / CSS / JavaScript + Three.js
- **后端**：Python + FastAPI + Uvicorn
- **数据与计算**：NumPy、SciPy、Rasterio、noise
- **模型导出**：numpy-stl、TouchTerrain 网格引擎
- **大模型**：阿里云百炼 DashScope（OpenAI 兼容接口）

## 注意事项

- `.env` 不提交到仓库，真实密钥请配置在服务器环境变量中。
- `generated/`、DEM 缓存、`__pycache__` 等运行时产物已通过 `.gitignore` 排除。
- 首次接入真实高程数据需要联网；离线环境会自动降级为程序化地形。
