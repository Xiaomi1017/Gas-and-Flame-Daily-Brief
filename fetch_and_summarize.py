import os, json, re, datetime, time
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

# =====================================================================
# 🌟 模块一：核心大厂动态
# =====================================================================
CORE_COMPANIES = [
    "霍尼韦尔 气体检测", "汉威科技 气体传感器", "特安 气体探测器", 
    "理研 RIKEN 气体检测", "梅思安 MSA 气体检测", "德尔格 Dräger 气体检测",
    "科尔康 Crowcon 储能", "可感可知 Kesensor", "Teledyne 气体检测",
    "英思科 气体检测", "新宇宙 气体检测", "聚光科技 气体监测",
    "翼捷 气体探测器", "盟莆安 气体检测"
]

# =====================================================================
# 🌟 模块二：你的专属公众号名单
# =====================================================================
TARGET_ACCOUNTS = [
    "安全知行合一", "北京理研仪器技术开发有限公司", "材料化学动态", "C4", 
    "DetectorConsult", "电仪打工人", "EHS法规", "富岗绿色讲堂", 
    "汉威科技集团股份有限公司", "化工365", "慧感泄漏监测", "霍尼韦尔招聘", 
    "理研计器RKKC", "氯碱产业网", "宁波柯力传感科技股份有限公司", 
    "气体传感研习社", "上海博贝化工有限公司", "盛密科技", "生态环境部", 
    "夏普中国", "英特赛菲安全防护", "中关村储能产业技术联盟", "中国大气环保网", 
    "中国国际环保展CIEPEC", "中国国际消防展", "中国认证认可", "Cisile科仪展", 
    "光伏储能网", "仪表圈", "北海造船", "cippe振威国际石油展", "广东环保产业"
]

WECHAT_QUERIES = [f"{account} 气体 传感器 安全" for account in TARGET_ACCOUNTS]

# =====================================================================
# 🌟 模块三：招投标监控
# =====================================================================
TENDER_QUERIES = [
    "气体探测器 招标", "气体检测 中标", "可燃气体报警器 采购", 
    "火焰探测器 招标", "储能 气体探测 招标", 
    "汉威 气体检测 中标", "特安 气体探测器 中标", "翼捷 气体探测 中标"
]

def google_news_search(q):
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q + ' when:1d')}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans" # 只抓过去1天的最新新闻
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

def sogou_wechat_search(q):
    url = f"https://weixin.sogou.com/weixin?type=2&query={urllib.parse.quote(q)}"
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9'
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            html = r.read().decode('utf-8', errors='ignore')
            pattern = re.compile(r'<h3>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>\s*</h3>', re.S)
            matches = pattern.findall(html)
            items = []
            for link, title in matches[:2]: 
                clean_title = re.sub(r'<[^>]+>', '', title).strip()
                if link.startswith('/'):
                    link = "https://weixin.sogou.com" + link
                items.append({"title": clean_title, "link": link, "snippet": "微信公众号精选"})
            return items
    except Exception:
        return []

def tender_baidu_search(q):
    search_kw = f"{q} site:ccgp.gov.cn OR site:chinabidding.com OR site:chinabiding.cn"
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
                if any(kw in clean_title for kw in ['招标', '中标', '采购', '成交', '候选人', '结果公告']):
                    items.append({"title": clean_title, "link": link, "snippet": ""})
            return items
    except Exception:
        return []

# ================= 核心逻辑：日报生成 =================
def ask_deepseek_daily(raw_data):
    if not raw_data:
        raw_data = [{"title": "今日暂无最新动态，请基于行业常识生成洞察。", "link": "", "snippet": ""}]

    prompt = """你是资深行业分析师。根据新闻输出严格JSON：
{"date":"YYYY-MM-DD", "daily_summary": "一句话总结今日核心动向", "categories": [{"name": "一、气体探测", "sections": [{"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}, {"title": "2. 新技术与市场洞察", "items": []}, {"title": "3. 各厂家最新产品动态", "items": []}, {"title": "4. 高增长垂直领域", "items": []}]}, {"name": "二、火焰探测", "sections": []}, {"name": "三、气体及火焰传感器", "sections": []}]}
规则：
1. 这是今日即时新闻提炼，重点看今天发生的事情。
2. 厂家动态中，必须特别关注霍尼韦尔、汉威、特安、理研、科尔康、可感可知。"""
    
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:15000]}], "temperature": 0.3}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
    txt = re.sub(r"^```(json)?","",txt.strip())
    txt = re.sub(r"```$","",txt.strip())
    return json.loads(txt)

# ================= 核心逻辑：周报生成（基于历史库） =================
def ask_deepseek_weekly(today, current_news_raw):
    # 尝试读取过去7天的历史文件，拼成一周的素材
    history_text = ""
    for i in range(1, 8):
        d = (datetime.date.today() - datetime.timedelta(days=i)).isoformat()
        path = f"briefs/{d}.json"
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    hist_data = json.load(f)
                    for cat in hist_data.get("categories", []):
                        for sec in cat.get("sections", []):
                            for item in sec.get("items", []):
                                history_text += f"- {item.get('headline','')}: {item.get('detail','')}\n"
            except: pass
    
    # 如果历史记录太少（比如系统刚建），就把当天的抓取数据也用上
    if len(history_text) < 500:
        for n in current_news_raw:
            history_text += f"- {n.get('title','')}: {n.get('snippet','')}\n"

    prompt = f"""你是顶级的行业战略顾问。这是最近一周行业发生的关键事件素材：
{history_text[:15000]}

请提炼一份**高层次、宏观视角的周报**。不要简单罗列新闻，要总结规律和趋势！
输出严格JSON：
{{
"date": "本周要闻汇总", 
"daily_summary": "一句话总结本周的核心趋势与竞争格局",
"categories": [
  {{
    "name": "一、宏观趋势与政策风向", 
    "sections": [
      {{"title": "本周核心政策与标准变化", "items": [{{"headline":"","detail":"","url":"","signal":"watch"}}]}}, 
      {{"title": "高潜垂直领域掘金 (储能/半导体/化工)", "items": []}}
    ]
  }}, 
  {{
    "name": "二、大厂竞品攻防战", 
    "sections": [
      {{"title": "霍尼韦尔/汉威/特安等核心大厂大动作", "items": []}}, 
      {{"title": "公众号动态与新品发布盘点", "items": []}}
    ]
  }}, 
  {{
    "name": "三、技术演进与下周预测", 
    "sections": [
      {{"title": "传感器与探测技术演进", "items": []}},
      {{"title": "下周市场风险与机遇预测", "items": []}}
    ]
  }}
]
}}
规则：
1. 视角必须宏大，体现出“复盘”的感觉，而不是新闻复述。
2. 凡是有 url 的，尽量保留 url。如果没有，留空即可。"""
    
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}], "temperature": 0.4}).encode()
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
        prompt = """你是顶级的B2B销售总监。根据行业新闻，推断并生成 3 条极具商业价值的“潜在招投标商机”。输出严格JSON数组：[ {"date": "YYYY-MM-DD", "title": "商机名称", "detail": "推演背景与需求", "url": ""} ]"""
    else:
        prompt = """你是招投标情报专家。请从网页抓取结果中提取真实的【招标、中标、采购公告】。输出严格JSON数组：[ {"date": "YYYY-MM-DD", "title": "项目名称", "detail": "采购单位及需求", "url": "原文链接"} ]"""
    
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
    
    print("1. 开始抓取今日核心大厂全网新闻...")
    for q in CORE_COMPANIES:
        res = google_news_search(q)
        if not res: res = tianapi_search(q)
        news_raw += res
        time.sleep(1)
        
    print(f"2. 开始定向抓取 {len(TARGET_ACCOUNTS)} 个公众号的最新文章...")
    for q in WECHAT_QUERIES:
        res = sogou_wechat_search(q)
        news_raw += res
        if len(res) > 0:
            print(f" - 成功抓取公众号: '{q.split(' ')[0]}'")
        time.sleep(3.5) 
        
    tenders_raw = []
    print("3. 开始通过百度直搜招投标线索...")
    for q in TENDER_QUERIES:
        res = tender_baidu_search(q)
        tenders_raw += res
        time.sleep(2)
    
    os.makedirs("briefs", exist_ok=True)

    # 【核心改动】生成日报和周报
    print("4. 正在生成【今日实时日报】...")
    daily_brief = ask_deepseek_daily(news_raw)
    daily_brief = force_urls(daily_brief)
    daily_brief["date"] = today
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(daily_brief, f, ensure_ascii=False, indent=2)

    print("5. 正在翻阅历史档案，生成【本周宏观战略复盘】...")
    weekly_brief = ask_deepseek_weekly(today, news_raw)
    weekly_brief = force_urls(weekly_brief)
    with open("briefs/weekly.json","w",encoding="utf-8") as f:
        json.dump(weekly_brief, f, ensure_ascii=False, indent=2)
        
    # 提取招投标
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
