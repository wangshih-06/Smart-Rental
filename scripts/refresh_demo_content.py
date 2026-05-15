import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import (
    ROLE_TENANT,
    Listing,
    Message,
    News,
    User,
    app,
    db,
    smart_reply_for,
)


PHOTOS = [
    "https://images.pexels.com/photos/1571453/pexels-photo-1571453.jpeg",
    "https://images.pexels.com/photos/1571460/pexels-photo-1571460.jpeg",
    "https://images.pexels.com/photos/1643383/pexels-photo-1643383.jpeg",
    "https://images.pexels.com/photos/271624/pexels-photo-271624.jpeg",
    "https://images.pexels.com/photos/276724/pexels-photo-276724.jpeg",
    "https://images.pexels.com/photos/276583/pexels-photo-276583.jpeg",
    "https://images.pexels.com/photos/2082087/pexels-photo-2082087.jpeg",
    "https://images.pexels.com/photos/1457842/pexels-photo-1457842.jpeg",
    "https://images.pexels.com/photos/2724749/pexels-photo-2724749.jpeg",
    "https://images.pexels.com/photos/323780/pexels-photo-323780.jpeg",
    "https://images.pexels.com/photos/259588/pexels-photo-259588.jpeg",
    "https://images.pexels.com/photos/106399/pexels-photo-106399.jpeg",
    "https://images.pexels.com/photos/280232/pexels-photo-280232.jpeg",
    "https://images.pexels.com/photos/439391/pexels-photo-439391.jpeg",
    "https://images.pexels.com/photos/6585756/pexels-photo-6585756.jpeg",
    "https://images.pexels.com/photos/6758771/pexels-photo-6758771.jpeg",
    "https://images.pexels.com/photos/6758769/pexels-photo-6758769.jpeg",
    "https://images.pexels.com/photos/7218525/pexels-photo-7218525.jpeg",
    "https://images.pexels.com/photos/774657/pexels-photo-774657.jpeg",
    "https://images.pexels.com/photos/8134848/pexels-photo-8134848.jpeg",
    "https://images.pexels.com/photos/1438832/pexels-photo-1438832.jpeg",
    "https://images.pexels.com/photos/7534555/pexels-photo-7534555.jpeg",
    "https://images.pexels.com/photos/7031408/pexels-photo-7031408.jpeg",
    "https://images.pexels.com/photos/5824519/pexels-photo-5824519.jpeg",
    "https://images.pexels.com/photos/6969863/pexels-photo-6969863.jpeg",
    "https://images.pexels.com/photos/6969838/pexels-photo-6969838.jpeg",
    "https://images.pexels.com/photos/8134816/pexels-photo-8134816.jpeg",
    "https://images.pexels.com/photos/5490276/pexels-photo-5490276.jpeg",
    "https://images.pexels.com/photos/6186529/pexels-photo-6186529.jpeg",
    "https://images.pexels.com/photos/5998138/pexels-photo-5998138.jpeg",
    "https://images.pexels.com/photos/3932930/pexels-photo-3932930.jpeg",
    "https://images.pexels.com/photos/6186817/pexels-photo-6186817.jpeg",
    "https://images.pexels.com/photos/7061662/pexels-photo-7061662.jpeg",
    "https://images.pexels.com/photos/5490285/pexels-photo-5490285.jpeg",
    "https://images.pexels.com/photos/6585607/pexels-photo-6585607.jpeg",
    "https://images.pexels.com/photos/4846461/pexels-photo-4846461.jpeg",
]

LISTINGS = [
    ("滨江阳光两居", "滨江区江南大道 88 号", "滨江", "星光大道", "阳光花园", "住宅", 88, 5200, 5200, "精装修", "2室1厅", "近地铁、商场、江景步道", "vacant", 30.2084, 120.2104),
    ("西湖文教区一居", "西湖区文三路 66 号", "西湖", "文教", "翠苑小区", "公寓", 45, 3200, 3200, "简装", "1室1厅", "靠近高校、医院、公交站", "vacant", 30.2792, 120.1244),
    ("拱墅运河三居", "拱墅区运河路 19 号", "拱墅", "运河商务区", "运河公馆", "住宅", 118, 6800, 6800, "精装修", "3室2厅", "近运河公园、写字楼", "rented", 30.3194, 120.1424),
    ("钱塘高新区合租房", "钱塘区科技园 12 号", "钱塘", "高新区", "云栖公寓", "合租", 28, 1800, 1800, "精装修", "单间", "近产业园、食堂、公交", "vacant", 30.3114, 120.3384),
    ("上城湖滨精装两居", "上城区湖滨路 8 号", "上城", "湖滨", "湖景名苑", "住宅", 76, 7600, 7600, "豪华装修", "2室1厅", "近西湖、商业街、地铁", "vacant", 30.2594, 120.1634),
    ("萧山机场商务公寓", "萧山区机场路 188 号", "萧山", "机场新城", "空港公寓", "公寓", 52, 2800, 2800, "精装修", "1室1厅", "通勤机场方便、停车便利", "repairing", 30.2344, 120.2644),
    ("滨江软件园一居", "滨江区启智街 16 号", "滨江", "软件园", "智谷公寓", "公寓", 39, 3600, 3600, "精装修", "1室1厅", "靠近互联网园区、便利店和健身房", "vacant", 30.1894, 120.1944),
    ("滨江江景三居", "滨江区闻涛路 300 号", "滨江", "江景带", "澜庭府", "住宅", 129, 9800, 9800, "豪华装修", "3室2厅", "江景视野好，近跑道和商场", "vacant", 30.2044, 120.2044),
    ("西湖黄龙单身公寓", "西湖区黄龙路 51 号", "西湖", "黄龙", "黄龙雅舍", "公寓", 33, 3100, 3100, "简装", "单间", "近商圈和地铁，适合一人居住", "vacant", 30.2694, 120.1344),
    ("西溪湿地两居", "西湖区天目山路 299 号", "西湖", "西溪", "溪园里", "住宅", 89, 5900, 5900, "精装修", "2室1厅", "靠近湿地公园，环境安静", "vacant", 30.2654, 120.0644),
    ("拱墅大运河Loft", "拱墅区丽水路 88 号", "拱墅", "大运河", "运河创寓", "Loft", 61, 4300, 4300, "精装修", "1室1厅", "复式结构，适合年轻白领", "vacant", 30.3104, 120.1494),
    ("拱墅城北家庭三居", "拱墅区祥符街 21 号", "拱墅", "城北", "和睦家园", "住宅", 108, 6200, 6200, "精装修", "3室1厅", "学区配套成熟，适合家庭", "rented", 30.3344, 120.1194),
    ("钱塘大学城合租次卧", "钱塘区学源街 77 号", "钱塘", "大学城", "学府青年公寓", "合租", 24, 1500, 1500, "简装", "单间", "靠近高校，租金压力小", "vacant", 30.3144, 120.3544),
    ("钱塘地铁口两居", "钱塘区银海街 136 号", "钱塘", "金沙湖", "金沙逸城", "住宅", 72, 3500, 3500, "精装修", "2室1厅", "近地铁口，通勤方便", "vacant", 30.3044, 120.3444),
    ("上城南宋御街一居", "上城区中山南路 201 号", "上城", "南宋御街", "御街小筑", "公寓", 41, 3900, 3900, "精装修", "1室1厅", "生活气息浓，近老城区配套", "vacant", 30.2464, 120.1694),
    ("上城钱江新城三居", "上城区民心路 66 号", "上城", "钱江新城", "江河汇", "住宅", 140, 11000, 11000, "豪华装修", "3室2厅", "CBD 核心区，适合改善居住", "vacant", 30.2494, 120.2094),
    ("萧山奥体轻奢两居", "萧山区博奥路 188 号", "萧山", "奥体", "奥景名邸", "住宅", 84, 5400, 5400, "豪华装修", "2室1厅", "近奥体中心，配套新", "vacant", 30.2244, 120.2444),
    ("萧山湘湖叠墅四居", "萧山区湘湖路 9 号", "萧山", "湘湖", "湖山叠院", "别墅", 188, 12800, 12800, "豪华装修", "4室2厅", "近景区，环境开阔", "offline", 30.1794, 120.2194),
]

NEWS_ITEMS = [
    ("雨季房屋维修提醒", "维修", "雨季来临，请租客及时检查窗户和阳台排水。"),
    ("毕业季租房注意事项", "租赁", "签约前请确认租期、押金、维修责任和付款方式。"),
    ("智能租赁系统上线", "系统", "现在可以在线预约看房、签约、支付和提交维修申请。"),
    ("月底租金提醒安排", "租赁", "系统会在账单到期前自动发送邮件提醒，请注意查收。"),
    ("空调保养预约开放", "维修", "夏季前将统一安排空调深度清洗，租客可提前留言预约。"),
    ("新房源集中上架公告", "租赁", "本周新增多套一居和两居房源，支持在线筛选和预约。"),
    ("租赁合同线上签约说明", "系统", "线上签约前请先确认租期、押金金额和违约责任。"),
    ("电梯保养时间通知", "维修", "部分楼栋电梯将于周三上午保养，届时请合理安排出行。"),
    ("租客评价功能已开放", "系统", "入住后可在系统中提交房源评价，帮助后续租客判断。"),
    ("停车位月租调整提示", "租赁", "部分小区地下车位月租有调整，具体以物业通知为准。"),
    ("节假日前安全检查提醒", "维修", "离开房屋前请检查燃气、电源和门窗关闭情况。"),
    ("周边商圈更新信息", "租赁", "新增便利店和生鲜超市已开业，详情可查看房源周边说明。"),
    ("房源图片批量更新完成", "系统", "默认演示房源图片已更新为更多样化的展示图。"),
    ("报修工单处理时效说明", "维修", "普通维修申请会在 24 小时内响应，紧急问题优先处理。"),
    ("看房预约时间段扩充", "租赁", "工作日晚上和周末下午的看房时段已增加，方便预约。"),
]

MESSAGES = [
    "这个房子租金多少，可以预约看房吗？",
    "房子面积多大？周边有没有地铁？",
    "押金可以押一付一吗？",
    "这套房子的户型是什么？",
    "可以今天晚上看房吗？",
    "房间采光怎么样？",
    "附近有没有超市和医院？",
    "入住后维修怎么处理？",
    "合同可以在线签吗？",
    "租金可以线上支付吗？",
    "房子现在还是空置吗？",
    "可以养宠物吗？",
    "小区停车方便吗？",
    "水电费怎么算？",
    "网络宽带是否已经安装？",
    "厨房能正常做饭吗？",
    "卫生间是否干湿分离？",
    "能不能短租三个月？",
    "入住前会打扫吗？",
    "附近通勤到市中心要多久？",
    "房东你好，我想了解一下这套房。",
    "租客您好，可以先提交预约时间。",
    "这套房支持半年付，也可以协商季付。",
    "看房时间已收到，我会尽快确认。",
    "合同模板已准备好，看房后可以在线签约。",
    "这个小区物业比较稳定，适合长期居住。",
    "维修申请可以在系统里提交，会有处理进度。",
    "租金账单会在到期前提醒。",
    "如果你对房源有疑问，可以继续留言。",
    "房源图片和详情页信息都已经更新。",
    "我更关注地铁距离，能介绍一下吗？",
    "从小区到地铁站步行大约十分钟。",
    "房子有没有电梯？",
    "这套房所在楼栋有电梯。",
    "是否包含家具家电？",
    "包含床、衣柜、空调、洗衣机和热水器。",
    "可以开发票或者收据吗？",
    "支付完成后系统会保留支付记录。",
    "如果投诉物业问题谁处理？",
    "投诉会进入管理员后台，由管理员跟进。",
    "我想看两室一厅的房源。",
    "可以在搜索页按户型筛选两室一厅。",
    "有没有更便宜一点的房子？",
    "可以设置最高租金，系统会优先推荐合适房源。",
    "房源周边环境怎么样？",
    "详情页有周边环境说明，也可以留言咨询。",
    "我已经付款了，房东能收到提醒吗？",
    "支付成功后系统会给房东发送邮件提醒。",
    "维修处理完成后会通知我吗？",
    "维修状态更新后会发送邮件并写入系统消息记录。",
]


with app.app_context():
    users = User.query.order_by(User.id).all()
    tenants = [user for user in users if user.role == ROLE_TENANT]
    landlords = [user for user in users if user.role != ROLE_TENANT]
    landlord1 = next((user for user in users if user.username == "landlord"), landlords[0] if landlords else None)
    landlord2 = next((user for user in users if user.username == "landlord2"), landlords[1] if len(landlords) > 1 else landlord1)

    listings = Listing.query.order_by(Listing.id).all()
    for index, item in enumerate(LISTINGS):
        landlord = landlord1 if index % 2 == 0 else landlord2
        first = PHOTOS[(index * 2) % len(PHOTOS)]
        second = PHOTOS[(index * 2 + 1) % len(PHOTOS)]
        if index < len(listings):
            listing = listings[index]
            listing.landlord_id = landlord.id
            listing.title = item[0]
            listing.address = item[1]
            listing.region = item[2]
            listing.business_area = item[3]
            listing.community = item[4]
            listing.house_type = item[5]
            listing.area = item[6]
            listing.rent = item[7]
            listing.deposit = item[8]
            listing.decoration = item[9]
            listing.layout = item[10]
            listing.surroundings = item[11]
            listing.status = item[12]
            listing.photos = f"{first}\n{second}"
            listing.video_url = "https://example.com/demo-house-video.mp4"
            listing.views = max(listing.views, 4 + index)
            listing.latitude = item[13]
            listing.longitude = item[14]
        else:
            db.session.add(
                Listing(
                    landlord_id=landlord.id,
                    title=item[0],
                    address=item[1],
                    region=item[2],
                    business_area=item[3],
                    community=item[4],
                    house_type=item[5],
                    area=item[6],
                    rent=item[7],
                    deposit=item[8],
                    decoration=item[9],
                    layout=item[10],
                    surroundings=item[11],
                    status=item[12],
                    photos=f"{first}\n{second}",
                    video_url="https://example.com/demo-house-video.mp4",
                    views=4 + index,
                    latitude=item[13],
                    longitude=item[14],
                )
            )
    db.session.flush()
    listings = Listing.query.order_by(Listing.id).all()

    if listings and tenants and landlords:
        Message.query.delete()
        for index, content in enumerate(MESSAGES):
            if index % 2 == 0:
                sender = tenants[index % len(tenants)]
                receiver = landlords[index % len(landlords)]
            else:
                sender = landlords[index % len(landlords)]
                receiver = tenants[index % len(tenants)]
            listing = listings[index % len(listings)]
            db.session.add(
                Message(
                    sender_id=sender.id,
                    receiver_id=receiver.id,
                    listing_id=listing.id,
                    content=content,
                    smart_reply=smart_reply_for(content, listing),
                    created_at=datetime.utcnow() - timedelta(minutes=50 - index),
                )
            )

    News.query.delete()
    if landlord1 and landlord2:
        for index, item in enumerate(NEWS_ITEMS):
            author = landlord1 if index % 2 == 0 else landlord2
            db.session.add(
                News(
                    author_id=author.id,
                    title=item[0],
                    category=item[1],
                    content=item[2],
                    created_at=datetime.utcnow() - timedelta(hours=len(NEWS_ITEMS) - index),
                )
            )

    db.session.commit()
    print(f"listings={len(listings)}")
    print(f"messages={Message.query.count()}")
    print(f"news={News.query.count()}")
    print(f"unique_cover_photos={len(set(item.cover_photo for item in listings))}")
