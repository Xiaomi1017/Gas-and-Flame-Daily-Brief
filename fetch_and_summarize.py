import os, json, re, datetime, time
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

# 【修复时区】强制使用东八区北京时间
def get_bj_time():
    utc_now = datetime.datetime.utcnow()
    bj_now = utc_now + datetime.timedelta(hours=8)
    return bj_now

CORE_COMPANIES = [
    "霍尼韦尔 气体检测", "汉威科技 气体传感器", "特安 气体探测器", 
    "理研 RIKEN 气体检测", "梅思安 MSA 气体检测", "德尔格 Dräger 气体检测",
    "科尔康 Crowcon 储能", "可感可知 Kesensor", "Teledyne 气体检测",
    "英思科 气体检测", "新宇宙 气体检测", "聚光科技 气体监测",
    "翼捷 气体探测器", "盟莆安 气体检测", "气体探测 政策 标准", 
    "火焰探测 新品 认证", "气体传感器 MEMS",
    "Citytech 气体传感器", "Alphasense 气体传感器", 
    "Membrane 气体传感器", "盛密科技 气体传感器"
]

TARGET_ACCOUNTS = [
    "安全知行合一", "北京理研仪器技术开发有限公司", "材料化学动态", 
    "DetectorConsult", "电仪打工人", "EHS法规", "汉威科技集团股份有限公司", 
    "化工365", "慧感泄漏监测", "理研计器RKKC", "氯碱产业网", 
    "宁波柯力传感科技股份有限公司", "气体传感研习社", "盛密科技", 
    "生态环境部", "英特赛菲安全防护", "中关村储能产业技术联盟", 
    "中国大气环保网", "中国国际环保展CIEPEC", "中国国际消防展", 
    "中国认证认可", "光伏储能网", "仪表圈", "北海造船", "cippe振威国际石油展"
]

WECHAT_QUERIES = [f"{account} 气体 传感器 安全" for account in TARGET_ACCOUNTS]
TENDER_QUERIES = ["气体探测器 招标", "气体检测 中标", "火焰探测器 招标", "储能 气体探测 招标", "汉威 气体检测 中标", "特安 气体探测器 中标"]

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
    except Exception: return []

def tianapi_search(q):
    url = "https://apis.tianapi.com/generalnews/index?" + urllib.parse.urlencode({"key": TIANAPI_KEY, "word": q, "num": 5})
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            data = json.loads(r.read())
            if data.get("code") != 200: return []
            return [{"title": n.get("title",""), "link": n.get("url",""), "snippet": n.get("description","")} for n in data.get("result", {}).get("list", [])]
    except Exception: return []

def sogou_wechat_search(q):
    url = f"https://weixin.sogou.com/weixin?type=2&query={urllib.parse.quote(q)}"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            html = r.read().decode('utf-8', errors='ignore')
            pattern = re.compile(r'<h3>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>\s*</h3>', re.S)
            matches = pattern.findall(html)
            items = []
            for link, title in matches[:2]: 
                clean_title = re.sub(r'<[^>]+>', '', title).strip()
                if link.startswith('/'): link = "https://weixin.sogou.com" + link
                items.append({"title": clean_title, "link": link, "snippet": "微信公众号文章"})
            return items
    except Exception: return []

def tender_baidu_search(q):
    search_kw = f"{q} site:ccgp.gov.cn OR site:chinabidding.com"
    url = f"https://www.baidu.com/s?wd={urllib.parse.quote(search_kw)}&rn=10"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            html = r.read().decode('utf-8', errors='ignore')
            pattern = re.compile(r'<h3[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?</h3>', re.S)
            matches = pattern.findall(html)
            items = []
            for link, title in matches[:5]:
                clean_title = re.sub(r'<[^>]+>', '', title).strip()
                # 过滤掉纯广告和代理机构
                if any(kw in clean_title for kw in ['招标', '中标', '采购', '成交']) and '代理' not in clean_title and '政策' not in clean_title:
                    items.append({"title": clean_title, "link": link, "snippet": ""})
            return items
    except Exception: return []

def force_urls(brief):
    if "categories" in brief:
        for cat in brief["categories"]:
            for sec in cat.get("sections", []):
                for item in sec.get("items", []):
                    if not item.get("url"):
                        kw = urllib.parse.quote(item.get("headline", "气体探测"))
                        item["url"] = f"https://www.baidu.com/s?wd={kw}"
    return brief

def ask_deepseek_daily(raw_data):
    today_str = get_bj_time().date().isoformat()
    if not raw_data:
        raw_data = [{"title": "今日暂无最新动态。", "link": "", "snippet": ""}]
    
    prompt = f"""你是顶级行业分析师。从下方真实新闻素材中提取内容，构建“今日研报”。
**绝对禁止编造数据！如果没有查到具体的数字、标准号，宁可留空，也绝不允许捏造！**
严格分为四大类：“气体探测”、“火焰探测”、“垂直领域”、“气体及火焰传感器”。
JSON结构要求（不要输任何多余文字）：
{{
"date":"{today_str}",
"daily_summary": "一句话总结今日核心洞察",
"categories": [
  {{
    "name": "气体探测",
    "market_overview": "一段市场趋势总结",
    "policies": [{{"standard": "标准号", "status": "状态", "content": "核心内容"}}],
    "market_data": [{{"value": "数字", "label": "指标", "trend": "up"}}],
    "products": [{{"brand": "品牌", "region": "国内/国外", "items": ["产品动态"]}}]
  }},
  {{"name": "火焰探测", "market_overview": "...", "policies": [], "market_data": [], "products": []}},
  {{
    "name": "垂直领域",
    "segments": [
      {{"title": "储能行业", "icon": "🔋", "color": "green", "points": ["要点1"]}},
      {{"title": "数据中心", "icon": "🖥️", "color": "orange", "points": ["要点1"]}},
      {{"title": "船舶行业", "icon": "🚢", "color": "blue", "points": ["要点1"]}}
    ]
  }},
  {{
    "name": "气体及火焰传感器", 
    "market_overview": "传感器市场概况...", 
    "policies": [], 
    "market_data": [], 
    "products": [
       // 重点提取：Citytech, Alphasense, Membrane, 盛密科技, 汉威等。没有就留空。
    ] 
  }}
]
}}
如果没有相关内容，policies/market_data可以为空数组[]，但 products 和 market_overview 必须有内容。"""
    
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:20000]}], "temperature": 0.2}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
    txt = re.sub(r"^```(json)?","",txt.strip())
    txt = re.sub(r"```$","",txt.strip())
    return json.loads(txt)

def ask_deepseek_weekly(today, current_news_raw):
    history_text = ""
    # 【修复历史读取 Bug】兼容最新的研报格式
    for i in range(1, 8):
        d = (get_bj_time().date() - datetime.timedelta(days=i)).isoformat()
        path = f"briefs/{d}.json"
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    hist_data = json.load(f)
                    # 提取 market_overview
                    for cat in hist_data.get("categories", []):
                        if cat.get("market_overview"):
                            history_text += f"- {cat.get('name')}概况: {cat.get('market_overview')}\n"
                        # 提取 products
                        for prod in cat.get("products", []):
                            for item in prod.get("items", []):
                                history_text += f"- {prod.get('brand')}: {item}\n"
                        # 提取垂直领域 segments
                        for seg in cat.get("segments", []):
                            for pt in seg.get("points", []):
                                history_text += f"- {seg.get('title')}: {pt}\n"
            except: pass
    
    if len(history_text) < 500:
        for n in current_news_raw: history_text += f"- {n.get('title','')}: {n.get('snippet','')}\n"

    prompt = f"""你是首席战略官。根据最近一周素材复盘宏观趋势：
{history_text[:15000]}
输出严格JSON：
{{
"date": "本周要闻汇总", 
"daily_summary": "一句话总结本周核心趋势",
"categories": [
  {{"name": "一、宏观趋势与政策风向", "sections": [{{"title": "核心政策与标准变化", "items": [{{"headline":"","detail":"","url":"","signal":"watch"}}]}}, {{"title": "高潜领域掘金", "items": []}}]}}, 
  {{"name": "二、大厂竞品攻防战", "sections": [{{"title": "核心大厂大动作", "items": []}}, {{"title": "传感器巨头动态", "items": []}}]}}, 
  {{"name": "三、技术演进与下周预测", "sections": [{{"title": "下周市场机遇预测", "items": []}}]}}
]
}}"""
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}], "temperature": 0.4}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
    txt = re.sub(r"^```(json)?","",txt.strip())
    txt = re.sub(r"```$","",txt.strip())
    return json.loads(txt)

def extract_tenders(tender_raw_data):
    if not tender_raw_data: return []
    prompt = """提取真实的【招标、中标】公告。输出严格JSON数组：[ {"date": "YYYY-MM-DD", "title": "项目名称", "detail": "采购需求", "url": "链接"} ]"""
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(tender_raw_data, ensure_ascii=False)[:15000]}], "temperature": 0.2}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = json.loads(r.read())["choices"][0]["message"]["content"]
        txt = re.sub(r"^```(json)?","",txt.strip())
        txt = re.sub(r"```$","",txt.strip())
        return json.loads(txt)
    except: return []

def main():
    today = get_bj_time().date().isoformat()
    news_raw = []
    
    print("1. 抓取全网新闻与公众号...")
    for q in CORE_COMPANIES:
        res = google_news_search(q)
        if not res: res = tianapi_search(q)
        news_raw += res
        time.sleep(1)
        
    for q in WECHAT_QUERIES:
        res = sogou_wechat_search(q)
        news_raw += res
        time.sleep(3)
        
    print("2. 百度定向抓取招投标...")
    tenders_raw = []
    for q in TENDER_QUERIES:
        res = tender_baidu_search(q)
        tenders_raw += res
        time.sleep(2)
    
    os.makedirs("briefs", exist_ok=True)

    print("3. 生成今日实时研报...")
    daily_brief = ask_deepseek_daily(news_raw)
    daily_brief = force_urls(daily_brief) 
    daily_brief["date"] = today
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(daily_brief, f, ensure_ascii=False, indent=2)

    print("4. 生成本周战略复盘...")
    weekly_brief = ask_deepseek_weekly(today, news_raw)
    weekly_brief = force_urls(weekly_brief)
    with open("briefs/weekly.json","w",encoding="utf-8") as f:
        json.dump(weekly_brief, f, ensure_ascii=False, indent=2)

    print("5. 整理招投标（防清空）...")
    new_tenders = extract_tenders(tenders_raw)
    existing_tenders = []
    if os.path.exists("briefs/tenders.json"):
        try:
            with open("briefs/tenders.json", "r", encoding="utf-8") as f: existing_tenders = json.load(f)
        except: pass
    valid_tenders = existing_tenders + new_tenders
    valid_tenders.sort(key=lambda x: x.get("date", ""), reverse=True)
    with open("briefs/tenders.json", "w", encoding="utf-8") as f:
        json.dump(valid_tenders[:30], f, ensure_ascii=False, indent=2)

    print("任务完成！")

if __name__ == "__main__":
    main()
