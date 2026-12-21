import json, sqlite3, sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

test = "--test" in sys.argv
db = sqlite3.connect(":memory:" if test else Path.home()/".slackinmycom.sqlite")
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

def search(q):
    return db.execute("SELECT * FROM archive WHERE instr(lower(channel || ' ' || author || ' ' || sent || ' ' || body),lower(?)) ORDER BY sent DESC",(q,)).fetchall()

root = tk.Tk()
root.title("SlackInMyCom   ·   로컬 보관함")
root.geometry("820x600")
bar = tk.Frame(root,bg="#352044",padx=16,pady=12)
bar.pack(fill="x")
tk.Label(bar,text="SlackInMyCom",font=("Segoe UI",16,"bold"),fg="white",bg="#352044").pack(side="left")
query = tk.StringVar()
tk.Label(root,text="채널, 작성자, 날짜 또는 본문 검색").pack(anchor="w",padx=18,pady=6)
tk.Entry(root,textvariable=query,font=("",12)).pack(fill="x",padx=18)
view = scrolledtext.ScrolledText(root,wrap="word",padx=14,pady=10,font=("",11))
view.pack(fill="both",expand=True,padx=18,pady=14)
view.tag_config("meta",foreground="#006856",spacing1=10)
view.tag_config("url",foreground="#53688b")
def refresh(*args):
    rows = search(query.get().strip())
    view.config(state="normal")
    view.delete("1.0","end")
    view.insert("end",f"{len(rows)}건" if rows or query.get() else "보관할 메시지가 담긴 JSON 파일을 가져오세요.")
    for url,channel,author,sent,body in rows:
        view.insert("end",f"\n#{channel}   {author}   {sent}\n","meta")
        view.insert("end",body+"\n")
        view.insert("end",url+"\n","url")
    view.config(state="disabled")

def load():
    name = filedialog.askopenfilename(filetypes=[("JSON","*.json")])
    if not name:
        return
    try:
        count = ingest(Path(name).read_text(encoding="utf-8-sig"))
    except (ValueError,OSError,sqlite3.Error):
        messagebox.showerror("가져오기 실패","파일과 필수 항목을 확인하세요. 변경 사항은 저장되지 않았습니다.")
        return
    query.set("")
    messagebox.showinfo("가져오기 완료",f"{count}건 처리 · 같은 원문 주소는 갱신했습니다.")

tk.Button(bar,text="JSON 가져오기",command=load).pack(side="right")
query.trace_add("write",refresh)
refresh()
if test:
    sample = dict(url="https://example.org/1",channel="공지",author="예시",sent="2026-12-21",body="발표")
    ingest(json.dumps([sample]))
    sample["body"]="발표 수정"
    ingest(json.dumps([sample]))
    assert len(search("")) == len(search("수정")) == 1
    try:
        ingest(json.dumps([dict(sample,url="https://example.org/2"),{}]))
    except ValueError:
        assert len(search("")) == 1
    else:
        raise AssertionError
    query.set("발표")
    assert "발표 수정" in view.get("1.0","end")
    root.destroy()
    print("PASS")
else:
    root.mainloop()
db.close()
