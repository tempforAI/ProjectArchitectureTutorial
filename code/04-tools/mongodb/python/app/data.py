"""
造数据：三个品类的商品，结构各不相同（这正是文档数据库擅长的）。
用一个最简单的伪随机数生成器（线性同余），Java 版用完全相同的算法，所以两边生成的数据一模一样。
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

    def pick(self, items: list):
        return items[self.next(len(items))]


PHONE_BRANDS = ["华为", "小米", "Apple", "OPPO", "vivo"]
OWN_CHIPS = {"华为": "麒麟 9010", "Apple": "A18"}   # 这两个品牌用自家芯片，其他品牌随机
OTHER_CHIPS = ["骁龙 8 Gen 3", "天玑 9300"]
SHIRT_BRANDS = ["优衣库", "李宁", "安踏", "Nike"]
MATERIALS = ["纯棉", "速干", "莫代尔"]
PUBLISHERS = ["人民邮电出版社", "机械工业出版社", "电子工业出版社"]
AUTHORS = ["张三", "李四", "王五", "赵六"]
# 评论内容跟着星级走：1~2 星、3 星、4~5 星各一组
REVIEW_TEXTS = {1: ["有点失望", "和描述不太一样"], 2: ["有点失望", "包装有点简陋"], 3: ["一般般", "还行吧"],
                4: ["物流很快", "和描述一致"], 5: ["很好用", "物超所值", "会回购"]}


def make_product(i: int, rnd: Lcg) -> dict:
    """第 i 个商品。不同品类的属性和 SKU 结构完全不同"""
    kind = i % 3
    if kind == 0:   # 手机：SKU 按「颜色 × 存储」组合，属性是屏幕、芯片、电池
        brand = rnd.pick(PHONE_BRANDS)
        base = 1999 + rnd.next(60) * 100
        skus = [{"skuId": f"P{i}-{c}-{s}", "color": c, "storage": s,
                 "price": base + (0 if s == "256GB" else 1000), "stock": rnd.next(200)}
                for c in ("黑色", "白色") for s in ("256GB", "512GB")]
        chip = OWN_CHIPS[brand] if brand in OWN_CHIPS else rnd.pick(OTHER_CHIPS)
        attrs = [{"k": "品牌", "v": brand}, {"k": "芯片", "v": chip},
                 {"k": "屏幕", "v": f"{6 + rnd.next(8) / 10:.1f}英寸"}, {"k": "电池", "v": f"{4500 + rnd.next(11) * 100}mAh"}]
        return {"_id": i, "name": f"{brand} 手机 {i}", "category": "手机", "attrs": attrs, "skus": skus}
    if kind == 1:   # T 恤：SKU 按「颜色 × 尺码」组合，属性是材质、版型
        brand = rnd.pick(SHIRT_BRANDS)
        price = 59 + rnd.next(20) * 10
        skus = [{"skuId": f"T{i}-{c}-{z}", "color": c, "size": z, "price": price, "stock": rnd.next(100)}
                for c in ("白色", "藏青") for z in ("M", "L", "XL")]
        attrs = [{"k": "品牌", "v": brand}, {"k": "材质", "v": rnd.pick(MATERIALS)},
                 {"k": "版型", "v": rnd.pick(["修身", "宽松", "常规"])}]
        return {"_id": i, "name": f"{brand} T恤 {i}", "category": "T恤", "attrs": attrs, "skus": skus}
    # 图书：只有「平装 / 精装」两个 SKU，属性是作者、出版社、ISBN、页数
    price = 39 + rnd.next(80)
    skus = [{"skuId": f"B{i}-平装", "binding": "平装", "price": price, "stock": rnd.next(500)},
            {"skuId": f"B{i}-精装", "binding": "精装", "price": price + 30, "stock": rnd.next(100)}]
    attrs = [{"k": "作者", "v": rnd.pick(AUTHORS)}, {"k": "出版社", "v": rnd.pick(PUBLISHERS)},
             {"k": "ISBN", "v": f"978-7-{100000 + i}"}, {"k": "页数", "v": str(200 + rnd.next(400))}]
    return {"_id": i, "name": f"架构入门 第{i}册", "category": "图书", "attrs": attrs, "skus": skus}


def generate(n_products: int, reviews_per_product: int) -> tuple[list[dict], list[dict]]:
    """返回 (商品列表, 评论列表)。评论 createdAt 用一个递增的序号代替时间，保证两边结果一致"""
    rnd = Lcg(42)
    products, reviews = [], []
    seq = 0
    for i in range(1, n_products + 1):
        products.append(make_product(i, rnd))
        for _ in range(rnd.next(reviews_per_product * 2 + 1)):   # 每个商品 0 到 2 倍平均数条评论
            seq += 1
            user = f"用户{rnd.next(5000)}"
            stars = 1 + rnd.next(5)
            reviews.append({"productId": i, "user": user, "stars": stars,
                            "text": rnd.pick(REVIEW_TEXTS[stars]), "seq": seq})
    return products, reviews
