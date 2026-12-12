import os, json, re, datetime, time
import urllib.request, urllib.parse

SERPER_KEY = os.environ.get("SERPER_API_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

QUERIES = [
    "MSA ALTAIR gas detector new product 2026",
    "Dräger X-am gas detector 2026",
    "特安 气体探测器 新品 2026",
    "汉威 气体传感器 2026",
    "gas detector market 2026",
    "可燃气体探测器 新国标 2026",
]

def serper_search(q):
    url = "https://google.serper.dev/news"
    data = json.dumps({"q": q, "num": 5}).encode()
    req = urllib.request.Request(url, data=data, headers={
        "X-API-KEY": SERPER_KEY, "Content-Type": "application/json"
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read()) .get("news", [])
    except Exception as e:
        print("serper error", q, e); return []

def deepseek_summarize(raw):
    prompt = """你是气体探测行业情报分析员。根据下面的新闻列表，输出严格JSON，不要输出任何JSON以外的文字：
{
"date":"YYYY-MM-DD",
"market":[{"headline":"","detail":"","url":"","signal":"new|watch|confirmed"}],
"technology":[...],
"competitors":{
"MSA":[...],"Dräger":[...],"特安":[...],"汉威":[...]
},
"no_major_change": false
}
规则：每个分区最多4条；没有实质内容留空数组；signal首次new、第二次watch、第三次及以上confirmed；只保留有具体动作（新品/合同/认证/财报）的条目。"""
    body = json.dumps({
        "model": "deepseek-flash",
        "messages": [
            {"role":"system","content":prompt},
            {"role":"user","content":json.dumps(raw, ensure_ascii=False)[:12000]}
        ],
        "temperature": 0.2
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
        data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY,
                            "Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
    txt = re.sub(r"^```(json)?","",txt.strip())
    txt = re.sub(r"```$","",txt).strip()
    return json.loads(txt)

def main():
    today = datetime.date.today().isoformat()
    raw = []
    for q in QUERIES:
        raw += serper_search(q)
        time.sleep(0.25)
    brief = deepseek_summarize(raw)
    brief["date"] = today
    os.makedirs("briefs", exist_ok=True)
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(brief, f, ensure_ascii=False, indent=2)
    # 同时更新 index.json 日期清单
    idx_path = "briefs/index.json"
    dates = []
    if os.path.exists(idx_path):
        dates = json.load(open(idx_path))
    if today not in dates: dates.append(today)
    dates = sorted(set(dates), reverse=True)
    json.dump(dates, open(idx_path,"w"), ensure_ascii=False)

if __name__ == "__main__":
    main()
