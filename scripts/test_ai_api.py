import requests
tests = [
    ("帮我推荐滨江两室一厅", "find_room"),
    ("租房合同注意事项", "contract_qa"),
    ("怎么预约看房", "appointment"),
    ("水管漏水报修", "repair"),
    ("你好", "general"),
    ("月租3000以内的房子", "find_room"),
]
for msg, expected in tests:
    r = requests.post("http://127.0.0.1:5000/api/ai/chat", json={"message": msg})
    data = r.json()
    ok = "✓" if data["intent"] == expected else "✗"
    print(f"{ok} [{data['intent']}] {msg} -> {len(data['listings'])} listings, reply[:80]={data['reply'][:80]}")
