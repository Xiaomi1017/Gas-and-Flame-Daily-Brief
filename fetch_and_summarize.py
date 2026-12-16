import os, json, re, datetime, time
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

def log(msg):
    print(msg, flush=True)

def get_bj_time():
    utc_now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    return utc_now + datetime.timedelta(hours=8)

CN_QUERIES = [
    "气体探测器 招标", "气体检测 中标", "火焰探测器 招标", "储能 气体探测 招标", "半导体 特气 监测",
    "汉威科技 气体传感器", "特安 气体探测器", "聚光科技 气体监测", "翼捷 气体探测器", "盟莆安 气体检测",
    "气体探测 政策 标准", "气体传感器 MEMS"
]

EN_QUERIES = [
    "Honeywell gas detection",
    "MSA Safety gas detector",
    "Draeger gas detection",
    "Teledyne gas detection",
    "Crowcon gas detector",
    "Alphasense gas sensor",
    "Membrane gas sensor",
    "flame detector new product"
]

GLOBAL_RSS_FEEDS = [
    "https://www.gasworld.com/rss/",
    "https://feed.businesswire.com/rss/home/?rss=G22"
]

TARGET_ACCOUNTS = [
    "安全知行合一", "汉威科技集团股份有限公司", "化工365",
    "慧感泄漏监测", "理研计器RKKC", "气体传感研习社",
    "盛密科技", "中关村储能产业技术联盟", "中国国际消防展"
]

TENDER_QUERIES = [
    "气体探测器 招标 OR 中标",
    "可燃气体报警器 采购 OR 中标",
    "火焰探测器 招标 OR 中标",
    "气体检测仪 采购 OR 中标",
    "储能 气体探测 采购",
    "半导体 特气 监测 招标"
]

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
            for item in root.findall('.//item')[:6]:
                title = item.find('title').text if item.find('title') is not None else ""
                link = item.find('link').text if item.find('link') is not None else ""
                desc = item.find('description').text if item.find('description') is not None else ""
                if desc:
                    desc = re.sub('<[^<]+>', '', desc)[:200]
                if title and link:
                    items.append({"title": title, "link": link, "snippet": desc})
            return items
    except Exception as e:
        log(f"Google抓取失败 {q}: {e}")
        return []

def fetch_rss(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            root = ET.fromstring(r.read())
            items = []
            for item in root.findall('.//item')[:10]:
                title = item.find('title').text if item.find('title') is not None else ""
                link = item.find('link').text if item.find('link') is not None else ""
                desc = item.find('description').text if item.find('description') is not None else ""
                if desc:
                    desc = re.sub('<[^<]+>', '', desc)[:200]
                text = (title + " " + desc).lower()
                if any(k in text for k in ['gas', 'sensor', 'detector', 'flame', 'fire', 'safety']):
                    if title and link:
                        items.append({"title": title, "link": link, "snippet": desc})
            return items
    except Exception as e:
        log(f"RSS失败 {url}: {e}")
        return []

def tianapi_search(q):
    url = "https://apis.tianapi.com/generalnews/index?" + urllib.parse.urlencode({"key": TIANAPI_KEY, "word": q, "num": 5})
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            data = json.loads(r.read())
            if data.get("code") != 200:
                return []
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
                if link.startswith('/'):
                    link = "https://weixin.sogou.com" + link
                if link and clean_title:
                    items.append({"title": clean_title, "link": link, "snippet": "微信公众号文章"})
            return items
    except Exception:
        return []

def dedup(items):
    seen, out = set(), []
    for it in items:
        t = (it.get("title") or "").strip().lower()
        if not t or t in seen:
            continue
        seen.add(t)
        out.append(it)
    return out

def call_deepseek(prompt, user_content, timeout=90):
    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": user_content}
        ],
        "temperature": 0.2
    }).encode()
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions",
        data=body,
        headers={"Authorization": "Bearer " + DEEPSEEK_KEY, "Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
    txt = re.sub(r"^```(json)?", "", txt.strip())
    txt = re.sub(r"```$", "", txt).strip()
    return json.loads(txt)

def generate_daily(raw_data):
    today_str = get_bj_time().date().isoformat()
    prompt = f"""你是行业分析师。根据新闻素材输出纯JSON，日期 {today_str}。
结构必须为：
{{
"date":"{today_str}",
"daily_summary":"一句话总结",
"categories":[
  {{
    "name":"气体探测",
    "market_overview":"市场趋势简述",
    "policies":[{{"standard":"标准号","status":"状态","content":"内容"}}],
    "market_data":[{{"value":"数值","label":"指标"}}],
    "products":[{{"brand":"品牌","region":"国内或国外","items":[{{"text":"标题","url":"链接"}}]}}]
  }},
  {{
    "name":"火焰探测",
    "market_overview":"...",
    "policies":[],
    "market_data":[],
    "products":[]
  }},
  {{
    "name":"垂直领域",
    "segments":[
      {{"title":"储能行业","icon":"🔋","color":"green","points":["要点"]}},
      {{"title":"数据中心","icon":"🖥️","color":"orange","points":["要点"]}},
      {{"title":"船舶行业","icon":"🚢","color":"blue","points":["要点"]}},
      {{"title":"半导体行业","icon":"💻","color":"purple","points":["要点"]}}
    ]
  }},
  {{
    "name":"气体及火焰传感器",
    "market_overview":"...",
    "policies":[],
    "market_data":[],
    "products":[{{"brand":"Citytech/Alphasense/Membrane/盛密科技/汉威","region":"国外或国内","items":[{{"text":"标题","url":"链接"}}]}}]
  }}
]
}}
规则：英文新闻保留英文，url必须使用素材原始链接；没有数据的数组就返回 []，不要编造品牌名。"""
    return call_deepseek(prompt, json.dumps(raw_data, ensure_ascii=False)[:15000])

def generate_weekly(raw_data):
    prompt = """你是首席战略官。根据最近一周素材复盘，输出纯JSON：
{
"date":"本周要闻汇总",
"daily_summary":"一句话总结本周趋势",
"categories":[
  {"name":"一、宏观趋势与政策风向","sections":[
    {"title":"核心政策与标准变化","items":[{"headline":"标题","detail":"详情","url":"链接"}]},
    {"title":"高潜领域掘金","items":[]}
  ]},
  {"name":"二、大厂竞品攻防战","sections":[
    {"title":"核心大厂大动作","items":[]},
    {"title":"传感器巨头动态","items":[]}
  ]},
  {"name":"三、技术演进与下周预测","sections":[
    {"title":"下周市场机遇预测","items":[]}
  ]}
]
}
没有内容就返回 []，不要编造。"""
    return call_deepseek(prompt, json.dumps(raw_data, ensure_ascii=False)[:15000])

def generate_tenders(raw_data):
    if not raw_data:
        return []
    prompt = """从招投标素材提取真实公告，输出JSON数组：
[{"date":"YYYY-MM-DD","title":"项目名称","detail":"采购需求","url":"链接"}]
没有就输出 []。"""
    try:
        res = call_deepseek(prompt, json.dumps(raw_data, ensure_ascii=False)[:12000])
        return res if isinstance(res, list) else []
    except Exception as e:
        log(f"招投标AI失败: {e}")
        return []

def main():
    today = get_bj_time().date().isoformat()
    log(f"=== 开始运行，北京时间日期: {today} ===")

    news_raw = []
    log("1. 国内Google新闻...")
    for q in CN_QUERIES:
        res = google_news_search(q, False)
        if not res:
            res = tianapi_search(q)
        log(f"  {q} -> {len(res)}")
        news_raw += res
        time.sleep(0.8)

    log("2. 海外英文Google新闻...")
    for q in EN_QUERIES:
        res = google_news_search(q, True)
        log(f"  {q} -> {len(res)}")
        news_raw += res
        time.sleep(0.8)

    log("3. 海外RSS...")
    for url in GLOBAL_RSS_FEEDS:
        res = fetch_rss(url)
        log(f"  {url} -> {len(res)}")
        news_raw += res
        time.sleep(0.8)

    log("4. 公众号...")
    for acc in TARGET_ACCOUNTS:
        res = sogou_wechat_search(f"{acc} 气体 传感器 安全")
        news_raw += res
        time.sleep(1.5)

    log("5. 招投标（Google News）...")
    tenders_raw = []
    for q in TENDER_QUERIES:
        url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q + ' when:90d')}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                root = ET.fromstring(r.read())
                for item in root.findall('.//item')[:5]:
                    title = item.find('title').text if item.find('title') is not None else ""
                    link = item.find('link').text if item.find('link') is not None else ""
                    desc = item.find('description').text if item.find('description') is not None else ""
                    if desc:
                        desc = re.sub('<[^<]+>', '', desc)[:200]
                    if any(k in title for k in ['招标', '中标', '采购', '成交']) and link:
                        tenders_raw.append({"title": title, "link": link, "snippet": desc})
        except Exception as e:
            log(f"  招投标抓取失败 {q}: {e}")
        time.sleep(1)

    news_raw = dedup(news_raw)
    tenders_raw = dedup(tenders_raw)
    log(f"去重后：新闻 {len(news_raw)} 条，招投标 {len(tenders_raw)} 条")

    os.makedirs("briefs", exist_ok=True)

    # 日报
    try:
        log("6. DeepSeek生成日报...")
        daily = generate_daily(news_raw)
    except Exception as e:
        log(f"日报AI失败: {e}")
        daily = {"date": today, "daily_summary": f"AI生成失败: {e}", "categories": []}
    daily["date"] = today
    with open(f"briefs/{today}.json", "w", encoding="utf-8") as f:
        json.dump(daily, f, ensure_ascii=False, indent=2)
    log(f"已写入 briefs/{today}.json")

    # 周报
    try:
        log("7. DeepSeek生成周报...")
        weekly = generate_weekly(news_raw)
    except Exception as e:
        log(f"周报AI失败: {e}")
        weekly = {"date": "本周要闻汇总", "daily_summary": f"AI生成失败: {e}", "categories": []}
    with open("briefs/weekly.json", "w", encoding="utf-8") as f:
        json.dump(weekly, f, ensure_ascii=False, indent=2)

    # 招投标
    log("8. 提取招投标...")
    new_tenders = generate_tenders(tenders_raw)
    old_tenders = []
    if os.path.exists("briefs/tenders.json"):
        try:
            with open("briefs/tenders.json", "r", encoding="utf-8") as f:
                old_tenders = json.load(f)
        except Exception:
            old_tenders = []
    fake_kw = ["某12英寸", "某市燃气集团", "某大型云服务商", "中石化某炼化分公司"]
    old_tenders = [t for t in old_tenders if isinstance(t, dict) and not any(k in str(t.get("title","")) for k in fake_kw)]
    merged = {t["title"]: t for t in old_tenders if t.get("title")}
    for t in new_tenders:
        if isinstance(t, dict) and t.get("title"):
            if not t.get("date"):
                t["date"] = today
            merged[t["title"]] = t
    valid_tenders = sorted(merged.values(), key=lambda x: x.get("date",""), reverse=True)[:30]
    with open("briefs/tenders.json", "w", encoding="utf-8") as f:
        json.dump(valid_tenders, f, ensure_ascii=False, indent=2)
    log(f"招投标共 {len(valid_tenders)} 条")

    # 日期索引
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

    log("=== 全部完成 ===")

if __name__ == "__main__":
    main()
