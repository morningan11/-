"""
火山方舟 SDK — DeepSeek-V3.2 地形参数解析
"""
import json, re
from volcenginesdkarkruntime import Ark
from typing import Dict, Optional, Tuple

SYSTEM_PROMPT = """你是一个专业的3D地形生成助手。用户会输入自然语言描述地形，你必须只输出标准JSON，不能加任何多余文字、解释或markdown格式。

必须包含以下字段：
- terrain_type: 只能是以下值之一：mountain / island / canyon / volcano / desert / glacier / coastal / hills / plateau
- scale: 20~100 之间的数字（噪声尺度，20=陡峭，100=平缓）
- octaves: 5~20 之间的整数（细节层数，越大越细腻）
- num_peaks: 1~50 之间的整数（山峰数量）
- peak_height: 1.0~5.0 之间的数字（山峰高度倍数）
- seed: 1~9999 之间的整数（随机种子）
- valley_depth: 0.0~1.0 之间的数字（峡谷深度）
- island_radius: 0.3~0.8 之间的数字（岛屿半径比例）
- smoothness: 0.0~1.0 之间的数字（整体平滑度）

规则：
1. "珠穆朗玛峰/高山/雪山/山脉" → terrain_type: mountain，peak_height 设高值（4-5）
2. "海岛/小岛/热带岛/群岛" → terrain_type: island，num_peaks 设低值（1-5）
3. "峡谷/裂谷/河谷/大峡谷" → terrain_type: canyon，valley_depth 设高值（0.6-1.0）
4. "火山/富士山/火山口" → terrain_type: volcano，num_peaks=1，peak_height设高值
5. "沙漠/沙丘/撒哈拉" → terrain_type: desert，smoothness设高值（0.6-1.0）
6. "冰川/冰原/南极/北极" → terrain_type: glacier，smoothness设高值，scale设大值
7. "丘陵/平缓/低山" → terrain_type: hills，peak_height设低值（1-2）
8. "高原/台地/青藏" → terrain_type: plateau，scale设大值
9. "海岸/悬崖/海边" → terrain_type: coastal
"""

class VolcDoubaoLLMService:
    def __init__(self):
        self.api_key = "xxxxxxxxxxxxxxxxxxxxxxxxxx"
        self.client = Ark(
            base_url="https://ark.cn-beijing.volces.com/api/v3",
            api_key=self.api_key
        )
        self.model_id = "deepseek-v3-2-251201"
        self.param_ranges = {
            'scale': (20.0, 100.0), 'octaves': (5, 20), 'num_peaks': (1, 50),
            'peak_height': (1.0, 5.0), 'seed': (1, 9999),
            'valley_depth': (0.0, 1.0), 'island_radius': (0.3, 0.8), 'smoothness': (0.0, 1.0),
        }
        self.valid_types = {"mountain","island","canyon","volcano","desert","glacier","coastal","hills","plateau"}

    def text_to_terrain_params(self, user_input: str) -> Tuple[bool, Dict, str]:
        if not user_input.strip():
            return False, {}, "输入不能为空"
        try:
            response = self.client.chat.completions.create(
                model=self.model_id,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_input}
                ],
                temperature=0.3, max_tokens=512
            )
            raw = response.choices[0].message.content.strip()
            print(f"  模型返回: {raw}")
            params, msg = self._parse(raw)
            if params:
                return True, params, msg
            return False, {}, "JSON解析失败"
        except Exception as e:
            print(f"  API错误: {e}")
            return False, {}, f"API调用失败: {e}"

    def _parse(self, raw: str) -> Tuple[Optional[Dict], str]:
        try:
            clean = re.sub(r'```(?:json)?\s*', '', raw).strip()
            m = re.search(r'\{.*\}', clean, re.DOTALL)
            if not m:
                return None, "未找到JSON"
            data = json.loads(m.group(0))
            t = data.get("terrain_type", "mountain")
            if t not in self.valid_types:
                t = "mountain"
            params = {
                "terrain_type": t,
                "scale": float(data.get("scale", 50.0)),
                "octaves": int(data.get("octaves", 10)),
                "num_peaks": int(data.get("num_peaks", 10)),
                "peak_height": float(data.get("peak_height", 2.5)),
                "seed": int(data.get("seed", 1234)),
                "valley_depth": float(data.get("valley_depth", 0.0)),
                "island_radius": float(data.get("island_radius", 0.6)),
                "smoothness": float(data.get("smoothness", 0.2)),
            }
            for k, (lo, hi) in self.param_ranges.items():
                if k in params:
                    params[k] = max(lo, min(hi, type(lo)(params[k])))
            return params, "解析成功"
        except Exception as e:
            return None, f"解析异常: {e}"
