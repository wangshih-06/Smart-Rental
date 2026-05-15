import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import (
    Favorite,
    Listing,
    Notification,
    Review,
    User,
    ViewingHistory,
    app,
    db,
    ensure_runtime_schema,
    generate_contract_pdf,
    generate_monthly_bills,
)


def seed_extended_data():
    ensure_runtime_schema()
    listings = Listing.query.order_by(Listing.id).all()
    users = User.query.order_by(User.id).all()
    tenants = [user for user in users if user.role == "tenant"]
    landlords = [user for user in users if user.role == "landlord"]

    # 按区域+商圈映射的真实杭州坐标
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
    REGION_DEFAULT = {
        "滨江": (30.2084, 120.2104),
        "西湖": (30.2594, 120.1304),
        "拱墅": (30.3194, 120.1424),
        "钱塘": (30.3044, 120.3384),
        "上城": (30.2494, 120.1694),
        "萧山": (30.2244, 120.2444),
    }

    for listing in listings:
        if listing.latitude is None or listing.longitude is None:
            key = (listing.region, listing.business_area)
            if key in REGION_COORDS:
                listing.latitude, listing.longitude = REGION_COORDS[key]
            elif listing.region in REGION_DEFAULT:
                listing.latitude, listing.longitude = REGION_DEFAULT[listing.region]
        if not listing.approval_status:
            listing.approval_status = "approved"
    if listings:
        listings[-1].approval_status = "pending"

    Favorite.query.delete()
    ViewingHistory.query.delete()
    Review.query.delete()
    Notification.query.delete()

    for tenant in tenants:
        for index, listing in enumerate(listings[:4]):
            db.session.add(Favorite(user_id=tenant.id, listing_id=listing.id, created_at=datetime.utcnow() - timedelta(days=index)))
        for index, listing in enumerate(listings[:6]):
            db.session.add(ViewingHistory(user_id=tenant.id, listing_id=listing.id, viewed_at=datetime.utcnow() - timedelta(hours=index * 3)))
        for index, listing in enumerate(listings[:3]):
            db.session.add(
                Review(
                    user_id=tenant.id,
                    listing_id=listing.id,
                    rating=4 + (index % 2),
                    service_rating=5,
                    comment=f"{tenant.name} 认为这套房源交通方便，页面信息完整，适合演示租房平台的评价功能。",
                    created_at=datetime.utcnow() - timedelta(days=index + 1),
                )
            )
        notification_specs = [
            ("账单提醒", "新的租金账单已经生成，请尽快查看。", "payment"),
            ("预约更新", "看房预约状态有更新，请进入工作台查看。", "appointment"),
            ("维修进度", "维修申请已进入处理中阶段。", "repair"),
            ("投诉反馈", "投诉记录已有新的处理结果。", "complaint"),
        ]
        for idx, (title, body, category) in enumerate(notification_specs):
            db.session.add(
                Notification(
                    user_id=tenant.id,
                    title=title,
                    body=body,
                    category=category,
                    is_read=idx % 2 == 0,
                    created_at=datetime.utcnow() - timedelta(hours=idx + 1),
                )
            )

    for landlord in landlords:
        db.session.add(
            Notification(
                user_id=landlord.id,
                title="房源待审核",
                body="你最近编辑的一套房源正在等待管理员审核。",
                category="listing",
                is_read=False,
                created_at=datetime.utcnow() - timedelta(hours=2),
            )
        )

    for contract in __import__("app").Contract.query.all():
        if not contract.pdf_path:
            generate_contract_pdf(contract)

    generate_monthly_bills()
    db.session.commit()


with app.app_context():
    seed_extended_data()
    print(f"favorites={Favorite.query.count()}")
    print(f"history={ViewingHistory.query.count()}")
    print(f"reviews={Review.query.count()}")
    print(f"notifications={Notification.query.count()}")
