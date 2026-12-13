import os, json, re, datetime, time
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

# 专属招投标搜索词
TENDER_QUERIES = [
    "气体探测器 招标", "气体检测 中标", "可燃气体报警器 采购", 
    "火焰探测器 招标", "气体传感器 采购", "半导体 特气 监测 招标",
    "汉威 气体检测 中标", "特安 气体探测器 中标", "翼捷 气体探测器 中标"
]

# 日常新闻搜索词
NEWS_QUERIES = [
    "气体探测器 市场", "可燃气体探测器 政策", "气体传感器 新品",
    "霍尼韦尔 气体检测", "梅思安 气体检测", "德尔格 气体检测", 
    "Teledyne 气体检测", "英思科 气体检测", "新宇宙 气体检测", 
    "理研 气体检测", "科尔康 气体检测", "特安 气体探测器", 
    "汉威 气体传感器", "聚光科技 气体监测", "翼捷 气体探测器",
    "储能 消防 气体探测", "半导体 特气 监测", "数据中心 消防"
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

# 2. 天行综合新闻 (兜底)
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

# 3. 【核心升级】直接用百度搜索定向抓取招投标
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
            # 正则提取百度搜索结果中的标题、链接和摘要
            pattern = re.compile(r'<h3[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?</h3>.*?<span[^>]*class="content-right_[^"]*"[^>]*>(.*?)</span>', re.S)
            matches = pattern.findall(html)
            items = []
            for link, title, snippet in matches[:8]:
                clean_title = re.sub(r'<[^>]+>', '', title).strip()
                clean_snippet = re.sub(r'<[^>]+>', '', snippet).strip()
                # 只有标题里包含相关关键词才提取
                if any(kw in clean_title for kw in ['招标', '中标', '采购', '成交', '候选人', '结果公告']):
                    items.append({"title": clean_title, "link": link, "snippet": clean_snippet})
            return items
    except Exception as e:
        print(f"百度招投标抓取异常: {e}")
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

# 5. 招投标专属 AI 提取（含推演逻辑）
def extract_tenders(tender_raw_data, news_raw_data):
    # 如果百度没有抓到真实标讯，就用日常新闻触发AI推演
    if not tender_raw_data:
        print("未抓到真实标讯，AI 将基于今日新闻推演潜在商机...")
        tender_raw_data = news_raw_data
        infer_mode = True
    else:
        infer_mode = False

    if not tender_raw_data: return []

    if infer_mode:
        prompt = """你是顶级的B2B销售总监。根据提供的行业新闻，推断并生成 3 条极具商业价值的“潜在招投标商机”。
要求：
- 标题要像真实的采购项目。
- detail 说明推演背景与建议跟进的产品。
- 如果是推演的，url 留空。
输出严格JSON数组：
[ {"date": "YYYY-MM-DD", "title": "商机名称", "detail": "推演背景与需求", "url": ""} ]"""
    else:
        prompt = """你是招投标情报专家。请从提供的网页抓取结果中提取真实的【招标、中标、采购公告】。
输出严格JSON数组：
[ {"date": "YYYY-MM-DD", "title": "项目名称", "detail": "采购单位及需求", "url": "原文链接"} ]"""
    
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(tender_raw_data, ensure_ascii=False)[:15000]}], "temperature": 0.5 if infer_mode else 0.2}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = json.loads(r.read())["choices"][0]["message"]["content"]
        txt = re.sub(r"^```(json)?","",txt.strip())
        txt = re.sub(r"```$","",txt.strip())
        return json.loads(txt)
    except Exception as e:
        print("AI推演/提取失败:", e)
        return []

def main():
    today = datetime.date.today().isoformat()
    
    # 1. 抓日常新闻
    news_raw = []
    print("开始抓取日常新闻...")
    for q in NEWS_QUERIES:
        res = google_news_search(q)
        if not res: res = tianapi_search(q)
        news_raw += res
        time.sleep(1)
        
    # 2. 百度直搜真实招投标
    tenders_raw = []
    print("开始通过百度直搜招投标线索...")
    for q in TENDER_QUERIES:
        res = tender_baidu_search(q)
        tenders_raw += res
        print(f" - 百度抓取 '{q}' 到 {len(res)} 条真实线索")
        time.sleep(2) # 百度抓取加长间隔，防止被封IP
    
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
        
    # 4. 提取或推演招投标
    new_tenders = extract_tenders(tenders_raw, news_raw)
    
    existing_tenders = []
    tenders_path = "briefs/tenders.json"
    if os.path.exists(tenders_path):
        try:
            with open(tenders_path, "r", encoding="utf-8") as f: existing_tenders = json.load(f)
        except: pass
            
    # 合并数据
    all_tenders_dict = {t["title"]: t for t in existing_tenders if isinstance(t, dict) and "title" in t}
    for t in new_tenders:
        if isinstance(t, dict) and "title" in t: 
            t["date"] = today 
            all_tenders_dict[t["title"]] = t
            
    # 过滤和排序（近三个月）
    valid_tenders = [t for t in all_tenders_dict.values() if t.get("date", today) >= (datetime.date.today() - datetime.timedelta(days=90)).isoformat()]
    valid_tenders.sort(key=lambda x: x.get("date", ""), reverse=True)
    valid_tenders = valid_tenders[:30]

    # 给推演的商机也加上搜索链接
    for t in valid_tenders:
        if not t.get("url"):
            kw = urllib.parse.quote(t.get("title", "招投标"))
            t["url"] = f"https://www.baidu.com/s?wd={kw}"

    with open(tenders_path, "w", encoding="utf-8") as f:
        json.dump(valid_tenders, f, ensure_ascii=False, indent=2)
        
    print("任务全部完成！")

if __name__ == "__main__":
    main()
