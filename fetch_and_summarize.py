import os, json, re, datetime, time
import urllib.request, urllib.parse

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

# 精简了搜索词，统一使用“上海翼捷”
QUERIES = [
    "气体探测器 市场 趋势 2026",
    "可燃气体探测器 标准 政策 新国标 2026",
    "气体传感器 新技术 市场洞察 2026",
    "Honeywell 霍尼韦尔 气体检测 新品 2026",
    "MSA 梅思安 气体检测 新品 2026",
    "德尔格 Dräger 气体检测 2026",
    "Teledyne 气体检测 火焰探测 2026",
    "英思科 Detcon 气体检测 2026",
    "深圳特安 气体探测器 新品 2026",
    "无锡格林通 气体探测器 2026",
    "汉威科技 气体传感器 2026",
    "上海翼捷 气体探测器 2026",
    "上海盟莆安 气体检测 2026",
    "杭州聚光科技 气体监测 2026",
    "船舶 海运 气体检测 政策 2026",
    "数据中心 消防 气体探测 2026",
    "储能 电池 热失控 气体传感器 政策 2026"
]

def tianapi_search(q):
    url = "https://apis.tianapi.com/generalnews/index?" + urllib.parse.urlencode({
        "key": TIANAPI_KEY, "word": q, "num": 5
    })
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            data = json.loads(r.read())
            if data.get("code") != 200:
                return []
            news_list = data.get("result", {}).get("list", [])
            return [{"title": n.get("title",""), "link": n.get("url",""), "snippet": n.get("description","")} for n in news_list]
    except Exception:
        return []

def deepseek_summarize(raw):
    prompt = """你是气体探测行业资深情报分析师。根据新闻列表输出严格JSON，不要输出任何JSON以外的文字。
格式要求：
{
"date":"YYYY-MM-DD",
"sections": [
  {
    "title": "一、市场趋势与政策标准",
    "items": [{"headline":"","detail":"","url":"","signal":"new|watch|confirmed"}]
  },
  {
    "title": "二、新技术与市场洞察 (Marketing Insights)",
    "items": [{"headline":"","detail":"","url":"","signal":"new|watch|confirmed"}]
  },
  {
    "title": "三、各厂家最新产品动态",
    "items": [{"headline":"","detail":"","url":"","signal":"new|watch|confirmed"}]
  },
  {
    "title": "四、高增长垂直领域动态 (船舶海运/数据中心/储能)",
    "items": [{"headline":"","detail":"","url":"","signal":"new|watch|confirmed"}]
  }
],
"no_major_change": false
}
规则：
1. 板块三（厂家动态）必须严格区分并点名以下企业：国外（霍尼韦尔、德尔格、梅思安、Teledyne、英思科等）；国内（深圳特安、汉威、无锡格林通、上海翼捷、上海盟莆安、杭州聚光等）。
2. 板块四（垂直领域）必须重点分析：该领域的核心玩家是谁、新产品应用、市场趋势、以及各国相关政策法律法规标准的变化。
3. 每个板块最多保留4条最重要的信息；如果某板块没有实质内容，items留空数组[]。
4. signal：首次出现标"new"，持续跟踪标"watch"。"""

    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role":"system","content":prompt},
            {"role":"user","content":json.dumps(raw, ensure_ascii=False)[:12000]}
        ],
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
        
    brief = deepseek_summarize(raw)
    brief["date"] = today
    os.makedirs("briefs", exist_ok=True)
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(brief, f, ensure_ascii=False, indent=2)
        
    idx_path = "briefs/index.json"
    dates = []
    if os.path.exists(idx_path):
        with open(idx_path, "r") as f:
            dates = json.load(f)
    if today not in dates: dates.append(today)
    dates = sorted(set(dates), reverse=True)
    with open(idx_path,"w") as f:
        json.dump(dates, f, ensure_ascii=False)

if __name__ == "__main__":
    main()
