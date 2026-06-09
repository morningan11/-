"""
地形生成系统 — Flask 后端
前端用 Three.js 实时渲染，后端只负责生成高度图数据
"""

import sys
import json
import numpy as np
from pathlib import Path
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS

sys.path.insert(0, str(Path(__file__).parent / 'src'))

from web.llm_service import VolcDoubaoLLMService
from terrain.generator import TerrainGenerator

app = Flask(__name__)
app.config['SECRET_KEY'] = 'terrain-2026'
CORS(app)

llm_service = VolcDoubaoLLMService()


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/generate_from_text', methods=['POST'])
def generate_from_text():
    try:
        data = request.get_json()
        description = (data or {}).get('description', '').strip()
        if not description:
            return jsonify({'success': False, 'error': '请输入地形描述'}), 400

        print(f"\n{'='*50}\n🌍 用户输入: {description}")

        success, params, msg = llm_service.text_to_terrain_params(description)
        if not success:
            return jsonify({'success': False, 'error': f'AI 解析失败: {msg}'}), 400

        print(f"🤖 AI 参数: {params}")

        heightmap, meta = generate_heightmap(params)
        print(f"✅ 高度图生成完成: {heightmap.shape}")

        return jsonify({
            'success': True,
            'heightmap': heightmap.tolist(),
            'params': params,
            'meta': meta,
            'description': description,
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/generate_from_params', methods=['POST'])
def generate_from_params():
    try:
        params = request.get_json()
        if not params:
            return jsonify({'success': False, 'error': '参数为空'}), 400

        heightmap, meta = generate_heightmap(params)

        return jsonify({
            'success': True,
            'heightmap': heightmap.tolist(),
            'params': params,
            'meta': meta,
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500


def generate_heightmap(params: dict):
    size = int(params.get('size', 128))
    size = max(64, min(256, size))

    gen = TerrainGenerator(size=size, seed=int(params.get('seed', 42)))
    terrain_type = params.get('terrain_type', 'mountain')

    terrain = gen.generate_terrain_by_type(
        terrain_type,
        scale=float(params.get('scale', 50)),
        octaves=int(params.get('octaves', 10)),
        num_peaks=int(params.get('num_peaks', 10)),
        peak_height=float(params.get('peak_height', 2.5)),
        valley_depth=float(params.get('valley_depth', 0.0)),
        island_radius=float(params.get('island_radius', 0.6)),
        smoothness=float(params.get('smoothness', 0.2)),
    )

    meta = {
        'min': float(terrain.min()),
        'max': float(terrain.max()),
        'mean': float(terrain.mean()),
        'size': size,
        'terrain_type': terrain_type,
    }

    return terrain.astype(np.float32), meta


if __name__ == '__main__':
    print("=" * 60)
    print("🌄  地形生成系统  —  http://localhost:5000")
    print("=" * 60)
    app.run(host='0.0.0.0', port=5000, debug=True, threaded=True)
