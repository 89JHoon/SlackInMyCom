import subprocess
import json, sqlite3, sys, re, webbrowser
import os
from datetime import date
from pathlib import Path

core_test = "--test-core" in sys.argv
test = core_test or "--test" in sys.argv
demo = "--demo" in sys.argv


def database_path(home, platform, local_app_data=None):
    legacy = home / ".slackinmycom.sqlite"
    if legacy.is_file():
        return legacy
    if platform == "win32":
        base = Path(local_app_data) if local_app_data else home / "AppData" / "Local"
        if not base.is_absolute():
            base = home / "AppData" / "Local"
    elif platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        base = home / ".local" / "share"
    return base / "SlackInMyCom" / "archive.sqlite"


if test or demo:
    db = sqlite3.connect(":memory:")
else:
    path = database_path(Path.home(), sys.platform, os.environ.get("LOCALAPPDATA"))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
db.execute("CREATE TABLE IF NOT EXISTS archive(url TEXT PRIMARY KEY, channel TEXT, author TEXT, sent TEXT, body TEXT)")
def ingest(raw):
    items = json.loads(raw)
    if not isinstance(items,list):
        raise ValueError
    rows = []
    for item in items:
        if not isinstance(item,dict):
            raise ValueError
        row = tuple(item.get(k) for k in ("url","channel","author","sent","body"))
        if not all(isinstance(s,str) and s.strip() for s in row) or not row[0].startswith("https://"):
            raise ValueError
        rows.append(row)
    with db:
        db.executemany("INSERT OR REPLACE INTO archive VALUES(?,?,?,?,?)",rows)
    return len(rows)


def search(q="", channel="", start="", end=""):
    for value in (start, end):
        if value and date.fromisoformat(value).isoformat() != value:
            raise ValueError
    if start and end and start > end:
        raise ValueError
    return db.execute("""SELECT * FROM archive
        WHERE (?='' OR channel=?) AND substr(sent,1,10) BETWEEN ? AND ?
        AND instr(lower(channel || ' ' || author || ' ' || sent || ' ' || body),lower(?))
        ORDER BY sent DESC, url""", (channel, channel, start, end or "9999-12-31", q)).fetchall()

def permalink(url):
    return bool(re.fullmatch(r"https://[a-z0-9-]+\.slack\.com/archives/[A-Z0-9]+/p[0-9]+(?:\?[^\s]*)?", url))

if demo or test:
    samples = [
        dict(url=f"https://example.org/{i}",channel=c,author=a,sent=f"2026-12-{d}T10:30:00+09:00",body=b)
        for i,(c,a,d,b) in enumerate([
            ("공지","민지",18,"금요일 오후 3시에 프로젝트 발표가 있어요."),
            ("개발","준호",19,"한글 검색 테스트를 마쳤어요."),
            ("개발","수진",20,"발표 자료에 검색 화면을 넣을게요.")])]
    ingest(json.dumps(samples))

if core_test:
    assert len(search()) == 3
    assert search("검색", "개발", "2026-12-20", "2026-12-20")[0][2] == "수진"
    changed = dict(samples[0], body="수정")
    ingest(json.dumps([changed]))
    assert len(search()) == 3 and len(search("수정")) == 1
    for action in (lambda: ingest(json.dumps([samples[0], {}])),
                   lambda: search(start="2026-12-21", end="2026-12-20"),
                   lambda: search(start="2026-02-30")):
        try:
            action()
        except ValueError:
            pass
        else:
            raise AssertionError("Expected invalid input to fail")
    assert len(search("수정")) == 1
    assert permalink("https://team.slack.com/archives/C12/p123")
    assert not permalink("https://team.slack.com.example.org/archives/C12/p123")
    db.close()
    print("PASS core")
    sys.exit(0)

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

root = tk.Tk()
root.title("SlackInMyCom  ·  " + ("샘플 모드" if demo else "로컬 보관함"))
root.geometry("1040x680")
root.minsize(820,520)
bar = tk.Frame(root,bg="#332342",padx=18,pady=14)
bar.pack(fill="x")
tk.Label(bar,text="SlackInMyCom",font=("Segoe UI",16,"bold"),bg="#332342",fg="white").pack(side="left")
tk.Label(bar,text="연습용 · 종료 시 사라짐" if demo else "내 보관함",bg="#332342",fg="#dfcdeb").pack(side="left",padx=16)
guide = tk.Frame(root,bg="#e7f4ef",padx=14,pady=10)
guide.pack(fill="x")
hint = "채널에서 개발을 선택하고 검색창에 발표를 입력해 보세요. 연습을 마치면 이 창을 닫으세요." if demo else "① 요청문 복사   →   ② Slack이 연결된 GPT에 붙여넣고 채널과 기간 입력   →   ③ 받은 파일 가져오기"
tk.Label(guide,text=hint,bg="#e7f4ef",fg="#154638",anchor="w").pack(fill="x")
filters = ttk.Frame(root,padding=14)
filters.pack(fill="x")
channel,query,start,end,status = [tk.StringVar() for _ in range(5)]
all_label = "전체 채널"
channels = ttk.Combobox(filters,textvariable=channel,state="readonly",width=17)
for col,(label,widget) in enumerate([
    ("채널",channels),("작성자 · 본문 검색",ttk.Entry(filters,textvariable=query)),
    ("시작일 YYYY-MM-DD",ttk.Entry(filters,textvariable=start,width=17)),
    ("종료일 YYYY-MM-DD",ttk.Entry(filters,textvariable=end,width=17))]):
    ttk.Label(filters,text=label).grid(row=0,column=col,sticky="w",padx=4,pady=4)
    widget.grid(row=1,column=col,sticky="ew",padx=4)
filters.columnconfigure(1,weight=1)
ttk.Label(root,textvariable=status,padding=(18,3)).pack(anchor="w")
panel = ttk.Panedwindow(root,orient="vertical")
panel.pack(fill="both",expand=True,padx=18,pady=10)
top = ttk.Frame(panel)
panel.add(top,weight=3)
table = ttk.Treeview(top,columns=("date","channel","author","body"),show="headings",selectmode="browse",height=10)
for key,title,width in zip(table["columns"],["보낸 시각","채널","작성자","메시지"],[150,125,110,440]):
    table.heading(key,text=title,anchor="w")
    table.column(key,width=width,stretch=key=="body")
scroll = ttk.Scrollbar(top,command=table.yview)
table.configure(yscrollcommand=scroll.set)
scroll.pack(side="right",fill="y")
table.pack(fill="both",expand=True)
bottom = ttk.Frame(panel)
panel.add(bottom,weight=2)
detail = scrolledtext.ScrolledText(bottom,wrap="word",height=6,font=("",11),padx=12,pady=12)
detail.pack(fill="both",expand=True)
rows = []

def selected():
    ids = table.selection()
    return rows[int(ids[0])] if ids else None

def show(event=None):
    row = selected()
    detail.config(state="normal")
    detail.delete("1.0","end")
    if row:
        url,c,a,s,b = row
        detail.insert("end",f"#{c}   ·   {a}   ·   {s}\n\n{b}\n\n{url}")
    detail.config(state="disabled")
    link.config(state="normal" if row and permalink(row[0]) else "disabled")

def open_link():
    row = selected()
    if row and permalink(row[0]):
        webbrowser.open(row[0])

link = ttk.Button(bottom,text="Slack에서 원문 열기",command=open_link)
link.pack(anchor="e",pady=6)
table.bind("<<TreeviewSelect>>",show)

def refresh(*args):
    table.delete(*table.get_children())
    rows.clear()
    try:
        rows.extend(search(query.get().strip(),"" if channel.get()==all_label else channel.get(),
                           start.get().strip(),end.get().strip()))
    except ValueError:
        status.set("날짜 형식과 시작일·종료일 순서를 확인하세요.")
    else:
        status.set(f"메시지 {len(rows):,}건" if rows else "표시할 메시지가 없습니다. 필터를 초기화하거나 샘플로 연습해 보세요.")
    for i,(_,c,a,s,b) in enumerate(rows):
        table.insert("","end",iid=str(i),values=(s[:16].replace("T"," "),c,a," ".join(b.split())[:150]))
    if rows:
        table.selection_set("0")
    show()

def reset():
    channels["values"]=[all_label]+[r[0] for r in db.execute("SELECT DISTINCT channel FROM archive ORDER BY channel")]
    for var in (query,start,end):
        if var.get():
            var.set("")
    channel.set(all_label)

def load():
    name = filedialog.askopenfilename(filetypes=[("JSON","*.json")])
    if not name:
        return
    try:
        count = ingest(Path(name).read_text(encoding="utf-8-sig"))
    except (ValueError,OSError,sqlite3.Error):
        messagebox.showerror("가져오기 실패","JSON 형식과 필수 항목을 확인하세요.")
        return
    reset()
    status.set(f"{count}건 처리 · 같은 주소는 갱신 · 총 {len(rows)}건")

ttk.Button(filters,text="초기화",command=reset).grid(row=1,column=4,padx=4)
def practice():
    args = [sys.executable]
    if not getattr(sys, "frozen", False):
        args.append(__file__)
    subprocess.Popen(args + ["--demo"])

def copy_request():
    root.clipboard_clear()
    root.clipboard_append(
        "Slack에서 [채널명]의 [시작일]부터 [종료일]까지 내가 열람 가능한 메시지를 찾아줘. "
        "대상이나 기간이 비어 있으면 먼저 물어봐. 보관이 허용된 범위에서 UTF-8 JSON 배열 파일로 제공해 줘. "
        "각 항목은 url(실제 Slack 원문 고유 링크), channel(채널명), author(작성자), "
        "sent(한국 시각 YYYY-MM-DDTHH:MM:SS+09:00), body(본문) 다섯 개의 비어 있지 않은 문자열로 구성해 줘. "
        "누락되거나 잘린 내용은 추측하지 말고 파일 밖에서 수집 범위와 누락 사항을 알려줘.")
    status.set("복사했습니다. GPT에 붙여넣고 대괄호 안을 채워 주세요.")

if not demo:
    ttk.Button(bar,text="파일 가져오기",command=load).pack(side="right",padx=4)
    ttk.Button(bar,text="요청문 복사",command=copy_request).pack(side="right",padx=4)
    ttk.Button(bar,text="샘플로 연습",command=practice).pack(side="right",padx=4)
for var in (channel,query,start,end):
    var.trace_add("write",refresh)
reset()
if test:
    ingest(json.dumps(samples))
    assert len(search())==3
    channel.set("개발")
    query.set("검색")
    start.set("2026-12-20")
    end.set("2026-12-20")
    assert len(rows)==1 and "수진" in detail.get("1.0","end")
    end.set("2026-12-19")
    assert not rows
    reset()
    assert len(rows)==3
    assert permalink("https://team.slack.com/archives/C12/p123")
    assert not permalink("https://team.slack.com.example.org/archives/C12/p123")
    try:
        ingest(json.dumps([dict(samples[0],body="수정"),{}]))
    except ValueError:
        assert not search("수정")
    else:
        raise AssertionError
    root.update_idletasks()
    root.destroy()
    print("PASS")
else:
    root.mainloop()
db.close()
