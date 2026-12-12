import os, json, re, datetime, time
import urllib.request, urllib.parse

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

QUERIES = [
    "气体探测器 市场 趋势 2026", "可燃气体探测器 标准 政策 新国标 2026",
    "气体传感器 新技术 市场洞察 2026", "Honeywell 霍尼韦尔 气体检测 新品 2026",
    "MSA 梅思安 气体检测 新品 2026", "德尔格 Dräger 气体检测 2026",
    "Teledyne 气体检测 火焰探测 2026", "英思科 Detcon 气体检测 2026",
    "深圳特安 气体探测器 新品 2026", "无锡格林通 气体探测器 2026",
    "汉威科技 气体传感器 2026", "上海翼捷 气体探测器 2026",
    "上海盟莆安 气体检测 2026", "杭州聚光科技 气体监测 2026",
    "船舶 海运 气体检测 政策 2026", "数据中心 消防 气体探测 2026",
    "储能 电池 热失控 气体传感器 政策 2026"
]

def tianapi_search(q):
    url = "https://apis.tianapi.com/generalnews/index?" + urllib.parse.urlencode({
        "key": TIANAPI_KEY, "word": q, "num": 5
    })
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            data = json.loads(r.read())
            if data.get("code") != 200: return []
            return [{"title": n.get("title",""), "link": n.get("url",""), "snippet": n.get("description","")} for n in data.get("result", {}).get("list", [])]
    except Exception:
        return []

def ask_deepseek(raw_data, is_weekly):
    if is_weekly:
        prompt = """你是气体探测行业资深情报分析师。请根据提供的新闻列表，提炼出“近一周行业核心要闻”。
输出严格JSON，格式：
{
"date": "本周要闻汇总",
"sections": [
  {"title": "📈 市场与政策风向", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]},
  {"title": "🏢 核心大厂动态", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]},
  {"title": "🚢 垂直领域进展 (船舶/数据中心/储能)", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}
],
"no_major_change": false
}
规则：总结宏观趋势，每部分最多4条，保留url。"""
    else:
        prompt = """你是气体探测行业资深情报分析师。根据新闻列表输出严格JSON：
{
"date":"YYYY-MM-DD",
"sections": [
  {"title": "一、市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"new|watch"}]},
  {"title": "二、新技术与市场洞察", "items": [{"headline":"","detail":"","url":"","signal":"new|watch"}]},
  {"title": "三、各厂家最新产品动态", "items": [{"headline":"","detail":"","url":"","signal":"new|watch"}]},
  {"title": "四、高增长垂直领域动态", "items": [{"headline":"","detail":"","url":"","signal":"new|watch"}]}
],
"no_major_change": false
}
规则：板块三区分国内外大厂；板块四分析政策与玩家。每部分最多4条。"""

    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:12000]}],
        "temperature": 0.2
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
        data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
    txt = re.sub(r"^```(json)?","",txt.strip())
    txt = re.sub(r"```$","",txt).strip()
    return json.loads(txt)

def main():
    today = datetime.date.today().isoformat()
    raw = []
    for q in QUERIES:
        raw += tianapi_search(q)
        time.sleep(1)
    
    os.makedirs("briefs", exist_ok=True)

    # 1. 生成当日简报
    print("正在生成当日简报...")
    daily_brief = ask_deepseek(raw, is_weekly=False)
    daily_brief["date"] = today
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(daily_brief, f, ensure_ascii=False, indent=2)

    # 2. 生成近一周汇总
    print("正在生成一周要闻汇总...")
    weekly_brief = ask_deepseek(raw, is_weekly=True)
    with open("briefs/weekly.json","w",encoding="utf-8") as f:
        json.dump(weekly_brief, f, ensure_ascii=False, indent=2)
        
    # 3. 更新日期索引
    idx_path = "briefs/index.json"
    dates = []
    if os.path.exists(idx_path):
        with open(idx_path, "r") as f: dates = json.load(f)
    if today not in dates: dates.append(today)
    dates = sorted(set(dates), reverse=True)
    with open(idx_path,"w") as f: json.dump(dates, f, ensure_ascii=False)

if __name__ == "__main__":
    main()
