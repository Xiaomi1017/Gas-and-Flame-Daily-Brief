import os, json, re, datetime, time
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

# 【重点强化】新增了储能出口、可感可知、科尔康的专属搜索词
TENDER_QUERIES = [
    "气体探测器 招标", "气体检测 中标", "可燃气体报警器 采购", 
    "火焰探测器 招标", "储能 气体探测 招标", "储能 出口 气体检测",
    "汉威 气体检测 中标", "特安 气体探测器 中标", "翼捷 气体探测器 中标"
]

NEWS_QUERIES = [
    "气体探测器 市场", "可燃气体探测器 政策", "气体传感器 新品",
    "霍尼韦尔 气体检测", "梅思安 气体检测", "德尔格 气体检测", 
    "Teledyne 气体检测", "英思科 气体检测", "新宇宙 气体检测", 
    "理研 气体检测", "科尔康 Crowcon 储能", "可感可知 Kesensor 储能", 
    "特安 气体探测器", "汉威 气体传感器", "聚光科技 气体监测", 
    "储能 消防 气体探测 出口", "半导体 特气 监测", "数据中心 消防"
]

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

def tender_baidu_search(q):
    search_kw = f"{q} site:ccgp.gov.cn OR site:chinabidding.com OR site:chinabiding.cn"
    url = f"https://www.baidu.com/s?wd={urllib.parse.quote(search_kw)}&rn=10"
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9'
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            html = r.read().decode('utf-8', errors='ignore')
            pattern = re.compile(r'<h3[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?</h3>.*?<span[^>]*class="content-right_[^"]*"[^>]*>(.*?)</span>', re.S)
            matches = pattern.findall(html)
            items = []
            for link, title, snippet in matches[:8]:
                clean_title = re.sub(r'<[^>]+>', '', title).strip()
                clean_snippet = re.sub(r'<[^>]+>', '', snippet).strip()
                if any(kw in clean_title for kw in ['招标', '中标', '采购', '成交', '候选人', '结果公告']):
                    items.append({"title": clean_title, "link": link, "snippet": clean_snippet})
            return items
    except Exception as e:
        return []

def ask_deepseek(raw_data, is_weekly):
    if not raw_data:
        raw_data = [{"title": "今日暂无最新动态，请基于行业常识生成洞察。", "link": "", "snippet": ""}]

    if is_weekly:
        prompt = """你是资深行业分析师。提炼“近一周核心要闻”。输出严格JSON：
{"date": "本周要闻汇总", "daily_summary": "一句话总结", "categories": [{"name": "一、气体探测", "sections": [{"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}, {"title": "2. 各厂家最新产品动态", "items": []}, {"title": "3. 高增长垂直领域", "items": []}]}, {"name": "二、火焰探测", "sections": []}, {"name": "三、气体及火焰传感器", "sections": []}]}"""
    else:
        prompt = """你是资深行业分析师。根据新闻输出严格JSON：
{"date":"YYYY-MM-DD", "daily_summary": "一句话总结", "categories": [{"name": "一、气体探测", "sections": [{"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}, {"title": "2. 新技术与市场洞察", "items": []}, {"title": "3. 各厂家最新产品动态", "items": []}, {"title": "4. 高增长垂直领域", "items": []}]}, {"name": "二、火焰探测", "sections": []}, {"name": "三、气体及火焰传感器", "sections": []}]}
规则：
1. 重点留意“储能出海”相关的新闻。
2. 厂家动态中，必须特别关注霍尼韦尔、科尔康(Crowcon)、可感可知(Kesensor)在储能领域的动作。"""
    
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:15000]}], "temperature": 0.3}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
    txt = re.sub(r"^```(json)?","",txt.strip())
    txt = re.sub(r"```$","",txt.strip())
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

def extract_tenders(tender_raw_data, news_raw_data):
    if not tender_raw_data:
        tender_raw_data = news_raw_data
        infer_mode = True
    else:
        infer_mode = False

    if not tender_raw_data: return []

    if infer_mode:
        prompt = """你是顶级的B2B销售总监。根据提供的行业新闻，推断并生成 3 条极具商业价值的“潜在招投标商机”。
特别关注：储能出海合规、半导体特气监测。
输出严格JSON数组：[ {"date": "YYYY-MM-DD", "title": "商机名称", "detail": "推演背景与需求", "url": ""} ]"""
    else:
        prompt = """你是招投标情报专家。请从网页抓取结果中提取真实的【招标、中标、采购公告】。
输出严格JSON数组：[ {"date": "YYYY-MM-DD", "title": "项目名称", "detail": "采购单位及需求", "url": "原文链接"} ]"""
    
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(tender_raw_data, ensure_ascii=False)[:15000]}], "temperature": 0.5 if infer_mode else 0.2}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = json.loads(r.read())["choices"][0]["message"]["content"]
        txt = re.sub(r"^```(json)?","",txt.strip())
        txt = re.sub(r"```$","",txt.strip())
        return json.loads(txt)
    except Exception:
        return []

def main():
    today = datetime.date.today().isoformat()
    news_raw = []
    for q in NEWS_QUERIES:
        res = google_news_search(q)
        if not res: res = tianapi_search(q)
        news_raw += res
        time.sleep(1)
        
    tenders_raw = []
    for q in TENDER_QUERIES:
        res = tender_baidu_search(q)
        tenders_raw += res
        time.sleep(2)
    
    os.makedirs("briefs", exist_ok=True)

    daily_brief = ask_deepseek(news_raw, is_weekly=False)
    daily_brief = force_urls(daily_brief)
    daily_brief["date"] = today
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(daily_brief, f, ensure_ascii=False, indent=2)

    weekly_brief = ask_deepseek(news_raw, is_weekly=True)
    weekly_brief = force_urls(weekly_brief)
    with open("briefs/weekly.json","w",encoding="utf-8") as f:
        json.dump(weekly_brief, f, ensure_ascii=False, indent=2)
        
    new_tenders = extract_tenders(tenders_raw, news_raw)
    
    existing_tenders = []
    tenders_path = "briefs/tenders.json"
    if os.path.exists(tenders_path):
        try:
            with open(tenders_path, "r", encoding="utf-8") as f: existing_tenders = json.load(f)
        except: pass
            
    all_tenders_dict = {t["title"]: t for t in existing_tenders if isinstance(t, dict) and "title" in t}
    for t in new_tenders:
        if isinstance(t, dict) and "title" in t: 
            t["date"] = today 
            all_tenders_dict[t["title"]] = t
            
    valid_tenders = [t for t in all_tenders_dict.values() if t.get("date", today) >= (datetime.date.today() - datetime.timedelta(days=90)).isoformat()]
    valid_tenders.sort(key=lambda x: x.get("date", ""), reverse=True)
    valid_tenders = valid_tenders[:30]

    for t in valid_tenders:
        if not t.get("url"):
            kw = urllib.parse.quote(t.get("title", "招投标"))
            t["url"] = f"https://www.baidu.com/s?wd={kw}"

    with open(tenders_path, "w", encoding="utf-8") as f:
        json.dump(valid_tenders, f, ensure_ascii=False, indent=2)
        
    print("任务全部完成！")

if __name__ == "__main__":
    main()
