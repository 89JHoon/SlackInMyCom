import tkinter as tk
import sqlite3, sys
from pathlib import Path

test = "--test" in sys.argv
db = sqlite3.connect(":memory:" if test else Path.home()/".slackinmycom-demo.sqlite")
db.execute("CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, channel TEXT, author TEXT, body TEXT)")
def seed():
    with db:
        db.executemany("INSERT OR IGNORE INTO messages VALUES(?,?,?,?)", [
            (1,"공지","민지","금요일 오후 3시에 프로젝트 발표가 있어요."),
            (2,"개발","준호","한글 검색 테스트를 마쳤어요."),
            (3,"개발","수진","발표 자료에 검색 화면을 넣을게요.")])
def search(q):
    return db.execute("SELECT channel,author,body FROM messages WHERE instr(channel || ' ' || author || ' ' || body,?) ORDER BY id",(q,)).fetchall()
seed()
root = tk.Tk()
root.title("SlackInMyCom  ·  오프라인 데모")
root.geometry("680x420")
root.configure(bg="#f4f6fa")
def label(parent,value,size,color,bg="white"):
    tk.Label(parent,text=value,font=("Malgun Gothic",size),fg=color,bg=bg,anchor="w").pack(fill="x",padx=22,pady=5)
label(root,"SlackInMyCom    /    샘플 메시지",15,"white","#352044")
query = tk.StringVar()
entry = tk.Entry(root,textvariable=query,font=("Malgun Gothic",13))
entry.pack(fill="x",padx=22,pady=10)
entry.focus_set()
panel = tk.Frame(root,bg="white")
panel.pack(fill="both",expand=True,padx=22,pady=5)
def refresh(*args):
    for child in panel.winfo_children():
        child.destroy()
    rows = search(query.get().strip())
    label(panel,f"채널 · 작성자 · 본문 검색     {len(rows)}건",10,"#50586a")
    for channel,author,body in rows:
        label(panel,f"#{channel}    {author}",10,"#007567")
        label(panel,body,11,"#202034")
query.trace_add("write",refresh)
refresh()
if test:
    seed()
    assert len(search("")) == 3 and len(search("민지")) == 1
    query.set("검색")
    root.update_idletasks()
    assert len(panel.winfo_children()) == 5
    root.destroy()
    print("PASS")
else:
    root.mainloop()
db.close()
