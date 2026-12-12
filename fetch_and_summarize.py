import os, json, re, datetime, time
import urllib.request, urllib.parse

TIANAPI_KEY = os.environ.get("TIANAPI_KEY","")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY","")

# 增加了招投标相关搜索词
QUERIES = [
    "气体探测器 招标 中标 2026", "气体检测 采购 招标 2026", "火焰探测器 招标 中标 2026",
    "气体传感器 火焰探测器 市场 新品 2026", "气体探测器 市场 趋势 2026", 
    "可燃气体探测器 标准 政策 新国标 2026", "Honeywell 霍尼韦尔 气体检测 2026", 
    "MSA 梅思安 气体检测 2026", "德尔格 Dräger 气体检测 2026", "Teledyne 气体检测 2026",
    "英思科 Detcon 气体检测 2026", "New Cosmos 新宇宙 气体检测 2026", "RIKEN 理研 气体检测 2026", 
    "Crowcon 科尔康 气体检测 2026", "深圳特安 气体探测器 2026", "无锡格林通 气体探测器 2026",
    "汉威科技 气体传感器 2026", "聚光科技 谱育科技 气体监测 2026", "上海翼捷 气体探测器 2026", 
    "上海盟莆安 气体检测 2026", "船舶 海运 气体检测 政策 2026", "数据中心 消防 气体探测 2026", 
    "储能 电池 热失控 气体传感器 2026", "半导体 特气 气体检测 泄漏监测 2026"
]

def tianapi_search(q):
    url = "https://apis.tianapi.com/generalnews/index?" + urllib.parse.urlencode({
        "key": TIANAPI_KEY, "word": q, "num": 5
    })
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            data = json.loads(r.read())
            if data.get("code") != 200: return []
            return [{"title": n.get("title",""), "link": n.get("url",""), "snippet": n.get("description","")} for n in data.get("result", {}).get("list", [])]
    except Exception:
        return []

def ask_deepseek(raw_data, is_weekly):
    if is_weekly:
        prompt = """你是资深行业分析师。请根据新闻提炼“近一周核心要闻”。
输出严格JSON：
{
"date": "本周要闻汇总",
"daily_summary": "一句话总结本周核心",
"categories": [
  {"name": "一、气体探测", "sections": [
    {"title": "1. 市场趋势与政策标准", "items": []}, {"title": "2. 各厂家最新产品动态", "items": []}, {"title": "3. 高增长垂直领域", "items": []}
  ]},
  {"name": "二、火焰探测", "sections": []},
  {"name": "三、气体及火焰传感器", "sections": []}
]
}
规则：无内容的留空[]。"""
    else:
        prompt = """你是资深行业分析师。请根据新闻输出严格JSON：
{
"date":"YYYY-MM-DD",
"daily_summary": "用一句话总结今日最核心的行业动向",
"categories": [
  {"name": "一、气体探测", "sections": [
    {"title": "1. 市场趋势与政策标准", "items": [{"headline":"","detail":"","url":"","signal":"new|watch"}]}, 
    {"title": "2. 新技术与市场洞察", "items": []}, 
    {"title": "3. 各厂家最新产品动态", "items": []}, 
    {"title": "4. 高增长垂直领域", "items": []}
  ]},
  {"name": "二、火焰探测", "sections": []},
  {"name": "三、气体及火焰传感器", "sections": []}
]
}
规则：严格归类，无内容留空[]。"""
    
    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:15000]}],
        "temperature": 0.2
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
        data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
    txt = re.sub(r"^```(json)?","",txt.strip())
    txt = re.sub(r"```$","",txt).strip()
    return json.loads(txt)

# 专门提取招投标数据的函数
def extract_tenders(raw_data):
    prompt = """你是招投标情报专家。请从提供的新闻列表中，**仅提取与气体探测、火焰探测、气体传感器相关的招标或中标公告**。
输出严格JSON数组，不要输出其他内容：
[
  {"date": "YYYY-MM-DD", "title": "项目名称/公告标题", "detail": "招标/中标单位、金额等核心信息", "url": "原文链接"}
]
注意：如果没有相关招投标信息，直接输出空数组 []。"""
    
    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [{"role":"system","content":prompt}, {"role":"user","content":json.dumps(raw_data, ensure_ascii=False)[:15000]}],
        "temperature": 0.1
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
        data=body, headers={"Authorization":"Bearer "+DEEPSEEK_KEY, "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = json.loads(r.read())["choices"][0]["message"]["content"]
        txt = re.sub(r"^```(json)?","",txt.strip())
        txt = re.sub(r"```$","",txt).strip()
        return json.loads(txt)
    except:
        return []

def main():
    today = datetime.date.today().isoformat()
    raw = []
    for q in QUERIES:
        raw += tianapi_search(q)
        time.sleep(1)
    
    os.makedirs("briefs", exist_ok=True)

    # 1. 生成当日简报
    daily_brief = ask_deepseek(raw, is_weekly=False)
    daily_brief["date"] = today
    with open(f"briefs/{today}.json","w",encoding="utf-8") as f:
        json.dump(daily_brief, f, ensure_ascii=False, indent=2)

    # 2. 生成一周汇总
    weekly_brief = ask_deepseek(raw, is_weekly=True)
    with open("briefs/weekly.json","w",encoding="utf-8") as f:
        json.dump(weekly_brief, f, ensure_ascii=False, indent=2)
        
    # 3. 提取并合并招投标信息
    print("正在提取招投标信息...")
    new_tenders = extract_tenders(raw)
    
    existing_tenders = []
    tenders_path = "briefs/tenders.json"
    if os.path.exists(tenders_path):
        try:
            with open(tenders_path, "r", encoding="utf-8") as f:
                existing_tenders = json.load(f)
        except:
            pass
            
    # 合并去重（以标题为唯一标识）
    all_tenders_dict = {t["title"]: t for t in existing_tenders if isinstance(t, dict) and "title" in t}
    for t in new_tenders:
        if isinstance(t, dict) and "title" in t:
            all_tenders_dict[t["title"]] = t
            
    # 过滤3个月内的数据，并按日期倒序排列（最新在前）
    three_months_ago = (datetime.date.today() - datetime.timedelta(days=90)).isoformat()
    valid_tenders = [t for t in all_tenders_dict.values() if t.get("date", today) >= three_months_ago]
    valid_tenders.sort(key=lambda x: x.get("date", ""), reverse=True)
    
    with open(tenders_path, "w", encoding="utf-8") as f:
        json.dump(valid_tenders, f, ensure_ascii=False, indent=2)

    # 4. 更新日期索引
    idx_path = "briefs/index.json"
    dates = []
    if os.path.exists(idx_path):
        with open(idx_path, "r") as f: dates = json.load(f)
    if today not in dates: dates.append(today)
    dates = sorted(set(dates), reverse=True)
    with open(idx_path,"w") as f: json.dump(dates, f, ensure_ascii=False)

if __name__ == "__main__":
    main()
