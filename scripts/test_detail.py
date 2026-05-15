import sys
sys.path.insert(0, 'e:/智能房屋租赁系统')
from app import create_app

app = create_app()
with app.test_client() as c:
    r = c.get('/listings/1')
    print('Status:', r.status_code)
    if r.status_code != 200:
        print('Data:', r.data.decode('utf-8', errors='replace')[:500])
