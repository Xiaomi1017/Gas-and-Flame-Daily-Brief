import os, json, re, datetime, time
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

# 【核心升级】新增了专属的“标讯搜索池”，使用 site: 语法强行定向到官网
TENDER_QUERIES = [
    "气体探测器 采购 site:ccgp.gov.cn", 
    "气体检测 中标 site:ccgp.gov.cn",
    "火焰探测器 招标 采购 site:ccgp.gov.cn",
    "气体探测 招标 site:chinabidding.com.cn",
    "气体报警 设备采购 site:chinabidding.com.cn",
    "储能 消防 气体探测 采购",
    "半导体 特气 气体监测 招标"
]

# 日常新闻搜索池
NEWS_QUERIES = [
    "气体探测器 市场 趋势", "可燃气体探测器 政策 标准", "气体传感器 新品 发布",
    "霍尼韦尔 气体检测", "梅思安 气体检测", "德尔格 气体检测", 
    "Teledyne 气体检测", "英思科 气体检测", "新宇宙 气体检测", "理研 气体检测", 
    "科尔康 气体检测", "特安 气体探测器", "格林通 气体探测器",
    "汉威 气体传感器", "聚光科技 气体监测", "翼捷 气体探测器", 
    "盟莆安 气体检测", "船舶 气体检测"
]

# 1. Google News RSS 抓取 (支持高级语法)
def google_news_search(q):
    # 如果带 site: 语法，去掉 when:7d，因为标讯可能是一个月前发的
    time_param = "" if "site:" in q else " when:7d"
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q + time_param)}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            xml_data = r.read()
            root = ET.fromstring(xml_data)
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

def ask_deepseek(raw_data, is_weekly):
    if not raw_data:
        raw_data = [{"title": "系统提示：今日无新动态，请基于行业常识生成趋势洞察。", "link": "", "snippet": ""}]

    if is_weekly:
        prompt = """你是资深行业分析师。提炼“近一周核心要闻”。输出严格JSON：
{
"date": "本周要闻汇总", "daily_summary": "一句话总结本周核心", 
"categories": [
  {"name": "一、气体探测", "sections": [{"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"watch"}]}, {"title": "2. 各厂家最新产品动态", "items": []}, {"title": "3. 高增长垂直领域", "items": []}]}, 
  {"name": "二、火焰探测", "sections": [{"title": "1. 市场趋势与政策标准", "items": []}, {"title": "2. 各厂家最新产品动态", "items": []}]}, 
  {"name": "三、气体及火焰传感器", "sections": [{"title": "1. 新技术与市场洞察", "items": []}, {"title": "2. 各厂家最新产品动态", "items": []}]}
]
}
规则：url若无真实链接留空""。"""
    else:
        prompt = """你是资深行业分析师。根据新闻输出严格JSON：
{
"date":"YYYY-MM-DD", "daily_summary": "一句话总结核心动向",
"categories": [
  {"name": "一、气体探测", "sections": [{"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"new"}]}, {"title": "2. 新技术与市场洞察", "items": []}, {"title": "3. 各厂家最新产品动态", "items": []}, {"title": "4. 高增长垂直领域", "items": []}]},
  {"name": "二、火焰探测", "sections": [{"title": "1. 市场趋势与政策标准", "items": []}, {"title": "2. 各厂家最新产品动态", "items": []}]},
  {"name": "三、气体及火焰传感器", "sections": [{"title": "1. 新技术与市场洞察", "items": []}, {"title": "2. 各厂家最新产品动态", "items": []}]}
],
"no_major_change": false
}
规则：真实新闻提取link，若为洞察生成则留空""。"""
    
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

# 招投标专属提取引擎
def extract_tenders(tender_raw_data):
    if not tender_raw_data:
        print("未抓取到招投标专属线索，跳过提取。")
        return []

    prompt = """你是B2B销售与招投标情报专家。请从提供的定向招投标新闻中，提取所有真实的【招标、中标、采购公告】。
要求：
- 必须是真实的公告，不要自己编造。
- 标题即为公告名称。
- detail 说明采购单位、核心需求。
- 必须提取 news 里的 link 填入 url。
输出严格JSON数组，不要输出其他内容：
[
  {"date": "YYYY-MM-DD", "title": "项目名称", "detail": "详细背景与需求", "url": "原文链接"}
]"""
    
    body = json.dumps({"model": "deepseek-chat", "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(tender_raw_data, ensure_ascii=False)[:15000]}], "temperature": 0.2}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = json.loads(r.read())["choices"][0]["message"]["content"]
        txt = re.sub(r"^```(json)?","",txt.strip())
        txt = re.sub(r"```$","",txt).strip()
        return json.loads(txt)
    except Exception as e:
        print("招投标AI提取失败", e)
        return []

def main():
    today = datetime.date.today().isoformat()
    
    # ============ 1. 抓取日常新闻 ============
    print("开始抓取日常新闻...")
    news_raw = []
    for q in NEWS_QUERIES:
        res = google_news_search(q)
        if not res: res = tianapi_search(q)
        news_raw += res
        time.sleep(1)
        
    # ============ 2. 抓取真实招投标公告 ============
    print("开始强制定向抓取招投标公告...")
    tenders_raw = []
    for q in TENDER_QUERIES:
        res = google_news_search(q)
        if not res: res = tianapi_search(q)
        tenders_raw += res
        print(f" - 标讯词 '{q}' 抓取到 {len(res)} 条")
        time.sleep(1)
    
    os.makedirs("briefs", exist_ok=True)

    # 生成日报与周报
    daily_brief = ask_deepseek(news_raw, is_weekly=False)
    daily_brief = force_urls(daily_brief)
    daily_brief["date"] = today
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(daily_brief, f, ensure_ascii=False, indent=2)

    weekly_brief = ask_deepseek(news_raw, is_weekly=True)
    weekly_brief = force_urls(weekly_brief)
    with open("briefs/weekly.json","w",encoding="utf-8") as f:
        json.dump(weekly_brief, f, ensure_ascii=False, indent=2)
        
    # 提取并保存真实的招投标
    print("AI 正在从公告中提取招投标项目...")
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
            t["date"] = today # 强制标记为今天抓到的
            all_tenders_dict[t["title"]] = t
            
    # 过滤3个月，按日期倒序
    three_months_ago = (datetime.date.today() - datetime.timedelta(days=90)).isoformat()
    valid_tenders = [t for t in all_tenders_dict.values() if t.get("date", today) >= three_months_ago]
    valid_tenders.sort(key=lambda x: x.get("date", ""), reverse=True)
    valid_tenders = valid_tenders[:30] # 最多存30条

    with open(tenders_path, "w", encoding="utf-8") as f:
        json.dump(valid_tenders, f, ensure_ascii=False, indent=2)

    idx_path = "briefs/index.json"
    dates = []
    if os.path.exists(idx_path):
        with open(idx_path, "r") as f: dates = json.load(f)
    if today not in dates: dates.append(today)
    dates = sorted(set(dates), reverse=True)
    with open(idx_path,"w") as f: json.dump(dates, f, ensure_ascii=False)
    print("任务完成！")

if __name__ == "__main__":
    main()
