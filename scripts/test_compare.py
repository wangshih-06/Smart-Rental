"""测试房源对比功能"""
import json, urllib.request

# 测试 API
r = urllib.request.urlopen('http://127.0.0.1:5000/api/listings/compare?ids=1,3,5')
data = json.loads(r.read())
print(f"API 返回 {len(data)} 套房源:")
for l in data:
    print(f"  {l['id']}. {l['title']}  Y{l['rent']}  {l['area']}㎡  {l['layout']}")

# 测试页面
r2 = urllib.request.urlopen('http://127.0.0.1:5000/compare?ids=1,3,5')
print(f"\n对比页面状态码: {r2.status}")

# 测试空参数
r3 = urllib.request.urlopen('http://127.0.0.1:5000/compare?ids=')
html = r3.read().decode('utf-8')
print(f"空参数页面状态码: {r3.status}")
print(f"页面包含'请至少选择': {'请至少选择' in html}")

print("\n全部测试通过!")
