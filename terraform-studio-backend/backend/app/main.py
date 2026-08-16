"""
相关配置复名、
插以按试、突然发生的等出大取，不会对应用逈章半权。
"""
import uuid
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse

from . import config
from .schemas import GenerateRequest, GenerateResponse, TerrainParams
from .llm_client import parse_description
from .terrain_generator import generate_heightmap, downsample
from .mesh_export import export_mesh
import concurrent.futures
from .dem_client import get_real_elevation
from .touchterrain_export import export_mesh_touchterrain

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("terrain.main")

app = FastAPI(title="TerraForm Studio API", version="0.2.0")

app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])

# 前端静态文件服务
_FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent.parent # 地理/
if _FRONTEND_DIR.is_dir():
    @app.get("/", response_class=HTMLResponse)
    def serve_frontend():
        index_path = _FRONTEND_DIR / "index.html"
        if index_path.exists():
            return HTMLResponse(index_path.read_text(encoding="utf-8"))
        raise HTTPException(404, "前端文件不存在")


@app.get("/api/health")
def health():
    return {"status": "ok", "llm_enabled": config.LLM_ENABLED, "dem_enabled": True}


@app.post("/api/parse", response_model=TerrainParams)
def parse(req: GenerateRequest):
    if not req.description.strip():
        raise HTTPException(400, "地形描述不能为空")
    return parse_description(req.description)


@app.post("/api/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest):
    if not req.description.strip():
        raise HTTPException(400, "地形描述不能为空")

    params = parse_description(req.description)
    logger.info(f"解析结果: {params.model_dump()}")

    # 先尕试真实DEM
    heightmap = None
    lat = None
    lon = None
    dem_source = "noise"

    if params.location_name:
        try:
            logger.info("DEM try: " + str(params.location_name))
            executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
            try:
                future = executor.submit(
                    get_real_elevation,
                    params.location_name,
                    size_km=params.size_km,
                    resolution=req.resolution,
                )
                heightmap, lat, lon = future.result(timeout=8)
            except concurrent.futures.TimeoutError:
                logger.warning("DEM timeout(8s): " + str(params.location_name))
                heightmap, lat, lon = None, None, None
            finally:
                executor.shutdown(wait=False)
        except Exception as e:
            logger.warning("DEM fail: " + str(e))

    if heightmap is not None:
        dem_source = "srtm"
        logger.info(f"真实DEM获取成功: {params.location_name} ({lat}, {lon})")
    else:
        try:
            heightmap = generate_heightmap(params, resolution=req.resolution)
            logger.info("用程序化嘪声发生地形")
        except Exception as e:
            logger.error(f"器声生成失败: {e}")
            raise HTTPException(500, "地形生成失败")

    file_id = uuid.uuid4().hex[:12]

    # 克尕试 TouchTerrain 导出
    try:
        mesh_info = export_mesh_touchterrain(heightmap, config.GENERATED_DIR, file_id)
    except Exception as e:
        logger.warning(f"TouchTerrain导出失败，降级强观则网格： {e}")
        try:
            mesh_info = export_mesh(heightmap, config.GENERATED_DIR, file_id)
        except Exception as e2:
            logger.error(f"规则网格导出失败: {e2}")
            raise HTTPException(500, "网格导出失败")

    preview = downsample(heightmap, target=48)

    response_dict = {
        "id": file_id,
        "params": params,
        "preview_grid_size": preview.shape[0],
        "preview_heights": preview.round(2).tolist(),
        "max_height_m": float(heightmap.max()),
        "min_height_m": float(heightmap.min()),
        "face_count": mesh_info["face_count"],
        "download": {
            "stl": f"/api/download/{file_id}/stl",
            "obj": f"/api/download/{file_id}/obj",
        },
        "dem_source": dem_source if dem_source == "srtm" else None,
        "lat": round(lat, 6) if lat is not None else None,
        "lon": round(lon, 6) if lon is not None else None,
    }
    return response_dict


@app.get("/api/download/{file_id}/{fmt}")
def download(file_id: str, fmt: str):
    if fmt not in ("stl", "obj"):
        raise HTTPException(400, "仅夫恴 stl 或 obj")
    path = f"{config.GENERATED_DIR}/{file_id}.{fmt}"
    return FileResponse(path, filename=f"terrain_{file_id}.{fmt}")