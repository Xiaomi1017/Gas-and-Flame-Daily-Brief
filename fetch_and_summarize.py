import os, json, re, datetime, time, email.utils
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

def get_bj_time():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=8)

CN_QUERIES = [
    "气体探测器 招标", "气体检测 中标", "火焰探测器 招标", "储能 气体探测 招标", "半导体 特气 监测",
    "汉威科技 气体传感器", "特安 气体探测器", "聚光科技 气体监测", "翼捷 气体探测器", "盟莆安 气体检测",
    "气体探测 政策 标准", "气体传感器 MEMS", "Citytech 气体传感器", "Alphasense 气体传感器", "盛密科技 气体传感器"
]

EN_QUERIES = [
    "Honeywell gas detection new release",
    "MSA Safety gas detector",
    "Draeger gas detection",
    "Teledyne gas detection",
    "Crowcon gas detector",
    "Alphasense gas sensor",
    "Membrane gas sensor",
    "Industrial gas detection system",
    "Flame detector new product",
    "Semiconductor gas detection"
]

GLOBAL_RSS_FEEDS = [
    "https://feed.businesswire.com/rss/home/?rss=G22",
    "https://feed.businesswire.com/rss/home/?rss=G11",
    "https://www.prnewswire.com/rss/news-releases-list.rss",
    "https://www.gasworld.com/rss/"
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
TENDER_QUERIES = ["气体探测器 招标", "气体检测 中标", "火焰探测器 招标", "储能 气体探测 招标", "汉威 气体检测 中标", "特安 气体探测器 中标", "半导体 气体检测 招标"]

def google_news_search(q, is_en=False):
    if is_en:
        url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q + ' when:30d')}&hl=en-US&gl=US&ceid=US:en"
    else:
        url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q + ' when:7d')}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            root = ET.fromstring(r.read())
            items = []
            for item in root.findall('.//item')[:10]:
                title = item.find('title').text if item.find('title') is not None else ""
                link = item.find('link').text if item.find('link') is not None else ""
                desc = item.find('description').text if item.find('description') is not None else ""
                if desc: desc = re.sub('<[^<]+>', '', desc)[:200]
                if link: items.append({"title": title, "link": link, "snippet": desc})
            return items
    except Exception:
        return []

def fetch_global_rss(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            root = ET.fromstring(r.read())
            items = []
            now_utc = datetime.datetime.now(datetime.timezone.utc)
            for item in root.findall('.//item')[:20]:
                title = item.find('title').text if item.find('title') is not None else ""
                link = item.find('link').text if item.find('link') is not None else ""
                desc = item.find('description').text if item.find('description') is not None else ""
                pub_date_str = item.find('pubDate').text if item.find('pubDate') is not None else ""
                is_recent = True
                if pub_date_str:
                    try:
                        pub_date = email.utils.parsedate_to_datetime(pub_date_str)
                        if pub_date.tzinfo is None:
                            pub_date = pub_date.replace(tzinfo=datetime.timezone.utc)
                        if (now_utc - pub_date).days > 30:
                            is_recent = False
                    except Exception:
                        pass
                if desc: desc = re.sub('<[^<]+>', '', desc)[:200]
                text_check = (title + " " + desc).lower()
                kws = ['gas', 'sensor', 'detector', 'safety', 'flame', 'fire', 'hazard', 'methane', 'h2s', 'voc', 'semiconductor']
                if is_recent and any(k in text_check for k in kws) and link:
                    items.append({"title": title, "link": link, "snippet": desc})
            return items
    except Exception as e:
        print(f"外网 RSS 抓取失败: {url}, 错误: {e}")
        return []

def tianapi_search(q):
    url = "https://apis.tianapi.com/generalnews/index?" + urllib.parse.urlencode({"key": TIANAPI_KEY, "word": q, "num": 5})
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            data = json.loads(r.read())
            if data.get("code") != 200: return []
            return [{"title": n.get("title",""), "link": n.get("url",""), "snippet": n.get("description","")} for n in data.get("result", {}).get("list", [])]
    except Exception:
        return []

def sogou_wechat_search(q):
    url = f"https://weixin.sogou.com/weixin?type=2&query={urllib.parse.quote(q)}"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            html = r.read().decode('utf-8', errors='ignore')
            pattern = re.compile(r'<h3>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>\s*</h3>', re.S)
            items = []
            for link, title in pattern.findall(html)[:2]:
                clean_title = re.sub(r'<[^>]+>', '', title).strip()
                if link.startswith('/'): link = "https://weixin.sogou.com" + link
                if link and clean_title:
                    items.append({"title": clean_title, "link": link, "snippet": "微信公众号文章"})
            return items
    except Exception:
        return []

def tender_baidu_search(q):
    search_kw = f"{q} site:ccgp.gov.cn OR site:chinabidding.com"
    url = f"https://www.baidu.com/s?wd={urllib.parse.quote(search_kw)}&rn=10"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            html = r.read().decode('utf-8', errors='ignore')
            pattern = re.compile(r'<h3[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?</h3>', re.S)
            items = []
            for link, title in pattern.findall(html)[:5]:
                clean_title = re.sub(r'<[^>]+>', '', title).strip()
                if any(kw in clean_title for kw in ['招标', '中标', '采购', '成交']) and '代理' not in clean_title and '政策' not in clean_title:
                    items.append({"title": clean_title, "link": link, "snippet": ""})
            return items
    except Exception:
        return []

def dedup_news(items):
    seen = set()
    out = []
    for it in items:
        t = (it.get("title") or "").strip().lower()
        if not t or t in seen:
            continue
        seen.add(t)
        out.append(it)
    return out

def safe_json_loads(txt, fallback):
    try:
        txt = re.sub(r"^```(json)?", "", txt.strip())
        txt = re.sub(r"```$", "", txt).strip()
        return json.loads(txt)
    except Exception as e:
        print("JSON解析失败:", e)
        return fallback

def sanitize_brief(brief):
    if not isinstance(brief, dict):
        return {"categories": []}
    if "categories" not in brief or not isinstance(brief["categories"], list):
        brief["categories"] = []
    clean_cats = []
    for cat in brief["categories"]:
        if not isinstance(cat, dict): continue
        clean_cat = {
            "name": str(cat.get("name", "未命名板块")),
            "market_overview": str(cat.get("market_overview", "")),
            "policies": [], "market_data": [], "products": [], "segments": [], "sections": []
        }
        for p in (cat.get("policies") or []):
            if isinstance(p, dict):
                clean_cat["policies"].append({
                    "standard": str(p.get("standard","")),
                    "status": str(p.get("status","")),
                    "content": str(p.get("content",""))
                })
        for d in (cat.get("market_data") or []):
            if isinstance(d, dict):
                clean_cat["market_data"].append({
                    "value": str(d.get("value","")),
                    "label": str(d.get("label",""))
                })
        for pr in (cat.get("products") or []):
            if isinstance(pr, dict):
                clean_items = []
                for i in (pr.get("items") or []):
                    if isinstance(i, dict):
                        clean_items.append({"text": str(i.get("text","")), "url": str(i.get("url",""))})
                    else:
                        clean_items.append({"text": str(i), "url": ""})
                clean_cat["products"].append({
                    "brand": str(pr.get("brand","")),
                    "region": str(pr.get("region","")),
                    "items": clean_items
                })
        for sg in (cat.get("segments") or []):
            if isinstance(sg, dict):
                clean_cat["segments"].append({
                    "title": str(sg.get("title","")),
                    "icon": str(sg.get("icon","📌")),
                    "color": str(sg.get("color","blue")),
                    "points": [str(pt) for pt in (sg.get("points") or [])]
                })
        for sc in (cat.get("sections") or []):
            if isinstance(sc, dict):
                clean_sec = {"title": str(sc.get("title","")), "items": []}
                for it in (sc.get("items") or []):
                    if isinstance(it, dict):
                        clean_sec["items"].append({
                            "headline": str(it.get("headline","")),
                            "detail": str(it.get("detail","")),
                            "url": str(it.get("url",""))
                        })
                clean_cat["sections"].append(clean_sec)
        if not clean_cat["market_overview"] and clean_cat["name"] != "垂直领域":
            clean_cat["market_overview"] = "暂无详细概述。"
        clean_cats.append(clean_cat)
    brief["categories"] = clean_cats
    return brief

def force_urls(brief, raw_data=None):
    raw_map = {}
    if raw_data:
        for n in raw_data:
            t = (n.get("title") or "").strip()
            l = (n.get("link") or "").strip()
            if t and l:
                raw_map[t] = l
    if "categories" in brief and isinstance(brief["categories"], list):
        for cat in brief["categories"]:
            for sec in (cat.get("sections") or []):
                if not isinstance(sec, dict): continue
                for item in (sec.get("items") or []):
                    if not isinstance(item, dict): continue
                    if not item.get("url"):
                        title = str(item.get("headline", "气体探测"))
                        if title in raw_map:
                            item["url"] = raw_map[title]
                        else:
                            item["url"] = f"https://www.baidu.com/s?wd={urllib.parse.quote(title)}"
            for prod in (cat.get("products") or []):
                if not isinstance(prod, dict): continue
                for item in (prod.get("items") or []):
                    if not isinstance(item, dict): continue
                    if not item.get("url"):
                        text = str(item.get("text", "气体探测"))
                        if text in raw_map:
                            item["url"] = raw_map[text]
    return brief

def ask_deepseek_daily(raw_data):
    today_str = get_bj_time().date().isoformat()
    if not raw_data:
        raw_data = [{"title": "今日暂无最新动态。", "link": "", "snippet": ""}]
    prompt = f"""你是顶级行业分析师。根据下方真实新闻素材构建“今日研报”。
要求：
1. 严格分为四大类：“气体探测”、“火焰探测”、“垂直领域”、“气体及火焰传感器”。
2. 英文外媒新闻必须保留英文原貌，不要翻译，并保留原始 URL。
3. products 的 items 必须是 {{"text": "标题", "url": "原文链接"}} 对象数组，必须保留原始 link，不要用百度链接代替。
4. 在“气体及火焰传感器”类中重点提取 Citytech、Alphasense、Membrane、盛密科技、汉威科技。
5. “垂直领域”的 segments 必须包含：储能行业、数据中心、船舶行业、半导体行业。
6. 不要编造虚假数据。

输出纯 JSON：
{{
"date":"{today_str}",
"daily_summary": "一句话总结",
"categories": [
  {{"name": "气体探测", "market_overview": "...", "policies": [], "market_data": [], "products": []}},
  {{"name": "火焰探测", "market_overview": "...", "policies": [], "market_data": [], "products": []}},
  {{"name": "垂直领域", "segments": [
    {{"title": "储能行业", "icon": "🔋", "color": "green", "points": []}},
    {{"title": "数据中心", "icon": "🖥️", "color": "orange", "points": []}},
    {{"title": "船舶行业", "icon": "🚢", "color": "blue", "points": []}},
    {{"title": "半导体行业", "icon": "💻", "color": "purple", "points": []}}
  ]}},
  {{"name": "气体及火焰传感器", "market_overview": "...", "policies": [], "market_data": [], "products": []}}
]
}}"""
    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role":"system","content":prompt},
            {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:20000]}
        ],
        "temperature": 0.2
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body,
        headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = json.loads(r.read())["choices"][0]["message"]["content"]
        fallback = {"date": today_str, "daily_summary": "数据生成失败", "categories": []}
        return sanitize_brief(safe_json_loads(txt, fallback))
    except Exception as e:
        print("DeepSeek 日报调用失败:", e)
        return {"date": today_str, "daily_summary": "API 接口异常", "categories": []}

def ask_deepseek_weekly(today, current_news_raw):
    history_text = ""
    for i in range(1, 8):
        d = (get_bj_time().date() - datetime.timedelta(days=i)).isoformat()
        path = f"briefs/{d}.json"
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    hist_data = json.load(f)
                    for cat in (hist_data.get("categories") or []):
                        if cat.get("market_overview"):
                            history_text += f"- {cat.get('name')}概况: {cat.get('market_overview')}\n"
                        for prod in (cat.get("products") or []):
                            for item in (prod.get("items") or []):
                                if isinstance(item, dict):
                                    history_text += f"- {prod.get('brand')}: {item.get('text','')}\n"
                                else:
                                    history_text += f"- {prod.get('brand')}: {item}\n"
                        for seg in (cat.get("segments") or []):
                            for pt in (seg.get("points") or []):
                                history_text += f"- {seg.get('title')}: {pt}\n"
            except Exception:
                pass
    if len(history_text) < 500:
        for n in current_news_raw:
            history_text += f"- {n.get('title','')}: {n.get('snippet','')}\n"
    prompt = f"""你是首席战略官。根据最近一周素材复盘宏观趋势：
{history_text[:15000]}
输出严格JSON：
{{
"date": "本周要闻汇总",
"daily_summary": "一句话总结本周核心趋势",
"categories": [
  {{"name": "一、宏观趋势与政策风向", "sections": [
    {{"title": "核心政策与标准变化", "items": [{{"headline":"","detail":"","url":"","signal":"watch"}}]}},
    {{"title": "高潜领域掘金", "items": []}}
  ]}},
  {{"name": "二、大厂竞品攻防战", "sections": [
    {{"title": "核心大厂大动作", "items": []}},
    {{"title": "传感器巨头动态", "items": []}}
  ]}},
  {{"name": "三、技术演进与下周预测", "sections": [
    {{"title": "下周市场机遇预测", "items": []}}
  ]}}
]
}}"""
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}], "temperature": 0.4}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body,
        headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = json.loads(r.read())["choices"][0]["message"]["content"]
        fallback = {"date": "本周要闻汇总", "daily_summary": "数据生成失败", "categories": []}
        return sanitize_brief(safe_json_loads(txt, fallback))
    except Exception as e:
        print("DeepSeek 周报调用失败:", e)
        return {"date": "本周要闻汇总", "daily_summary": "API异常", "categories": []}

def extract_tenders(tender_raw_data):
    if not tender_raw_data:
        return []
    prompt = """提取真实的【招标、中标】公告。输出严格JSON数组：
[ {"date": "YYYY-MM-DD", "title": "项目名称", "detail": "采购需求", "url": "链接"} ]"""
    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role":"system","content":prompt},
            {"role":"user","content":json.dumps(tender_raw_data, ensure_ascii=False)[:15000]}
        ],
        "temperature": 0.2
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body,
        headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = json.loads(r.read())["choices"][0]["message"]["content"]
        txt = re.sub(r"^```(json)?", "", txt.strip())
        txt = re.sub(r"```$", "", txt).strip()
        res = json.loads(txt)
        if not isinstance(res, list):
            return []
        clean_res = []
        for item in res:
            if isinstance(item, dict):
                clean_res.append({
                    "date": str(item.get("date","")),
                    "title": str(item.get("title","")),
                    "detail": str(item.get("detail","")),
                    "url": str(item.get("url",""))
                })
        return clean_res
    except Exception:
        return []

def main():
    today = get_bj_time().date().isoformat()
    news_raw, tenders_raw = [], []
    
    print("1. 抓取国内新闻...")
    for q in CN_QUERIES:
        res = google_news_search(q, is_en=False)
        if not res:
            res = tianapi_search(q)
        news_raw += res
        time.sleep(1)
        
    print("2. 抓取海外英文新闻...")
    for q in EN_QUERIES:
        res = google_news_search(q, is_en=True)
        news_raw += res
        print(f" - 英文词 '{q}' 抓到 {len(res)} 条")
        time.sleep(1)
        
    print("3. 直连海外企业通稿 RSS...")
    for feed_url in GLOBAL_RSS_FEEDS:
        res = fetch_global_rss(feed_url)
        news_raw += res
        print(f" - RSS '{feed_url}' 命中 {len(res)} 条")
        time.sleep(1)
        
    print("4. 抓取公众号与招投标...")
    for q in WECHAT_QUERIES:
        news_raw += sogou_wechat_search(q)
        time.sleep(3)
    for q in TENDER_QUERIES:
        tenders_raw += tender_baidu_search(q)
        time.sleep(2)
    
    news_raw = dedup_news(news_raw)
    print(f"去重后共 {len(news_raw)} 条原始素材")
    
    os.makedirs("briefs", exist_ok=True)
    
    print("5. 生成今日研报...")
    daily_brief = ask_deepseek_daily(news_raw)
    daily_brief = force_urls(daily_brief, news_raw)
    daily_brief["date"] = today
    with open(f"briefs/{today}.json", "w", encoding="utf-8") as f:
        json.dump(daily_brief, f, ensure_ascii=False, indent=2)
        
    print("6. 生成本周战略复盘...")
    weekly_brief = ask_deepseek_weekly(today, news_raw)
    weekly_brief = force_urls(weekly_brief, news_raw)
    with open("briefs/weekly.json", "w", encoding="utf-8") as f:
        json.dump(weekly_brief, f, ensure_ascii=False, indent=2)
        
    print("7. 整理招投标（防清空）...")
    new_tenders = extract_tenders(tenders_raw)
    existing_tenders = []
    if os.path.exists("briefs/tenders.json"):
        try:
            with open("briefs/tenders.json", "r", encoding="utf-8") as f:
                existing_tenders = json.load(f)
        except Exception:
            pass
    all_tenders_dict = {t["title"]: t for t in existing_tenders if isinstance(t, dict) and "title" in t}
    for t in new_tenders:
        if isinstance(t, dict) and "title" in t:
            all_tenders_dict[t["title"]] = t
    valid_tenders = list(all_tenders_dict.values())
    for t in valid_tenders:
        if not t.get("date") or not isinstance(t.get("date"), str):
            t["date"] = today
    valid_tenders.sort(key=lambda x: x.get("date", ""), reverse=True)
    if len(valid_tenders) == 0 and len(existing_tenders) > 0:
        valid_tenders = existing_tenders
    for t in valid_tenders:
        if not t.get("url"):
            t["url"] = f"https://www.baidu.com/s?wd={urllib.parse.quote(str(t.get('title','招投标')))}"
    with open("briefs/tenders.json", "w", encoding="utf-8") as f:
        json.dump(valid_tenders[:30], f, ensure_ascii=False, indent=2)
        
    # 【修复】补回日期索引 index.json 更新
    idx_path = "briefs/index.json"
    dates = []
    if os.path.exists(idx_path):
        try:
            with open(idx_path, "r", encoding="utf-8") as f:
                dates = json.load(f)
        except Exception:
            dates = []
    if today not in dates:
        dates.append(today)
    dates = sorted(set(dates), reverse=True)
    with open(idx_path, "w", encoding="utf-8") as f:
        json.dump(dates, f, ensure_ascii=False)
        
    print("任务完成！")

if __name__ == "__main__":
    main()
