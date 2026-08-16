"""
TouchTerrain 网格导出封装。

将 heightmap (numpy, 米) 通过 TouchTerrain grid 引擎
转换为 STL/OBJ 文件，替代原有的简单规则网格导出。

GPL v3
"""
from __future__ import annotations
import numpy as np
import os
import sys
from pathlib import Path

# 确保 vendor/touchterrain 在导入路径中
_VENDOR_DIR = Path(__file__).resolve().parent / "vendor"
if str(_VENDOR_DIR) not in sys.path:
    sys.path.insert(0, str(_VENDOR_DIR))

from touchterrain import grid

import logging
logger = logging.getLogger(__name__)


def export_mesh_touchterrain(
    heightmap: np.ndarray,
    out_dir: str,
    file_id: str,
    footprint_mm: float = 200.0,
    base_thickness_mm: float = 4.0,
    z_exaggeration: float = 1.0,
) -> dict:
    """
    使用 TouchTerrain 引擎将高度图导出为 STL + OBJ。

    参数：
        heightmap: res×res 高程数组（单位：米）
        out_dir: 输出目录
        file_id: 文件ID（不含扩展名）
        footprint_mm: 模型底面边长（毫米）
        base_thickness_mm: 底座厚度（毫米）
        z_exaggeration: 垂直夸张系数

    返回：
        {"stl_path": ..., "obj_path": ..., "face_count": ...}
    """
    res = heightmap.shape[0]
    h_min = float(heightmap.min())
    h_max = float(heightmap.max())
    h_range = max(h_max - h_min, 1e-6)

    # 水平比例：footprint_mm / size_km → 这里我们直接用 pixel_mm
    pixel_mm = footprint_mm / res
    scale = 10000.0  # TouchTerrain scale factor

    # Z方向缩放：让地形起伏占 footprint 的 35%
    z_scale = footprint_mm * 0.35 / h_range * z_exaggeration

    tile_info = {
        'fileformat': 'STLb',
        'pixel_mm': pixel_mm,
        'scale': scale,
        'z_scale': z_scale,
        'min_elev': h_min,
        'max_elev': h_max,
        'tile_no_x': 1,
        'tile_no_y': 1,
        'ntilesx': 1,
        'ntilesy': 1,
        'tile_centered': True,
        'tile_width': res * pixel_mm,
        'tile_height': res * pixel_mm,
        'base_thickness_mm': base_thickness_mm,
        'use_geo_coords': None,
        'no_bottom': False,
        'no_normals': True,
        'CPU_cores_to_use': 1,
        'bottom_elevation': None,
        'bottom_image': None,
        'user_offset': 0,
        'throughwater': False,
        'clean_diags': False,
        'dirty_triangles': False,
        'smooth_borders': False,
        'have_nan': False,
        'temp_file': None,
        'full_raster_width': res,
        'full_raster_height': res,
        'have_bottom_array': False,
        'geo_transform': None,
    }

    # TouchTerrain grid 需要 padded 数组（周围一圈边）
    top_padded = np.pad(heightmap.astype(np.float64), ((1, 1), (1, 1)), 'edge')

    logger.info(f"TouchTerrain网格: res={res}, h_range={h_min:.0f}-{h_max:.0f}m, z_scale={z_scale:.4f}")

    g = grid(top_padded, None, None, tile_info)

    # 导出 STL binary
    stl_path = os.path.join(out_dir, f"{file_id}.stl")
    stl_buf = g.make_file_buffer()
    with open(stl_path, 'wb') as f:
        f.write(stl_buf)

    # 导出 OBJ
    obj_path = os.path.join(out_dir, f"{file_id}.obj")
    tile_info['fileformat'] = 'obj'
    g2 = grid(top_padded, None, None, tile_info)
    obj_buf = g2.make_file_buffer()
    with open(obj_path, 'w', encoding='utf-8') as f:
        f.write(obj_buf)

    # 估算面数
    face_count = g.get_reduced_tri_count() if hasattr(g, 'get_reduced_tri_count') else res * res * 2

    logger.info(f"导出完成: STL={os.path.getsize(stl_path)}B, OBJ={os.path.getsize(obj_path)}B, faces≈{face_count}")

    return {
        "stl_path": stl_path,
        "obj_path": obj_path,
        "face_count": int(face_count),
    }
