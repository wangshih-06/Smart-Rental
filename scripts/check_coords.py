import sys
sys.path.insert(0, 'e:\\智能房屋租赁系统')
from app import app, db, Listing

with app.app_context():
    listings = Listing.query.all()
    print(f'总房源: {len(listings)}')
    for l in listings:
        print(f'ID={l.id} title={l.title[:30]} lat={l.latitude} lng={l.longitude}')
    coords = sum(1 for l in listings if l.latitude and l.longitude)
    print(f'\n有坐标: {coords}/{len(listings)}')
