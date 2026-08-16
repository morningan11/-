"""
第一步：自然语言 -> 结构化地形参数。

真实链路：调用阿里云百炼（DashScope，OpenAI 兼容模式）上的通义千问模型，
要求它把一段中文地形描述转成固定 schema 的 JSON。

降级链路：当没有配置 DASHSCOPE_API_KEY，或者调用失败时，
自动切换到一个基于关键词规则的本地解析器，保证整条链路在没有联网 / 没有
密钥的情况下也能演示和联调（这也是前端团队在拿到密钥之前能继续开发的方式）。
"""
import json
import re
import logging
from openai import OpenAI

from . import config
from .schemas import TerrainParams

logger = logging.getLogger("terrain.llm")

SYSTEM_PROMPT = """你是一个地形语义解析器，服务于一个教学/科普用的 3D 地形生成工具。
你的任务：把用户输入的中文地形描述，转换成严格符合下面 JSON Schema 的结构化参数，
用于驱动程序化地形生成算法。只输出 JSON，不要输出任何解释性文字、不要用 markdown 代码块包裹。

字段说明：
- landform_type: 必须是以下之一 ["mountain","island","canyon","dune","plateau","hills"]
- location_name: 如果描述中包含真实地理名称（如“珠穆朗玛峰”“撒哈拉”），填写地名；否则为 null
- peak_height_m: 最高点相对高度（米），需要符合真实地理常识（例如珠峰约8849，普通丘陵几十到几百米）
- base_elevation_m: 地形基准面高度（米）
- ruggedness: 0到1之间的浮点数，表示地表起伏破碎程度
- size_km: 建模覆盖边长（公里），普通地貌可用 10-50，山脉/大型地貌可以更大
- has_water: 是否包含明显水体（河流/海岸/湖泊/冰川融水）
- ridge_count: 主要山脊/山峰/沙丘脊的数量，1到6之间的整数
- notes: 用一句话概括未被以上字段覆盖的细节特征，供前端展示

示例输出：
{"landform_type":"mountain","location_name":"珠穆朗玛峰","peak_height_m":8849,"base_elevation_m":5200,"ruggedness":0.8,"size_km":30,"has_water":false,"ridge_count":2,"notes":"陡峭岩壁与冰川槽谷，山顶常年积雪"}
"""


def _extract_json(text: str) -> dict:
    """兼容模型偶尔仍然带 markdown 代码块或多余文字的情况"""
    text = text.strip()
    fence = re.search(r"\{.*\}", text, re.DOTALL)
    if fence:
        text = fence.group(0)
    return json.loads(text)


def _call_dashscope(description: str) -> dict:
    client = OpenAI(
        api_key=config.DASHSCOPE_API_KEY,
        base_url=config.DASHSCOPE_BASE_URL,
    )
    completion = client.chat.completions.create(
        model=config.DASHSCOPE_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": description},
        ],
        temperature=0.2,
    )
    raw = completion.choices[0].message.content
    return _extract_json(raw)


# ---------------- 本地规则解析降级方案 ----------------

_KEYWORD_MAP = [
    (["海岛", "岛屿", "火山岛", "珊瑚礁", "海滩", "atoll", "island"], "island", True),
    (["峡谷", "喀斯特", "河谷切割", "canyon"], "canyon", True),
    (["沙丘", "沙漠", "戈壁", "dune", "desert"], "dune", False),
    (["高原", "台地", "plateau"], "plateau", False),
    (["山", "峰", "山脉", "雪山", "岭", "mountain"], "mountain", False),
]

_KNOWN_PLACES = {
    "珠穆朗玛峰": {"peak": 8849, "base": 5200, "type": "mountain"},
    "珠峰": {"peak": 8849, "base": 5200, "type": "mountain"},
    "泰山": {"peak": 1545, "base": 150, "type": "mountain"},
    "黄山": {"peak": 1864, "base": 200, "type": "mountain"},
    "富士山": {"peak": 3776, "base": 0, "type": "mountain"},
    "大峡谷": {"peak": 2100, "base": 700, "type": "canyon"},
    "撒哈拉": {"peak": 300, "base": 200, "type": "dune"},
    "青藏高原": {"peak": 4500, "base": 4000, "type": "plateau"},
}


def _rule_based_parse(description: str) -> dict:
    text = description.strip()

    landform_type = "hills"
    has_water_default = False
    for keywords, ltype, water in _KEYWORD_MAP:
        if any(k in text for k in keywords):
            landform_type = ltype
            has_water_default = water
            break

    location_name = None
    peak_height_m = 400.0
    base_elevation_m = 0.0
    for place, info in _KNOWN_PLACES.items():
        if place in text:
            location_name = place
            peak_height_m = info["peak"]
            base_elevation_m = info["base"]
            landform_type = info["type"]
            break

    if location_name is None:
        # 没有匹配到真实地名时，按地貌类型给一个教学场景下合理的默认高度
        defaults = {
            "mountain": 3500, "island": 500, "canyon": 1200,
            "dune": 120, "plateau": 2500, "hills": 300,
        }
        peak_height_m = defaults[landform_type]

    ruggedness = 0.75 if landform_type in ("mountain", "canyon") else 0.4
    if "陡峭" in text or "崎岖" in text or "垂直" in text:
        ruggedness = min(1.0, ruggedness + 0.15)
    if "平缓" in text or "起伏平缓" in text or "低矮" in text:
        ruggedness = max(0.1, ruggedness - 0.25)

    has_water = has_water_default or any(k in text for k in ["河", "湖", "海", "水系", "冰川", "溪"])
    ridge_count = 2 if any(k in text for k in ["山脉", "群山", "群岛"]) else 1

    return {
        "landform_type": landform_type,
        "location_name": location_name,
        "peak_height_m": peak_height_m,
        "base_elevation_m": base_elevation_m,
        "ruggedness": ruggedness,
        "size_km": 30 if landform_type in ("mountain", "plateau") else 15,
        "has_water": has_water,
        "ridge_count": ridge_count,
        "notes": text[:80],
    }


def parse_description(description: str) -> TerrainParams:
    """对外唯一入口：文本 -> TerrainParams。自动在真实LLM与规则解析间切换/兜底。"""
    if config.LLM_ENABLED:
        try:
            raw = _call_dashscope(description)
            return TerrainParams(**raw)
        except Exception as e:  # noqa: BLE001
            logger.warning("DashScope 调用失败，降级为规则解析: %s", e)

    raw = _rule_based_parse(description)
    return TerrainParams(**raw)
