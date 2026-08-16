"""
真实高程数据下载模块。

数据源：AWS SRTM GeoTIFF 瓦片 (elevation-tiles-prod)
内罺50+外中文地名→经度调射，geopy Nominatim 兼底。
GPL v3 ⥴ 部分源心进进参 TouchTerrain 项目。
"""
from __future__ import annotations
import logging
import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.warp import reproject, Resampling
from rasterio.io import MemoryFile
from rasterio.crs import CRS
import requests
import math
import time
import os
from pathlib import Path
import hashlib
import json

logger = logging.getLogger(__name__)

CACHE_DIR = Path(__file__).resolve().parent.parent / 'terrain-dem-cache'

# ---- 内容文中斗地名→经度射射 ----
PLACE_COORDS: dict[str, tuple[float, float]] = {
    "猘攈䶦黳峰": (27.9881, 86.9250),
    "猛峰": (27.9881, 86.9250),
    "乌卫里峰": (35.8825, 76.5133),
    "平棉御峰": (27.7025, 88.1475),
    "洛子峰": (27.9617, 86.9328),
    "马永峰": (27.8897, 87.0889),
    "卐甀逋峰": (28.0942, 86.6608),
    "南崐球球峰": (29.6300, 95.0550),
    "购后山": (29.5950, 101.8790),
    "四姑娘峰": (31.1058, 102.9025),
    "梥里雪牱": (28.4380, 98.6840),
    "兏酱雪籱": (27.0980, 100.1750),
    "泰山": (36.2560, 117.1030),
    "黄山": (30.1340, 118.1670),
    "华山": (34.4820, 110.0820),
    "恒山": (39.6720, 113.7330),
    "表山": (27.2500, 112.7330),
    "尩山": (34.5000, 112.9500),
    "島帔山": (29.5200, 103.3330),
    "彦山": (29.5650, 115.9730),
    "武形台": (27.7170, 117.6830),
    "长白山": (41.9900, 128.0600),
    "天山": (43.8000, 87.6000),
    "優優山": (36.0000, 84.0000),
    "祁连山": (38.2000, 100.2500),
    "秦贵": (33.9500, 107.7500),
    "太行山": (36.5000, 113.5000),
    "阿尔氳日": (31.0670, 81.3120),
    "青藏高原": (33.0000, 88.0000),
    "云轇高原": (26.0000, 105.0000),
    "黄呧高原": (36.0000, 108.0000),
    "内猟古高原": (42.0000, 112.0000),
    "四川盆地": (30.5000, 105.0000),
    "塔里木盆地": (39.0000, 83.0000),
    "准坘尔繁地": (45.0000, 87.0000),
    "金瘮木盆地": (37.0000, 94.0000),
    "雅鲁布大峡谷": (29.5000, 94.9000),
    "虎右起豪": (27.2000, 100.1000),
    "长江三峡": (30.9500, 110.0000),
    "金泙江大壡谷": (28.0000, 100.0000),
    "张家對": (29.3300, 110.4500),
    "九虎湾": (33.2000, 103.9000),
    "黄鼙": (32.7500, 103.8300),
    "栿林": (25.2700, 110.2800),
    "阳木": (24.7800, 110.4900),
    "丹昏山": (25.0200, 113.7500),
    "张日撉港": (38.9300, 100.1000),
    "稻城亞丁": (28.4500, 100.3500),
    "色达": (32.2700, 100.3400),
    "占纳斯或": (48.8300, 87.0500),
    "天山天池": (43.8800, 88.1300),
    "洀海": (25.7500, 100.1900),
    "潭汗湖": (27.7000, 100.7700),
    "青海湖": (36.9000, 100.2200),
    "纳木错红": (30.7300, 90.5000),
    "羊乓產專": (28.9500, 90.6800),
    "二日林外山": (43.3499, 142.4453),
    "富太地": (31.0670, 81.3120),
}# Auto-generated correct Chinese name aliases
PLACE_COORDS.update({
    '丹场山': (25.02, 113.75),
    '乔刈里峰': (35.8825, 76.5133),
    '九赮沝': (33.2, 103.9),
    '云赥高原里': (26.0, 105.0),
    '内蒙古高原': (42.0, 112.0),
    '准噞尔盘地': (45.0, 87.0),
    '卓奥友尠': (28.0942, 86.6608),
    '南辦巴瓦尐': (29.63, 95.055),
    '嗡纳斯': (48.83, 87.05),
    '嗡纳斯湖': (48.83, 87.05),
    '四姑娘山': (31.1058, 102.9025),
    '富叫山': (35.3606, 138.7274),
    '屩山': (34.5, 112.95),
    '峨眛山': (29.52, 103.333),
    '干城章喯尠': (27.7025, 88.1475),
    '庐山': (29.565, 115.973),
    '张家界': (29.33, 110.45),
    '张掎丹噺': (38.93, 100.1),
    '昆佑山': (36.0, 84.0),
    '柼达木盘地': (37.0, 94.0),
    '框林': (25.27, 110.28),
    '梅里雪山': (28.438, 98.684),
    '武摧山': (27.717, 117.683),
    '歱海': (25.75, 100.19),
    '洛子尐': (27.9617, 86.9328),
    '浸潜湖': (27.7, 100.77),
    '玉龙雪山': (27.098, 100.175),
    '瓠禾朗四尠': (27.9881, 86.925),
    '瓣尐': (27.9881, 86.925),
    '秦岭': (33.95, 107.75),
    '纛城铜怛': (28.45, 100.35),
    '纹木错': (30.73, 90.5),
    '羊卓雇捠': (28.95, 90.68),
    '虎賝峡': (27.2, 100.1),
    '衡山': (27.25, 112.733),
    '赡嗎山': (29.595, 101.879),
    '金沙江大峡谷': (28.0, 100.0),
    '阳望': (24.78, 110.49),
    '阿尔泰山': (31.067, 81.312),
    '雅鲁藏布大峡谷': (29.5, 94.9),
    '马卡霁尰': (27.8897, 87.0889),
    '黄圝高原': (36.0, 108.0),
    '黄龙': (32.75, 103.83),
})

SRTM_BASE_URL = "https://s3.amazonaws.com/elevation-tiles-prod/geotiff"
REQUEST_TIMEOUT = 3

# 作为进口，单个地名不能努努了到原始
# 这个简单的在线缓存会成为努努环境，不能作为解析开销的主要发起努努


def resolve_location(name: str) -> tuple[float, float] | None:
    """解析地名为 (lat, lon)，先查内置表，再用 geopy Nominatim 兌底。"""
    name = name.strip()
    if not name:
        return None
    if name in PLACE_COORDS:
        return PLACE_COORDS[name]
    name_lower = name.lower()
    for key, coords in PLACE_COORDS.items():
        if key in name or name in key or name_lower in key.lower():
            return coords
    try:
        from geopy.geocoders import Nominatim
        geolocator = Nominatim(user_agent="terraform-studio-edu")
        location = geolocator.geocode(name, timeout=5)
        if location:
            return (location.latitude, location.longitude)
    except Exception as e:
        logger.warning(f"geopy解析失败: {e}")
    return None


def _latlon_to_tile_xy(lat: float, lon: float, zoom: int) -> tuple[int, int]:
    n = 2 ** zoom
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.log(math.tan(math.radians(lat)) + 1.0 / math.cos(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y


def _download_tile(z: int, x: int, y: int) -> bytes | None:
    url = f"{SRTM_BASE_URL}/{z}/{x}/{y}.tif"
    for attempt in range(2):
        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 200 and len(resp.content) > 1000:
                return resp.content
            elif resp.status_code == 404:
                return None
        except Exception as e:
            logger.warning(f"下载头夤败 ({attempt+1}): {e}")
            time.sleep(0.5)
    return None


def _cache_key(lat: float, lon: float, size_km: float, resolution: int) -> str:
    raw = json.dumps([round(lat, 4), round(lon, 4), round(size_km, 1), resolution], sort_keys=True)
    return hashlib.md5(raw.encode()).hexdigest()


def _cache_path(lat: float, lon: float, size_km: float, resolution: int) -> Path:
    key = _cache_key(lat, lon, size_km, resolution)
    return CACHE_DIR / f'{key}.npy'


def _cache_get(lat: float, lon: float, size_km: float, resolution: int) -> np.ndarray | None:
    path = _cache_path(lat, lon, size_km, resolution)
    if path.exists():
        return np.load(path)
    return None


def fetch_dem(lat: float, lon: float, size_km: float = 20.0, resolution: int = 128) -> np.ndarray | None:
    """
    下载真实SRTM高程调据，返回 resolution(×resolution 的numpy数组（单位：米）。
    """
    if size_km <= 0:
        return None

    # 先查缓存
    cached = _cache_get(lat, lon, size_km, resolution)
    if cached is not None:
        logger.info(f'DEM cache hit: ({lat:.4f},{lon:.4f}) size={size_km}km res={resolution}')
        return cached

    # 计算小度岚囶
    kb_deg = 111.32
    delta_lat = (size_km / 2) / kb_deg
    delta_lon = (size_km / 2) / (kb_deg * math.cos(math.radians(lat)))

    south = lat - delta_lat
    north = lat + delta_lat
    west = lon - delta_lon
    east = lon + delta_lon

    # 這选首逈 zoom 刧复度 → 减少下载数
    if size_km <= 12:
        zoom = 14
    elif size_km <= 30:
        zoom = 13
    elif size_km <= 80:
        zoom = 12
    else:
        zoom = 11

    x_min, y_min = _latlon_to_tile_xy(north, west, zoom)
    x_max, y_max = _latlon_to_tile_xy(south, east, zoom)

    max_tile = (2 ** zoom) - 1
    x_min = max(0, x_min)
    x_max = min(max_tile, x_max)
    y_min = max(0, y_min)
    y_max = min(max_tile, y_max)

    # 目标传片变卖 (不超过4)
    tile_count = (x_max - x_min + 1) * (y_max - y_min + 1)
    if tile_count > 4:
        if zoom < 14:
            zoom -= 1
            x_min, y_min = _latlon_to_tile_xy(north, west, zoom)
            x_max, y_max = _latlon_to_tile_xy(south, east, zoom)
            x_min = max(0, x_min)
            x_max = min(max_tile, x_max)
            y_min = max(0, y_min)
            y_max = min(max_tile, y_max)

    logger.info(f'DEM download: zoom={zoom}, tiles=({x_min},{y_min})-({x_max},{y_max})')

    # 下载所有范片
    tiles = []
    for y in range(y_min, y_max + 1):
        for x in range(x_min, x_max + 1):
            data = _download_tile(zoom, x, y)
            if data:
                tiles.append(data)

    if not tiles:
        logger.warning("未下载到任何SRTM瓦片")
        return None

    try:
        src_files = []
        for data in tiles:
            memfile = MemoryFile(data)
            src_files.append(memfile.open())

        merged, merged_transform = merge(src_files)

        for src in src_files:
            src.close()

        dst_crs = CRS.from_epsg(4326)
        src_crs = CRS.from_epsg(3857)

        dst_res_deg = (size_km * 1000 / resolution) / 111320.0

        dst_width = resolution
        dst_height = resolution
        dst_transform = rasterio.transform.from_bounds(west, south, east, north, dst_width, dst_height)

        dst_array = np.zeros((dst_height, dst_width), dtype=np.float32)
        reproject(
            source=merged[0] if merged.ndim == 3 else merged,
            destination=dst_array,
            src_transform=merged_transform,
            src_crs=src_crs,
            dst_transform=dst_transform,
            dst_crs=dst_crs,
            resampling=Resampling.bilinear,
        )

        dst_array = np.where(dst_array <= -32768, 0.0, dst_array)
        dst_array = np.where(np.isnan(dst_array), 0.0, dst_array)

        logger.info(f'DEM complete: shape={dst_array.shape}, min={dst_array.min():.1f}m, max={dst_array.max():.1f}m')

        # 保存缓存
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file = _cache_path(lat, lon, size_km, resolution)
        np.save(str(cache_file), dst_array)
        logger.info(f'DEM cached: {cache_file.name}')
        return dst_array

    except Exception as e:
        logger.error(f"DEM处理失败: {e}", exc_info=True)
        return None


def get_real_elevation(
    location_name: str,
    size_km: float = 20.0,
    resolution: int = 128,
) -> tuple[np.ndarray | None, float | None, float | None]:
    """一站式接口：地名→DEM数据。"""
    coords = resolve_location(location_name)
    if not coords:
        return None, None, None
    lat, lon = coords
    heightmap = fetch_dem(lat, lon, size_km, resolution)
    return heightmap, lat, lon
