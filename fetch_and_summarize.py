import os, json, re, datetime, time
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

# 专属招投标搜索词（用综合新闻接口搜）
TENDER_QUERIES = [
    "气体探测器 招标", "气体检测 中标", "可燃气体报警器 采购", 
    "火焰探测器 招标", "气体传感器 采购", "半导体 特气 监测 招标"
]

# 日常新闻搜索词
NEWS_QUERIES = [
    "气体探测器 市场", "可燃气体探测器 政策", "气体传感器 新品",
    "霍尼韦尔 气体检测", "梅思安 气体检测", "德尔格 气体检测", 
    "Teledyne 气体检测", "英思科 气体检测", "新宇宙 气体检测", 
    "理研 气体检测", "科尔康 气体检测", "特安 气体探测器", 
    "汉威 气体传感器", "聚光科技 气体监测", "翼捷 气体探测器"
]

# 1. Google News (用于抓日常新闻)
def google_news_search(q):
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q + ' when:7d')}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            root = ET.fromstring(r.read())
            items = []
            for item in root.findall('.//item')[:5]:
                title = item.find('title').text if item.find('title') is not None else ""
                link = item.find('link').text if item.find('link') is not None else ""
                desc = item.find('description').text if item.find('description') is not None else ""
                if desc: desc = re.sub('<[^<]+>', '', desc)[:200]
                items.append({"title": title, "link": link, "snippet": desc})
            return items
    except Exception:
        return []

# 2. 天行综合新闻 (用于兜底日常新闻)
def tianapi_search(q):
    url = "https://apis.tianapi.com/generalnews/index?" + urllib.parse.urlencode({
        "key": TIANAPI_KEY, "word": q, "num": 5
    })
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            data = json.loads(r.read())
            if data.get("code") != 200: return []
            return [{"title": n.get("title",""), "link": n.get("url",""), "snippet": n.get("description","")} for n in data.get("result", {}).get("list", [])]
    except Exception:
        return []

# 3. 【核心修改】专用于抓取招投标的综合新闻接口
def tender_news_search(q):
    url = "https://apis.tianapi.com/generalnews/index?" + urllib.parse.urlencode({
        "key": TIANAPI_KEY, "word": q, "num": 10 # 招投标词条多抓取一些
    })
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            data = json.loads(r.read())
            if data.get("code") != 200: return []
            return [{"title": n.get("title",""), "link": n.get("url",""), "snippet": n.get("description","")} for n in data.get("result", {}).get("list", [])]
    except Exception:
        return []

# 4. AI 生成日报/周报
def ask_deepseek(raw_data, is_weekly):
    if not raw_data:
        raw_data = [{"title": "今日暂无最新动态，请基于行业常识生成洞察。", "link": "", "snippet": ""}]

    if is_weekly:
        prompt = """你是资深行业分析师。提炼“近一周核心要闻”。输出严格JSON：
{"date": "本周要闻汇总", "daily_summary": "一句话总结", "categories": [{"name": "一、气体探测", "sections": [{"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}, {"title": "2. 各厂家最新产品动态", "items": []}, {"title": "3. 高增长垂直领域", "items": []}]}, {"name": "二、火焰探测", "sections": []}, {"name": "三、气体及火焰传感器", "sections": []}]}"""
    else:
        prompt = """你是资深行业分析师。根据新闻输出严格JSON：
{"date":"YYYY-MM-DD", "daily_summary": "一句话总结", "categories": [{"name": "一、气体探测", "sections": [{"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}, {"title": "2. 新技术与市场洞察", "items": []}, {"title": "3. 各厂家最新产品动态", "items": []}, {"title": "4. 高增长垂直领域", "items": []}]}, {"name": "二、火焰探测", "sections": []}, {"name": "三、气体及火焰传感器", "sections": []}]}"""
    
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:15000]}], "temperature": 0.3}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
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

# 5. 招投标专属 AI 提取（含商机推断）
def extract_tenders(tender_raw_data):
    if not tender_raw_data: return []
    prompt = """你是招投标情报专家。请从新闻列表中提取【招标、中标、采购公告】。
如果新闻中没有直接的标讯，请根据新闻中提到的扩产、政策、项目等，**推演并生成 2 条有价值的潜在商机**。
输出严格JSON数组：
[ {"date": "YYYY-MM-DD", "title": "项目/商机名称", "detail": "采购单位及需求", "url": "链接"} ]
如果没有，输出 []。"""
    
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(tender_raw_data, ensure_ascii=False)[:15000]}], "temperature": 0.4}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = json.loads(r.read())["choices"][0]["message"]["content"]
        txt = re.sub(r"^```(json)?","",txt.strip())
        txt = re.sub(r"```$","",txt).strip()
        return json.loads(txt)
    except:
        return []

def main():
    today = datetime.date.today().isoformat()
    
    # 1. 抓日常新闻 (Google 优先，天行兜底)
    news_raw = []
    for q in NEWS_QUERIES:
        res = google_news_search(q)
        if not res: res = tianapi_search(q)
        news_raw += res
        time.sleep(1)
        
    # 2. 抓招投标 (使用天行综合新闻接口)
    print("开始抓取招投标线索...")
    tenders_raw = []
    for q in TENDER_QUERIES:
        res = tender_news_search(q)
        tenders_raw += res
        print(f" - 招投标词 '{q}' 抓取到 {len(res)} 条线索")
        time.sleep(1)
    
    os.makedirs("briefs", exist_ok=True)

    # 3. 更新日报与周报
    print("正在生成日报与周报...")
    daily_brief = ask_deepseek(news_raw, is_weekly=False)
    daily_brief = force_urls(daily_brief)
    daily_brief["date"] = today
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(daily_brief, f, ensure_ascii=False, indent=2)

    weekly_brief = ask_deepseek(news_raw, is_weekly=True)
    weekly_brief = force_urls(weekly_brief)
    with open("briefs/weekly.json","w",encoding="utf-8") as f:
        json.dump(weekly_brief, f, ensure_ascii=False, indent=2)
        
    # 4. 提取并合并招投标
    print("正在从线索中提取招投标并挖掘商机...")
    new_tenders = extract_tenders(tenders_raw)
    
    existing_tenders = []
    tenders_path = "briefs/tenders.json"
    if os.path.exists(tenders_path):
        try:
            with open(tenders_path, "r", encoding="utf-8") as f: existing_tenders = json.load(f)
        except: pass
            
    # 合并去重
    all_tenders_dict = {t["title"]: t for t in existing_tenders if isinstance(t, dict) and "title" in t}
    for t in new_tenders:
        if isinstance(t, dict) and "title" in t: 
            t["date"] = today 
            all_tenders_dict[t["title"]] = t
            
    valid_tenders = [t for t in all_tenders_dict.values() if t.get("date", today) >= (datetime.date.today() - datetime.timedelta(days=90)).isoformat()]
    valid_tenders.sort(key=lambda x: x.get("date", ""), reverse=True)
    valid_tenders = valid_tenders[:30] # 最多保留30条

    # 防清空机制
    if len(valid_tenders) == 0 and len(existing_tenders) > 0:
        print("今日无新标讯，保留历史数据。")
        valid_tenders = existing_tenders

    with open(tenders_path, "w", encoding="utf-8") as f:
        json.dump(valid_tenders, f, ensure_ascii=False, indent=2)
        
    # 5. 更新日期索引
    idx_path = "briefs/index.json"
    dates = []
    if os.path.exists(idx_path):
        with open(idx_path, "r") as f: dates = json.load(f)
    if today not in dates: dates.append(today)
    dates = sorted(set(dates), reverse=True)
    with open(idx_path,"w") as f: json.dump(dates, f, ensure_ascii=False)
    
    print("任务全部完成！")

if __name__ == "__main__":
    main()
