import sys
sys.path.insert(0, 'e:/智能房屋租赁系统')
from app import create_app, db

app = create_app()
with app.app_context():
    print('DB URI:', app.config['SQLALCHEMY_DATABASE_URI'])
    print('Instance:', app.instance_path)
    result = db.session.execute(db.text('SELECT COUNT(*) FROM listing')).scalar()
    print('Listing count:', result)
