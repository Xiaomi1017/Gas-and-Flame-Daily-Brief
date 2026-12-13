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

# ================= 核心升级：生成4大板块的高级数据结构 =================
def generate_brief(raw_data):
    if not raw_data:
        raw_data = [{"title": "今日暂无最新动态，请基于行业常识生成深度研报。", "link": "", "snippet": ""}]

    prompt = """你是顶级的行业咨询分析师。请根据提供的近期新闻素材，输出极其专业、包含丰富细节的 JSON 数据。
必须严格分为四大类：“气体探测”、“火焰探测”、“垂直领域”、“气体及火焰传感器”。
其中“垂直领域”仅输出 segments；其余三大类必须包含：market_overview（市场概况）、policies（政策标准表格）、market_data（市场数据卡片）、products（产品更新动态）。

JSON结构要求如下：
{
"date":"YYYY-MM-DD",
"daily_summary": "一句话总结今日核心洞察",
"categories": [
  {
    "name": "气体探测",
    "market_overview": "一段200字左右的市场概况（包含规模、增速、下游拓展等）",
    "policies": [
      {"standard": "GB 15322.1-2026", "status": "2027.8.1实施", "content": "工业商用点型，新增盐雾/腐蚀"}
    ],
    "market_data": [
      {"value": "152.8亿", "label": "2026中国市场规模", "trend": "up"},
      {"value": "+12.3%", "label": "同比增长", "trend": "up"}
    ],
    "products": [
      {
        "brand": "汉威科技", "region": "国内", 
        "items": ["国内首款自校准型激光家用可燃气体探测器", "五合一E410/E410P适配IMO新规"]
      },
      {
        "brand": "MSA 梅思安", "region": "国外", 
        "items": ["Ultima X5000, TruCal技术", "天鹰4XR四合一"]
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
        "points": ["GB/T 46261—2025：2026.9.1强制执行", "储能舱可燃气体：早期CO/CO2/烯烃，中后期H2/CH4"]
      },
      {
        "title": "数据中心", "icon": "🖥️", "color": "orange",
        "points": ["UPS铅酸电池过充析氢，需催化燃烧式H2检测仪", "极早期烟气探测+气体灭火+火焰探测"]
      }
    ]
  },
  {
    "name": "气体及火焰传感器",
    "market_overview": "传感器市场概况...",
    "policies": [],
    "market_data": [],
    "products": []
  }
]
}
规则：
1. 必须包含这四大类。如果某类新闻少，请根据你的行业知识库补全有洞察力的内容。
2. policies 的 status 必须简洁（如：已发布、2026.9.1实施）。market_data 提供3-4个核心数据。
3. 产品动态中，必须准确区分国内厂商（region填"国内"）和国外厂商（region填"国外"）。
4. 尽量保留原文链接，如果不确定链接，留空即可。"""

    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:15000]}], "temperature": 0.3}).encode()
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
    
    print("1. 抓取新闻与公众号...")
    for q in CORE_COMPANIES:
        res = google_news_search(q)
        if not res: res = tianapi_search(q)
        news_raw += res
        time.sleep(1)
        
    for q in WECHAT_QUERIES[:10]: # 控制数量防封号，可以自行增加
        res = sogou_wechat_search(q)
        news_raw += res
        time.sleep(3)
        
    print("2. 抓取招投标...")
    tenders_raw = []
    for q in TENDER_QUERIES:
        res = tender_baidu_search(q)
        tenders_raw += res
        time.sleep(2)
    
    os.makedirs("briefs", exist_ok=True)

    print("3. AI 正在生成高级研报结构...")
    brief = generate_brief(news_raw)
    brief["date"] = today
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(brief, f, ensure_ascii=False, indent=2)

    # 周报暂略，用当天的顶替，防止崩溃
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
