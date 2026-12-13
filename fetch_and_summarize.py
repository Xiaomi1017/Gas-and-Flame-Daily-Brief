import os, json, re, datetime, time
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

QUERIES = [
    "气体探测器 采购", "气体检测 中标", "火焰探测器 采购", "激光 气体传感器 招标",
    "储能 气体探测", "数据中心 消防 气体", "半导体 特气 监测",
    "气体探测器 市场", "可燃气体探测器 政策", "气体传感器 新品",
    "霍尼韦尔 气体检测", "梅思安 气体检测", "德尔格 气体检测", 
    "Teledyne 气体检测", "英思科 气体检测", "新宇宙 气体检测", "理研 气体检测", 
    "科尔康 气体检测", "特安 气体探测器", "格林通 气体探测器",
    "汉威 气体传感器", "聚光科技 气体监测", "翼捷 气体探测器", 
    "盟莆安 气体检测", "船舶 气体检测"
]

# ================= 1. Google News RSS 抓取 (优先) =================
def google_news_search(q):
    # 加上 when:7d 限制只搜最近7天的最新新闻，hl/gl/ceid 保证中文和国内相关
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q + ' when:7d')}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            xml_data = r.read()
            root = ET.fromstring(xml_data)
            items = []
            for item in root.findall('.//item')[:5]: # 每个词取前5条
                title = item.find('title').text if item.find('title') is not None else ""
                link = item.find('link').text if item.find('link') is not None else ""
                desc = item.find('description').text if item.find('description') is not None else ""
                # 简单去除描述里的 HTML 标签
                if desc:
                    desc = re.sub('<[^<]+>', '', desc)[:200]
                items.append({"title": title, "link": link, "snippet": desc})
            return items
    except Exception as e:
        print(f"Google News 抓取失败 {q}: {e}")
        return []

# ================= 2. 天行数据抓取 (兜底) =================
def tianapi_search(q):
    url = "https://apis.tianapi.com/generalnews/index?" + urllib.parse.urlencode({
        "key": TIANAPI_KEY, "word": q, "num": 5
    })
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            data = json.loads(r.read())
            if data.get("code") != 200: return []
            return [{"title": n.get("title",""), "link": n.get("url",""), "snippet": n.get("description","")} for n in data.get("result", {}).get("list", [])]
    except Exception as e:
        print(f"天行数据抓取失败 {q}: {e}")
        return []

# ================= 3. AI 总结与处理 =================
def ask_deepseek(raw_data, is_weekly):
    if not raw_data:
        print("警告：双源均未抓取到新闻，启用 AI 兜底生成。")
        raw_data = [{"title": "系统提示：今日无新动态，请基于行业常识生成趋势洞察。", "link": "", "snippet": ""}]

    if is_weekly:
        prompt = """你是资深行业分析师。提炼“近一周核心要闻”。输出严格JSON：
{
"date": "本周要闻汇总", 
"daily_summary": "一句话总结本周核心", 
"categories": [
  {"name": "一、气体探测", "sections": [
    {"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}, 
    {"title": "2. 各厂家最新产品动态", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}, 
    {"title": "3. 高增长垂直领域", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}
  ]}, 
  {"name": "二、火焰探测", "sections": [
    {"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}, 
    {"title": "2. 各厂家最新产品动态", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}, 
    {"title": "3. 高增长垂直领域", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}
  ]}, 
  {"name": "三、气体及火焰传感器", "sections": [
    {"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}, 
    {"title": "2. 新技术与市场洞察", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}, 
    {"title": "3. 各厂家最新产品动态", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}
  ]}
]
}
规则：每个小项必须生成内容，url字段若没有真实链接，请填 ""。"""
    else:
        prompt = """你是资深行业分析师。根据新闻输出严格JSON：
{
"date":"YYYY-MM-DD",
"daily_summary": "用一句话总结今日最核心的行业动向",
"categories": [
  {"name": "一、气体探测", "sections": [
    {"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}, 
    {"title": "2. 新技术与市场洞察", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}, 
    {"title": "3. 各厂家最新产品动态", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}, 
    {"title": "4. 高增长垂直领域", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}
  ]},
  {"name": "二、火焰探测", "sections": [
    {"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}, 
    {"title": "2. 各厂家最新产品动态", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}
  ]},
  {"name": "三、气体及火焰传感器", "sections": [
    {"title": "1. 新技术与市场洞察", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}, 
    {"title": "2. 各厂家最新产品动态", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}
  ]}
],
"no_major_change": false
}
规则：如果用户输入有新闻，提取真实 link 填入 url；若是系统生成的洞察，url 可以留空 ""。"""

    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:15000]}],
        "temperature": 0.3
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
        data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
    txt = re.sub(r"^```(json)?","",txt.strip())
    txt = re.sub(r"```$","",txt).strip()
    return json.loads(txt)

def force_urls(brief):
    if "categories" in brief:
        for cat in brief["categories"]:
            for sec in cat["sections"]:
                for item in sec["items"]:
                    if not item.get("url"):
                        kw = urllib.parse.quote(item.get("headline", "气体探测"))
                        item["url"] = f"https://www.baidu.com/s?wd={kw}"
    return brief

def extract_tenders(raw_data):
    if not raw_data or "系统提示" in raw_data[0].get("title", ""):
        return []
    prompt = """你是招投标情报专家。请从新闻中提取相关招标或采购意向。
输出严格JSON数组：[ {"date": "YYYY-MM-DD", "title": "", "detail": "", "url": ""} ]
如果没有，输出 []。"""
    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:15000]}],
        "temperature": 0.1
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
        data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = json.loads(r.read())["choices"][0]["message"]["content"]
        txt = re.sub(r"^```(json)?","",txt.strip())
        txt = re.sub(r"```$","",txt).strip()
        return json.loads(txt)
    except:
        return []

# ================= 4. 主程序 =================
def main():
    today = datetime.date.today().isoformat()
    raw = []
    
    print("开始抓取新闻...")
    for q in QUERIES:
        # 优先尝试 Google News
        res = google_news_search(q)
        if not res:
            # 如果 Google 没抓到，用天行数据兜底
            print(f" - Google 未找到 '{q}'，切换天行数据兜底")
            res = tianapi_search(q)
        else:
            print(f" - Google 成功抓取 '{q}' ({len(res)}条)")
            
        raw += res
        time.sleep(1) # 礼貌延迟
    
    print(f"共抓取到 {len(raw)} 条原始新闻，开始生成 AI 简报...")
    
    os.makedirs("briefs", exist_ok=True)

    daily_brief = ask_deepseek(raw, is_weekly=False)
    daily_brief = force_urls(daily_brief)
    daily_brief["date"] = today
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(daily_brief, f, ensure_ascii=False, indent=2)

    weekly_brief = ask_deepseek(raw, is_weekly=True)
    weekly_brief = force_urls(weekly_brief)
    with open("briefs/weekly.json","w",encoding="utf-8") as f:
        json.dump(weekly_brief, f, ensure_ascii=False, indent=2)
        
    new_tenders = extract_tenders(raw)
    existing_tenders = []
    tenders_path = "briefs/tenders.json"
    if os.path.exists(tenders_path):
        try:
            with open(tenders_path, "r", encoding="utf-8") as f: existing_tenders = json.load(f)
        except: pass
            
    all_tenders_dict = {t["title"]: t for t in existing_tenders if isinstance(t, dict) and "title" in t}
    for t in new_tenders:
        if isinstance(t, dict) and "title" in t: all_tenders_dict[t["title"]] = t
            
    three_months_ago = (datetime.date.today() - datetime.timedelta(days=90)).isoformat()
    valid_tenders = [t for t in all_tenders_dict.values() if t.get("date", today) >= three_months_ago]
    valid_tenders.sort(key=lambda x: x.get("date", ""), reverse=True)
    
    if len(valid_tenders) == 0 and len(existing_tenders) > 0:
        valid_tenders = existing_tenders

    with open(tenders_path, "w", encoding="utf-8") as f:
        json.dump(valid_tenders, f, ensure_ascii=False, indent=2)

    idx_path = "briefs/index.json"
    dates = []
    if os.path.exists(idx_path):
        with open(idx_path, "r") as f: dates = json.load(f)
    if today not in dates: dates.append(today)
    dates = sorted(set(dates), reverse=True)
    with open(idx_path,"w") as f: json.dump(dates, f, ensure_ascii=False)
    print("任务完成！")

if __name__ == "__main__":
    main()
