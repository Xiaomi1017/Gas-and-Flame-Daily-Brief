import os, json, re, datetime, time
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

# 增加了更多维度的搜索词，确保原料充足
CORE_COMPANIES = [
    "霍尼韦尔 气体检测", "汉威科技 气体传感器", "特安 气体探测器", 
    "理研 RIKEN 气体检测", "梅思安 MSA 气体检测", "德尔格 Dräger 气体检测",
    "科尔康 Crowcon 储能", "可感可知 Kesensor", "Teledyne 气体检测",
    "英思科 气体检测", "新宇宙 气体检测", "聚光科技 气体监测",
    "翼捷 气体探测器", "盟莆安 气体检测", "气体探测 政策 标准", 
    "火焰探测 新品 认证", "气体传感器 MEMS", "储能 消防 气体探测"
]

TARGET_ACCOUNTS = [
    "安全知行合一", "汉威科技集团股份有限公司", "化工365", 
    "慧感泄漏监测", "理研计器RKKC", "气体传感研习社", 
    "中关村储能产业技术联盟", "中国国际消防展", "仪表圈", "北海造船"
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
            for item in root.findall('.//item')[:8]: # 多抓取几条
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

# ================= 核心：让 AI 放开手脚，聚合真实新闻 =================
def generate_brief(raw_data):
    if not raw_data:
        raw_data = [{"title": "今日全网暂无相关新闻动态。", "link": "", "snippet": ""}]

    prompt = """你是顶级的行业咨询分析师。你的任务是从下方提供的新闻素材中提取信息并构建研报。
**要求：数据必须来源于下方的真实新闻。如果新闻中提到了市场规模、政策号，请提取填入；如果没有提及具体的数字或标准，请根据抓到的行业新闻“总结一段深度的市场趋势”，不要把整个模块留空。产品动态只要新闻里提到了公司名和新品，就必须列出来！**

请严格分为四大类：“气体探测”、“火焰探测”、“垂直领域”、“气体及火焰传感器”。

JSON结构要求如下：
{
"date":"YYYY-MM-DD",
"daily_summary": "用一句话总结今日新闻素材里最核心的洞察",
"categories": [
  {
    "name": "气体探测",
    "market_overview": "根据新闻素材，总结一段关于气体探测市场的现状与趋势（100字左右）",
    "policies": [
      {"standard": "标准号或政策名", "status": "实施状态或时间", "content": "核心内容"}
    ],
    "market_data": [
      {"value": "数字或百分比", "label": "代表什么指标", "trend": "up"}
    ],
    "products": [
      {
        "brand": "品牌名", "region": "国内或国外", 
        "items": ["该品牌的具体产品动态"]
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
        "points": ["提取新闻中关于储能气体探测的要点"]
      },
      {
        "title": "数据中心", "icon": "🖥️", "color": "orange",
        "points": ["提取新闻中关于数据中心消防的要点"]
      },
      {
        "title": "船舶行业", "icon": "🚢", "color": "blue",
        "points": ["提取新闻中关于船舶气体检测的要点"]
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
如果素材中某一部分（如 policies 或 market_data）确实没有任何数据和标准号，请保留为空数组 [] 即可，但必须保证 products 和 market_overview 有内容。
输出严格JSON格式，不要输出多余文字。"""

    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:20000]}], "temperature": 0.3}).encode()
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
    today = datetime.date.today().isoformat()
    news_raw = []
    
    print("1. 抓取真实新闻与公众号...")
    for q in CORE_COMPANIES:
        res = google_news_search(q)
        if not res: res = tianapi_search(q)
        news_raw += res
        time.sleep(1)
        
    for q in WECHAT_QUERIES:
        res = sogou_wechat_search(q)
        news_raw += res
        time.sleep(3)
        
    print(f"2. 抓到 {len(news_raw)} 条新闻，抓取招投标...")
    tenders_raw = []
    for q in TENDER_QUERIES:
        res = tender_baidu_search(q)
        tenders_raw += res
        time.sleep(2)
    
    os.makedirs("briefs", exist_ok=True)

    print("3. AI 聚合生成内容...")
    brief = generate_brief(news_raw)
    brief["date"] = today
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(brief, f, ensure_ascii=False, indent=2)

    with open("briefs/weekly.json","w",encoding="utf-8") as f:
        json.dump(brief, f, ensure_ascii=False, indent=2)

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
