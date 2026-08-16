
import sys, os, logging, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.dem_client import fetch_dem, PLACE_COORDS

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(name)s] %(levelname)s: %(message)s')
logger = logging.getLogger('precache')

# 常用预览地形列表
PRIORITY_NAMES = [
    '黄山', '泰山', '华山', '珠穆朗玛峰', '张家界',
    '桂林', '九寨沟', '青藏高原', '四川盆地', '长白山',
    '天山', '洱海', '丹霞山', '阳朔', '青海湖',
    '太行山', '秦岭', '云贵高原', '黄土高原', '峨眉山',
]

SIZES = [20, 40, 80]
RESOLUTION = 128

def precache():
    total = 0
    ok = 0
    skip = 0
    fail = 0
    
    for name in PRIORITY_NAMES:
        if name not in PLACE_COORDS:
            logger.warning(f'未知地名: {name}')
            continue
        lat, lon = PLACE_COORDS[name]
        for size in SIZES:
            total += 1
            logger.info(f'[{total}] {name} size={size}km ...')
            try:
                result = fetch_dem(lat, lon, size_km=size, resolution=RESOLUTION)
                if result is not None:
                    ok += 1
                    logger.info(f'  OK: shape={result.shape}, min={result.min():.0f}m, max={result.max():.0f}m')
                else:
                    fail += 1
                    logger.warning(f'  FAIL: {name} size={size}km')
            except Exception as e:
                fail += 1
                logger.error(f'  ERROR: {e}')
            time.sleep(0.3)
    
    logger.info(f'DONE: total={total}, ok={ok}, fail={fail}')

if __name__ == '__main__':
    precache()
