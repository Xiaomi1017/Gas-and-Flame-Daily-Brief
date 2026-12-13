import os, json, re, datetime, time
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

CORE_COMPANIES = [
    "霍尼韦尔 气体检测", "汉威科技 气体传感器", "特安 气体探测器", 
    "理研 RIKEN 气体检测", "梅思安 MSA 气体检测", "德尔格 Dräger 气体检测",
    "科尔康 Crowcon 储能", "可感可知 Kesensor", "Teledyne 气体检测",
    "英思科 气体检测", "新宇宙 气体检测", "聚光科技 气体监测",
    "翼捷 气体探测器", "盟莆安 气体检测"
]

TARGET_ACCOUNTS = [
    "安全知行合一", "北京理研仪器技术开发有限公司", "材料化学动态", 
    "DetectorConsult", "电仪打工人", "EHS法规", 
    "汉威科技集团股份有限公司", "化工365", "慧感泄漏监测", 
    "理研计器RKKC", "氯碱产业网", "宁波柯力传感科技股份有限公司", 
    "气体传感研习社", "盛密科技", "生态环境部", 
    "英特赛菲安全防护", "中关村储能产业技术联盟", "中国大气环保网", 
    "中国国际环保展CIEPEC", "中国国际消防展", "中国认证认可", 
    "光伏储能网", "仪表圈", "北海造船", "cippe振威国际石油展"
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
                if any(kw in clean_title for kw in ['招标', '中标', '采购', '成交']):
                    items.append({"title": clean_title, "link": link, "snippet": ""})
            return items
    except Exception: return []

# ================= 核心：强制真实抓取的 AI 指令 =================
def generate_brief(raw_data):
    if not raw_data:
        raw_data = [{"title": "今日全网暂无相关新闻动态。", "link": "", "snippet": ""}]

    # 注意：这里的 Prompt 已经删除了所有像 GB 15322 这样的具体示例，强迫 AI 自己去新闻里找
    prompt = """你是顶级的行业咨询分析师。你的任务是从我提供的今天抓取的真实新闻素材中，提取信息并构建一份研报。
**严禁使用你自己的记忆凭空捏造数据！所有的表格、数据卡片、产品动态，必须 100% 来源于下方提供的新闻素材。如果素材中没有提到具体数据，请写“暂无最新数据”，绝对不许编造！**

请严格分为四大类：“气体探测”、“火焰探测”、“垂直领域”、“气体及火焰传感器”。
其中“垂直领域”仅输出 segments；其余三大类必须包含：market_overview（市场概况）、policies（政策标准表格）、market_data（市场数据卡片）、products（产品更新动态）。

JSON结构要求如下：
{
"date":"YYYY-MM-DD",
"daily_summary": "用一句话总结今日新闻素材里最核心的洞察",
"categories": [
  {
    "name": "气体探测",
    "market_overview": "从素材中提取一段关于气体探测市场的现状描述，如果没有就写暂无",
    "policies": [
      {"standard": "从素材里找出的标准号，没有就写暂无", "status": "实施时间或状态", "content": "核心内容"}
    ],
    "market_data": [
      {"value": "从素材里找出的数字", "label": "代表什么指标", "trend": "up"}
    ],
    "products": [
      {
        "brand": "从素材里找出的公司名", "region": "国内或国外", 
        "items": ["从素材里找出的该公司的具体产品动态"]
      }
    ]
  },
  {
    "name": "火焰探测",
    "market_overview": "...",
    "policies": [],
    "market_data": [],
    "products": []
  },
  {
    "name": "垂直领域",
    "segments": [
      {
        "title": "储能行业", "icon": "🔋", "color": "green",
        "points": ["从素材里找出的储能行业动态"]
      },
      {
        "title": "数据中心", "icon": "🖥️", "color": "orange",
        "points": ["从素材里找出的数据中心动态"]
      },
      {
        "title": "船舶行业", "icon": "🚢", "color": "blue",
        "points": ["从素材里找出的船舶行业动态"]
      }
    ]
  },
  {
    "name": "气体及火焰传感器",
    "market_overview": "...",
    "policies": [],
    "market_data": [],
    "products": []
  }
]
}
请按此结构输出严格JSON，不要输出其他多余的文字。"""

    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:20000]}], "temperature": 0.2}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
    txt = re.sub(r"^```(json)?","",txt.strip())
    txt = re.sub(r"```$","",txt.strip())
    return json.loads(txt)

def extract_tenders(tender_raw_data):
    if not tender_raw_data: return []
    prompt = """你是招投标情报专家。提取真实的【招标、中标、采购公告】。输出严格JSON数组：[ {"date": "YYYY-MM-DD", "title": "项目名称", "detail": "采购需求", "url": "链接"} ]"""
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
    today = datetime.date.today().isoformat()
    news_raw = []
    
    print("1. 正在从全网（Google、百度、微信）抓取真实新闻...")
    for q in CORE_COMPANIES:
        res = google_news_search(q)
        if not res: res = tianapi_search(q)
        news_raw += res
        time.sleep(1)
        
    for q in WECHAT_QUERIES[:15]: # 公众号抓取
        res = sogou_wechat_search(q)
        news_raw += res
        time.sleep(3)
        
    print(f"2. 共抓到 {len(news_raw)} 条真实新闻，正在抓取招投标...")
    tenders_raw = []
    for q in TENDER_QUERIES:
        res = tender_baidu_search(q)
        tenders_raw += res
        time.sleep(2)
    
    os.makedirs("briefs", exist_ok=True)

    print("3. AI 正在严格根据抓取到的真实内容生成研报...")
    brief = generate_brief(news_raw)
    brief["date"] = today
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(brief, f, ensure_ascii=False, indent=2)

    with open("briefs/weekly.json","w",encoding="utf-8") as f:
        json.dump(brief, f, ensure_ascii=False, indent=2)

    print("4. 整理招投标数据...")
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
