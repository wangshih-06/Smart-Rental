"""为所有缺少坐标的房源填充杭州市真实区域坐标"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import Listing, app, db

# 按区域+商圈映射的真实杭州坐标 (latitude, longitude)
REGION_COORDS = {
    ("滨江", "星光大道"):   (30.2084, 120.2104),
    ("滨江", "软件园"):     (30.1894, 120.1944),
    ("滨江", "江景带"):     (30.2044, 120.2044),
    ("西湖", "文教"):       (30.2792, 120.1244),
    ("西湖", "黄龙"):       (30.2694, 120.1344),
    ("西湖", "西溪"):       (30.2654, 120.0644),
    ("拱墅", "运河商务区"): (30.3194, 120.1424),
    ("拱墅", "大运河"):     (30.3104, 120.1494),
    ("拱墅", "城北"):       (30.3344, 120.1194),
    ("钱塘", "高新区"):     (30.3114, 120.3384),
    ("钱塘", "大学城"):     (30.3144, 120.3544),
    ("钱塘", "金沙湖"):     (30.3044, 120.3444),
    ("上城", "湖滨"):       (30.2594, 120.1634),
    ("上城", "南宋御街"):   (30.2464, 120.1694),
    ("上城", "钱江新城"):   (30.2494, 120.2094),
    ("萧山", "机场新城"):   (30.2344, 120.2644),
    ("萧山", "奥体"):       (30.2244, 120.2444),
    ("萧山", "湘湖"):       (30.1794, 120.2194),
}

# 区域默认坐标（未匹配到商圈时使用）
REGION_DEFAULT = {
    "滨江": (30.2084, 120.2104),
    "西湖": (30.2594, 120.1304),
    "拱墅": (30.3194, 120.1424),
    "钱塘": (30.3044, 120.3384),
    "上城": (30.2494, 120.1694),
    "萧山": (30.2244, 120.2444),
}


with app.app_context():
    updated = 0
    for listing in Listing.query.all():
        if listing.latitude is not None and listing.longitude is not None:
            continue
        key = (listing.region, listing.business_area)
        if key in REGION_COORDS:
            lat, lng = REGION_COORDS[key]
        elif listing.region in REGION_DEFAULT:
            lat, lng = REGION_DEFAULT[listing.region]
        else:
            continue
        listing.latitude = lat
        listing.longitude = lng
        updated += 1
        print(f"  {listing.id}: {listing.title} -> ({lat}, {lng})")
    db.session.commit()
    print(f"\n已更新 {updated} 套房源坐标，共 {Listing.query.count()} 套")
