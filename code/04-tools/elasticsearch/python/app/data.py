"""
造一批商品数据。
用一个最简单的伪随机数生成器（线性同余），Java 版用完全相同的算法，所以两边生成的商品一模一样，结果可以直接对比。
"""
from __future__ import annotations

MASK = (1 << 64) - 1


class Lcg:
    """线性同余伪随机数：state = state * A + C（取低 64 位）"""

    def __init__(self, seed: int) -> None:
        self.state = seed

    def next(self, n: int) -> int:
        """返回 [0, n) 之间的整数"""
        self.state = (self.state * 6364136223846793005 + 1442695040888963407) & MASK
        return (self.state >> 33) % n

    def between(self, lo: int, hi: int) -> int:
        """返回 [lo, hi] 之间的整数"""
        return lo + self.next(hi - lo + 1)

# 每个品类：品牌和系列、标题模板、价格区间、标签
CATEGORIES = {
    "耳机": {
        "brands": [("Apple", "AirPods Pro"), ("华为", "FreeBuds"), ("小米", "Redmi Buds"), ("索尼", "WF-1000XM"),
                   ("漫步者", "NeoBuds")],
        "titles": ["{brand} {series} 真无线蓝牙耳机 主动降噪", "{brand} {series} 蓝牙耳机 运动跑步 超长续航",
                   "{brand} {series} 降噪蓝牙耳机 入耳式"],
        "price": (99, 1999),
        "tags": ["降噪", "蓝牙", "运动", "长续航"],
    },
    "键盘": {
        "brands": [("罗技", "G"), ("雷蛇", "黑寡妇"), ("樱桃", "MX"), ("达尔优", "A"), ("小米", "悦米")],
        "titles": ["{brand} {series} 机械键盘 87键 RGB背光 游戏", "{brand} {series} 无线机械键盘 办公 静音红轴",
                   "{brand} {series} 蓝牙键盘 三模 青轴"],
        "price": (129, 1299),
        "tags": ["机械", "RGB", "无线", "办公"],
    },
    "手机": {
        "brands": [("Apple", "iPhone"), ("华为", "Mate"), ("小米", "Xiaomi"), ("OPPO", "Find X"), ("vivo", "X")],
        "titles": ["{brand} {series} 5G手机 256GB 拍照旗舰", "{brand} {series} 智能手机 512GB 长续航",
                   "{brand} {series} 5G 游戏手机 快充"],
        "price": (1499, 9999),
        "tags": ["5G", "拍照", "快充", "旗舰"],
    },
    "鼠标": {
        "brands": [("罗技", "MX Master"), ("雷蛇", "蝰蛇"), ("小米", "便携"), ("华为", "MateBook"), ("微软", "Arc")],
        "titles": ["{brand} {series} 无线鼠标 静音 办公", "{brand} {series} 游戏鼠标 有线 RGB",
                   "{brand} {series} 蓝牙鼠标 轻薄便携"],
        "price": (49, 899),
        "tags": ["无线", "静音", "游戏", "蓝牙"],
    },
    "充电器": {
        "brands": [("Anker", "安克"), ("小米", "GaN"), ("华为", "超级快充"), ("Apple", "USB-C"), ("倍思", "GaN")],
        "titles": ["{brand} {series} 65W 氮化镓充电器 多口快充", "{brand} {series} 20W 快充充电头",
                   "{brand} {series} 100W 充电器 笔记本可用"],
        "price": (39, 399),
        "tags": ["快充", "氮化镓", "多口"],
    },
}


def generate(n: int, seed: int = 42) -> list[dict]:
    """生成 n 个商品，每个是一个 dict：id、title、brand、category、price、sales、tags"""
    rnd = Lcg(seed)
    cats = list(CATEGORIES.items())
    out = []
    for i in range(1, n + 1):
        cat, c = cats[i % len(cats)]
        brand, series = c["brands"][rnd.next(len(c["brands"]))]
        template = c["titles"][rnd.next(len(c["titles"]))]
        title = template.format(brand=brand, series=f"{series} {rnd.between(1, 9)}")
        lo, hi = c["price"]
        price = float(rnd.between(lo, hi))
        sales = rnd.between(0, 50000)
        # 从标签里不重复地挑两个
        tags = c["tags"]
        a = rnd.next(len(tags))
        b = rnd.next(len(tags) - 1)
        if b >= a:
            b += 1
        out.append({
            "id": i,
            "title": title,
            "brand": brand,
            "category": cat,
            "price": price,
            "sales": sales,
            "tags": [tags[a], tags[b]],
        })
    return out
