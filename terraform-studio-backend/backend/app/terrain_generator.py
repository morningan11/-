"""
第二步：结构化地形参数 -> 高程网格（heightmap）。

思路：每种 landform_type 对应一个"基础形状模板"（决定山峰在哪里、
峡谷怎么切、海岛的海岸线在哪），再叠加多octave的 Perlin 噪声做细节，
最后按 peak_height_m / base_elevation_m 缩放到真实高度。

这一步不依赖任何网络请求，纯数值计算，可以离线跑、方便单元测试。

后续如果要接入真实高程数据（比如 SRTM/ASTER 公开数据集，通过
opentopodata.org 等服务按经纬度查询真实高程），可以在这里加一个
"以真实数据为基底 + 噪声补细节"的模式，替换掉当前纯程序化的基础模板；
本模块预留了 real_elevation_seed 参数占位。
"""
from __future__ import annotations
import numpy as np
from noise import pnoise2

from .schemas import TerrainParams


def _fractal_noise(res: int, octaves: int, seed_offset: float, scale: float = 4.0) -> np.ndarray:
    """多octave Perlin噪声，返回归一化到 [0,1] 的 res x res 网格"""
    grid = np.zeros((res, res), dtype=np.float64)
    for y in range(res):
        for x in range(res):
            nx, ny = x / res * scale, y / res * scale
            grid[y, x] = pnoise2(
                nx + seed_offset, ny + seed_offset,
                octaves=octaves, persistence=0.5, lacunarity=2.0,
            )
    grid -= grid.min()
    if grid.max() > 0:
        grid /= grid.max()
    return grid


def _radial_falloff(res: int, ridge_count: int, sharpness: float = 2.2) -> np.ndarray:
    """生成一个或多个山峰的径向衰减基础形状，中心高、边缘低，用于 mountain/island/dune"""
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float64)
    field = np.zeros((res, res))

    rng = np.random.default_rng(42)
    centers = []
    if ridge_count == 1:
        centers = [(res / 2, res / 2)]
    else:
        for i in range(ridge_count):
            angle = 2 * np.pi * i / ridge_count
            r = res * 0.22
            cx = res / 2 + r * np.cos(angle) + rng.uniform(-res * 0.05, res * 0.05)
            cy = res / 2 + r * np.sin(angle) + rng.uniform(-res * 0.05, res * 0.05)
            centers.append((cx, cy))

    for cx, cy in centers:
        dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (res / 2)
        dist = np.clip(dist, 0, 1)
        peak = (1 - dist) ** sharpness
        field = np.maximum(field, peak)
    return field


def _canyon_shape(res: int, rng: np.random.Generator) -> np.ndarray:
    """高原基底 + 一条蜿蜒的深切河谷"""
    base = np.ones((res, res)) * 0.85
    x = np.linspace(0, 1, res)
    # 河谷中心线：用低频正弦 + 随机相位模拟蜿蜒
    center = 0.5 + 0.2 * np.sin(x * 2.5 * np.pi + rng.uniform(0, 6))
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float64) / res
    for col in range(res):
        dist = np.abs((yy[:, col]) - center[col])
        cut = np.clip(1 - dist / 0.10, 0, 1) ** 1.5
        base[:, col] -= cut * 0.8
    return np.clip(base, 0, 1)


def _dune_shape(res: int, ridge_count: int) -> np.ndarray:
    """波浪状沙丘脊，方向性条纹 + 新月形不对称"""
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float64) / res
    freq = max(2, ridge_count * 1.5)
    wave = (np.sin(xx * freq * np.pi * 2 + yy * 1.3) + 1) / 2
    asym = (np.sin(xx * freq * np.pi * 2 * 1.7) + 1) / 2 * 0.25
    return np.clip(wave * 0.75 + asym, 0, 1)


def _plateau_shape(res: int) -> np.ndarray:
    """平顶高原：中心大片近似等高的台面，边缘陡降"""
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float64)
    cx, cy = res / 2, res / 2
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (res / 2)
    dist = np.clip(dist, 0, 1)
    plateau = np.where(dist < 0.6, 1.0, np.clip(1 - (dist - 0.6) / 0.4, 0, 1) ** 1.8)
    return plateau


def _hills_shape(res: int) -> np.ndarray:
    """丘陵：没有强烈主峰，交给噪声本身表现起伏，这里给一个很平缓的基底"""
    return np.ones((res, res)) * 0.55


def generate_heightmap(params: TerrainParams, resolution: int = 128) -> np.ndarray:
    """
    返回 resolution x resolution 的高度网格，单位：米（已按 base/peak 缩放）。
    """
    rng = np.random.default_rng(abs(hash(params.location_name or params.notes)) % (2**32))
    res = resolution

    if params.landform_type == "mountain":
        base_shape = _radial_falloff(res, params.ridge_count, sharpness=2.0)
    elif params.landform_type == "island":
        base_shape = _radial_falloff(res, params.ridge_count, sharpness=1.6)
        # 海岛：低于海平面的部分直接压平成 0，模拟海面
        base_shape = np.clip((base_shape - 0.12) / 0.88, 0, 1)
    elif params.landform_type == "canyon":
        base_shape = _canyon_shape(res, rng)
    elif params.landform_type == "dune":
        base_shape = _dune_shape(res, params.ridge_count)
    elif params.landform_type == "plateau":
        base_shape = _plateau_shape(res)
    else:  # hills
        base_shape = _hills_shape(res)

    octaves = 3 + int(params.ruggedness * 4)  # 越崎岖，噪声细节层数越多
    seed_offset = float(rng.uniform(0, 1000))
    detail = _fractal_noise(res, octaves=min(octaves, 6), seed_offset=seed_offset)

    detail_weight = 0.15 + params.ruggedness * 0.35
    combined = base_shape * (1 - detail_weight) + (base_shape * detail) * detail_weight * 2
    combined = np.clip(combined, 0, 1)

    heightmap = params.base_elevation_m + combined * (params.peak_height_m - params.base_elevation_m)

    if params.landform_type == "island":
        heightmap = np.where(base_shape <= 0, 0.0, heightmap)

    return heightmap


def downsample(heightmap: np.ndarray, target: int = 48) -> np.ndarray:
    """给前端预览用的轻量网格，避免把十几万个点都传到浏览器里"""
    res = heightmap.shape[0]
    if res <= target:
        return heightmap
    step = res // target
    return heightmap[::step, ::step]
