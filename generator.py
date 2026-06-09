"""
地形生成器 — 支持9种地形类型，输出高度图数组
"""
import numpy as np
from scipy.ndimage import gaussian_filter

try:
    from noise import pnoise2
    HAS_NOISE = True
except ImportError:
    HAS_NOISE = False
    print("警告: noise库未安装，使用备用噪声")


class TerrainGenerator:
    def __init__(self, size=128, seed=42):
        self.size = size
        self.seed = int(seed) % 10000

    # ── 统一入口 ──────────────────────────────────────────────
    def generate_terrain_by_type(self, terrain_type: str, **kw) -> np.ndarray:
        fn = {
            'mountain': self._mountain,
            'island':   self._island,
            'canyon':   self._canyon,
            'volcano':  self._volcano,
            'desert':   self._desert,
            'glacier':  self._glacier,
            'coastal':  self._coastal,
            'hills':    self._hills,
            'plateau':  self._plateau,
        }.get(terrain_type, self._mountain)
        t = fn(**kw)
        return self._norm(t).astype(np.float32)

    # ── 基础噪声 ──────────────────────────────────────────────
    def _noise(self, scale=60.0, octaves=8, persistence=0.5, lacunarity=2.0):
        s = self.size
        if HAS_NOISE:
            arr = np.zeros((s, s), np.float32)
            for i in range(s):
                for j in range(s):
                    arr[i, j] = pnoise2(
                        i / scale, j / scale,
                        octaves=min(octaves, 16),
                        persistence=persistence,
                        lacunarity=lacunarity,
                        repeatx=s, repeaty=s,
                        base=self.seed
                    )
        else:
            # 备用：叠加正弦波模拟
            rng = np.random.default_rng(self.seed)
            arr = np.zeros((s, s), np.float32)
            y, x = np.mgrid[0:s, 0:s]
            amp = 1.0
            freq = 1.0 / scale
            for _ in range(min(octaves, 8)):
                angle = rng.uniform(0, 2 * np.pi)
                phase = rng.uniform(0, 2 * np.pi)
                arr += amp * np.sin(freq * (x * np.cos(angle) + y * np.sin(angle)) + phase)
                amp *= persistence
                freq *= lacunarity
        return self._norm(arr)

    def _peaks(self, base, n, height, radius=None):
        """在 base 上叠加 n 个高斯山峰"""
        if n <= 0:
            return base
        s = self.size
        r = radius or s // 4
        rng = np.random.default_rng(self.seed + 99)
        m = int(r * 0.3)
        xs = rng.integers(m, s - m, n)
        ys = rng.integers(m, s - m, n)
        yy, xx = np.mgrid[0:s, 0:s]
        result = base.copy()
        for cx, cy in zip(xs, ys):
            d2 = (xx - cx)**2 + (yy - cy)**2
            sig = max(r / 3, 1)
            result += height * np.exp(-d2 / (2 * sig**2))
        return result

    def _radial_mask(self, radius=0.6, falloff=0.2):
        s = self.size
        yy, xx = np.mgrid[0:s, 0:s]
        cx, cy = (s-1)/2, (s-1)/2
        dist = np.sqrt((xx-cx)**2 + (yy-cy)**2) / (s/2)
        return np.clip((radius + falloff - dist) / falloff, 0, 1).astype(np.float32)

    @staticmethod
    def _norm(a):
        lo, hi = a.min(), a.max()
        if hi <= lo:
            return np.zeros_like(a)
        return (a - lo) / (hi - lo)

    # ── 9 种地形 ──────────────────────────────────────────────
    def _mountain(self, scale=45, octaves=14, num_peaks=20, peak_height=3.5,
                  smoothness=0.1, **kw):
        t = self._noise(scale, octaves, 0.6, 2.2)
        t = self._peaks(t, num_peaks, peak_height * 0.4, self.size//5)
        t = self._peaks(t, max(1, num_peaks//3), peak_height * 0.6, self.size//8)
        # 锐化
        lap = gaussian_filter(t, 1.0)
        t = np.clip(t + 0.3*(t - lap), 0, None)
        if smoothness > 0.05:
            t = gaussian_filter(t, smoothness * 3)
        t = self._norm(t)
        return np.power(t, 0.65)

    def _island(self, scale=50, octaves=10, num_peaks=3, peak_height=2.0,
                island_radius=0.55, smoothness=0.4, **kw):
        t = self._noise(scale, octaves, 0.55, 2.0)
        t = self._peaks(t, num_peaks, peak_height * 0.5, self.size//5)
        mask = self._radial_mask(island_radius, 0.25)
        t = t * mask
        t = gaussian_filter(t, smoothness * 4 + 1)
        t = self._norm(t)
        return np.power(t, 0.8)

    def _canyon(self, scale=45, octaves=12, num_peaks=5, peak_height=2.0,
                valley_depth=0.7, smoothness=0.1, **kw):
        t = self._noise(scale, octaves, 0.65, 2.0)
        t = self._peaks(t, num_peaks, peak_height * 0.3, self.size//5)
        t = self._norm(t)
        s = self.size
        yy, xx = np.mgrid[0:s, 0:s]
        cx = (s-1)/2
        rng = np.random.default_rng(self.seed + 1)
        for _ in range(3):
            angle = rng.uniform(-np.pi/4, np.pi/4)
            rx = (xx - cx)*np.cos(angle) + (yy - cx)*np.sin(angle)
            w = s * rng.uniform(0.04, 0.10)
            valley = np.clip(1 - np.abs(rx)/w, 0, 1)**1.5
            t -= valley * valley_depth * 0.4
        t = np.clip(t, 0, None)
        t = self._norm(t)
        if smoothness > 0.05:
            t = gaussian_filter(t, smoothness * 2)
            t = self._norm(t)
        return np.power(t, 0.8)

    def _volcano(self, scale=55, octaves=10, peak_height=4.5,
                 smoothness=0.2, **kw):
        s = self.size
        # 低矮基础
        base = self._noise(scale * 1.5, 5, 0.4) * 0.12
        # 锥体
        yy, xx = np.mgrid[0:s, 0:s]
        cx, cy = (s-1)/2, (s-1)/2
        dist = np.sqrt((xx-cx)**2 + (yy-cy)**2) / (s/2)
        cone = np.clip(1 - dist/0.65, 0, 1)**1.8 * peak_height * 0.25
        # 火山口
        d2 = (xx-cx)**2 + (yy-cy)**2
        crater = np.exp(-d2 / (2*(s*0.06)**2)) * 0.15
        t = base + cone - crater
        detail = self._noise(scale*0.3, 7, 0.7) * 0.06
        t += detail
        t = np.clip(t, 0, None)
        t = gaussian_filter(t, smoothness*2 + 0.5)
        t = self._norm(t)
        return np.power(t, 0.75)

    def _desert(self, scale=80, octaves=6, num_peaks=6, peak_height=1.2,
                smoothness=0.7, **kw):
        t = self._noise(scale, octaves, 0.45, 2.0)
        t = self._peaks(t, num_peaks, peak_height * 0.15, self.size//4)
        t = gaussian_filter(t, smoothness * 5 + 1)
        t = self._norm(t)
        return np.power(t, 1.3)

    def _glacier(self, scale=90, octaves=5, num_peaks=3, peak_height=1.3,
                 smoothness=0.9, **kw):
        t = self._noise(scale, octaves, 0.35, 2.0)
        t = self._peaks(t, num_peaks, peak_height * 0.1, self.size//3)
        t = gaussian_filter(t, smoothness * 8 + 2)
        t = self._norm(t)
        return np.power(t, 1.5)

    def _coastal(self, scale=40, octaves=10, num_peaks=5, peak_height=2.5,
                 smoothness=0.2, **kw):
        t = self._mountain(scale=scale, octaves=octaves,
                           num_peaks=num_peaks, peak_height=peak_height)
        s = self.size
        # 单侧线性衰减（左高右低）
        mask = np.tile(np.linspace(1.0, 0.05, s), (s, 1))
        mask = np.power(mask, 0.5)
        t = t * mask
        t = gaussian_filter(t, smoothness*2 + 0.3)
        return self._norm(t)

    def _hills(self, scale=80, octaves=8, num_peaks=5, peak_height=1.4,
               smoothness=0.5, **kw):
        t = self._noise(scale, octaves, 0.5, 2.0)
        t = self._peaks(t, num_peaks, peak_height * 0.25, self.size//4)
        t = gaussian_filter(t, smoothness * 4 + 1)
        t = self._norm(t)
        return np.power(t, 0.9)

    def _plateau(self, scale=70, octaves=10, num_peaks=4, peak_height=2.0,
                 smoothness=0.3, **kw):
        t = self._noise(scale, octaves, 0.55, 2.0)
        t = self._peaks(t, num_peaks, peak_height * 0.25, self.size//4)
        t = self._norm(t)
        # 压平高处，形成台地
        t = np.where(t > 0.45, 0.7 + (t - 0.45) * 0.45, t * 1.6)
        t = gaussian_filter(t, smoothness * 3 + 0.5)
        t = self._norm(t)
        return np.power(t, 0.85)

    # 兼容旧接口
    def generate_terrain_stats(self, t):
        return {'min': float(t.min()), 'max': float(t.max()),
                'mean': float(t.mean()), 'std': float(t.std())}
