"""测试 AI 多轮对话记忆"""
import json
import urllib.request

def chat(msg, sid=''):
    data = json.dumps({'message': msg, 'session_id': sid}).encode()
    req = urllib.request.Request(
        'http://127.0.0.1:5000/api/ai/chat',
        data=data,
        headers={'Content-Type': 'application/json'}
    )
    resp = urllib.request.urlopen(req)
    return json.loads(resp.read())

def clear_session(sid):
    data = json.dumps({'session_id': sid}).encode()
    req = urllib.request.Request(
        'http://127.0.0.1:5000/api/ai/clear',
        data=data,
        headers={'Content-Type': 'application/json'}
    )
    resp = urllib.request.urlopen(req)
    return json.loads(resp.read())

# 测试1：首轮对话
print("=" * 50)
print("测试1：首轮对话 — 滨江两室一厅")
r1 = chat('滨江两室一厅', 'test-multi-turn-001')
print('session_id:', r1.get('session_id',''))
print('intent:', r1['intent'])
print('房源数:', len(r1.get('listings',[])))
if r1['listings']:
    for l in r1['listings']:
        print(' ', l['title'], 'Y' + str(l['rent']))

# 测试2：追问
print("\n" + "=" * 50)
print("测试2：追问 — 再便宜点儿的有吗（同一会话）")
r2 = chat('再便宜点儿的有吗', 'test-multi-turn-001')
print('intent:', r2['intent'])
print('房源数:', len(r2.get('listings',[])))
if r2['listings']:
    for l in r2['listings']:
        print(' ', l['title'], 'Y' + str(l['rent']))
else:
    print('  (无结果)')
# 检查回复是否体现上下文
reply2 = r2.get('reply', '')[:80]
print('回复摘要:', reply2)

# 测试3：清空对话
print("\n" + "=" * 50)
print("测试3：清空会话")
result = clear_session('test-multi-turn-001')
print('清空结果:', result)

# 测试4：新会话独立上下文
print("\n" + "=" * 50)
print("测试4：新会话不受旧会话影响")
r3 = chat('西湖一居', 'test-session-b')
print('intent:', r3['intent'], '| 房源数:', len(r3.get('listings',[])))

# 测试5：追问无关话题（不应受历史干扰）
print("\n" + "=" * 50)
print("测试5：切换话题 — 合同注意事项（不受找房历史影响）")
r4 = chat('租房合同有哪些注意事项', 'test-multi-turn-001')
print('intent:', r4['intent'])
print('回复摘要:', r4.get('reply', '')[:60])
print("所有测试完成！")
