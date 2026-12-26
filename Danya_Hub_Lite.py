from __future__ import annotations

import ast
import json
import math
import operator
import sqlite3
import threading
import time
import urllib.request
import urllib.error
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "danya_hub_lite.db"
ICON_PATH = APP_DIR / "icon.ico"
KNOWLEDGE_BASE = "https://raw.githubusercontent.com/KubikRubik1311/Danya-Knowledge/main"
BG = "#0b0e16"
PANEL = "#151b28"
PANEL2 = "#1c2637"
ACCENT = "#f4c96b"
TEXT = "#f3f5f8"
MUTED = "#9aa7ba"

class Store:
    def __init__(self):
        self.lock = threading.RLock()
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS knowledge(term TEXT PRIMARY KEY, definition TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'local');
                CREATE TABLE IF NOT EXISTS memories(id INTEGER PRIMARY KEY AUTOINCREMENT, topic TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS todos(id INTEGER PRIMARY KEY AUTOINCREMENT, task TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            ''')
            db.commit()

    def connect(self):
        db = sqlite3.connect(DB_PATH, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def add_memory(self, topic, content):
        with self.lock, self.connect() as db:
            db.execute("INSERT INTO memories(topic,content,created_at) VALUES(?,?,?)", (topic, content, time.strftime('%Y-%m-%d %H:%M')))
            db.commit()

    def memories(self):
        with self.connect() as db:
            return db.execute("SELECT id,topic,content,created_at FROM memories ORDER BY id DESC").fetchall()

    def add_todo(self, task):
        with self.connect() as db:
            db.execute("INSERT INTO todos(task) VALUES(?)", (task,)); db.commit()

    def todos(self):
        with self.connect() as db:
            return db.execute("SELECT id,task,done FROM todos ORDER BY done,id DESC").fetchall()

    def toggle_todo(self, todo_id, done):
        with self.connect() as db:
            db.execute("UPDATE todos SET done=? WHERE id=?", (int(done), todo_id)); db.commit()

    def delete_todo(self, todo_id):
        with self.connect() as db:
            db.execute("DELETE FROM todos WHERE id=?", (todo_id,)); db.commit()

    def search_knowledge(self, query):
        q = query.casefold().strip()
        if not q: return None
        with self.connect() as db:
            rows = db.execute("SELECT term,definition FROM knowledge").fetchall()
        for row in rows:
            if row['term'].casefold().strip() == q:
                return row['term'], row['definition']
        for row in rows:
            term = row['term'].casefold()
            if len(term) >= 4 and (term in q or q in term):
                return row['term'], row['definition']
        qwords = {w for w in q.split() if len(w) > 3}
        best, score = None, 0
        for row in rows:
            words = set((row['term'] + ' ' + row['definition']).casefold().split())
            current = len(qwords & words)
            if current > score:
                best, score = row, current
        if best and score >= 2:
            return best['term'], best['definition']
        return None

    def sync_knowledge(self):
        def get_json(name):
            req = urllib.request.Request(f"{KNOWLEDGE_BASE}/{name}", headers={"User-Agent":"Danya-Hub-Lite/1.0"})
            with urllib.request.urlopen(req, timeout=8) as response:
                return json.loads(response.read().decode('utf-8'))
        version_data = get_json('version.json')
        version = str(version_data.get('version', '')).strip()
        with self.connect() as db:
            old = db.execute("SELECT value FROM meta WHERE key='knowledge_version'").fetchone()
            if old and old['value'] == version:
                return f"База знаний уже актуальна: v{version}."
        manifest = get_json('manifest.json')
        entries = {}
        for rel in manifest.get('files', []):
            safe = str(rel).lstrip('/')
            req = urllib.request.Request(f"{KNOWLEDGE_BASE}/{safe}", headers={"User-Agent":"Danya-Hub-Lite/1.0"})
            with urllib.request.urlopen(req, timeout=12) as response:
                body = response.read().decode('utf-8-sig')
            for line in body.splitlines():
                line = line.strip()
                if not line or line.startswith('#') or ' - ' not in line: continue
                term, definition = line.split(' - ', 1)
                if term.strip() and definition.strip():
                    entries[term.strip()] = (definition.strip(), safe)
        if not entries:
            return "Синхронизация не выполнена: репозиторий не вернул понятия."
        with self.lock, self.connect() as db:
            db.execute("DELETE FROM knowledge WHERE source != 'local'")
            db.executemany("INSERT OR REPLACE INTO knowledge(term,definition,source) VALUES(?,?,?)", [(k,v[0],v[1]) for k,v in entries.items()])
            db.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('knowledge_version',?)", (version,))
            db.commit()
        return f"База знаний обновлена: {len(entries)} понятий, версия {version}."

    def knowledge_count(self):
        with self.connect() as db:
            return db.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0]


def safe_calculate(source):
    allowed = {ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul, ast.Div:operator.truediv,
               ast.FloorDiv:operator.floordiv, ast.Mod:operator.mod, ast.Pow:operator.pow,
               ast.USub:operator.neg, ast.UAdd:operator.pos}
    tree = ast.parse(source, mode='eval')
    def visit(node):
        if isinstance(node, ast.Expression): return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int,float): return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in allowed:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 8: raise ValueError('Слишком большая степень')
            result = allowed[type(node.op)](left,right)
            if not math.isfinite(result) or abs(result) > 10**100: raise ValueError('Слишком большой результат')
            return result
        if isinstance(node, ast.UnaryOp) and type(node.op) in allowed: return allowed[type(node.op)](visit(node.operand))
        raise ValueError('Допустимы только числа и арифметические операции')
    return visit(tree)

class DanyaHubLite(tk.Tk):
    def __init__(self):
        super().__init__()
        self.store = Store()
        self.title('Danya Hub Lite')
        self.geometry('880x650')
        self.minsize(720, 540)
        self.configure(bg=BG)
        if ICON_PATH.exists():
            try: self.iconbitmap(str(ICON_PATH))
            except Exception: pass
        self._style()
        self._build()
        self.refresh_status()
        self.after(500, self._start_sync)

    def _style(self):
        style = ttk.Style(self); style.theme_use('clam')
        style.configure('Treeview', background=PANEL, foreground=TEXT, fieldbackground=PANEL, rowheight=30, borderwidth=0)
        style.configure('Treeview.Heading', background=PANEL2, foreground=ACCENT, relief='flat')
        style.map('Treeview', background=[('selected','#34445e')])

    def _build(self):
        header = tk.Frame(self,bg=BG); header.pack(fill='x',padx=24,pady=(20,12))
        tk.Label(header,text='DANYA HUB',bg=BG,fg=ACCENT,font=('Segoe UI',24,'bold')).pack(side='left')
        tk.Label(header,text='LITE',bg=BG,fg=MUTED,font=('Segoe UI',11,'bold')).pack(side='left',padx=10,pady=(10,0))
        self.status = tk.Label(header,text='Запуск…',bg=BG,fg=MUTED,font=('Segoe UI',9)); self.status.pack(side='right',pady=12)
        body=tk.Frame(self,bg=BG); body.pack(fill='both',expand=True,padx=20,pady=8)
        nav=tk.Frame(body,bg=PANEL,width=190); nav.pack(side='left',fill='y',padx=(0,14)); nav.pack_propagate(False)
        tk.Label(nav,text='РАЗДЕЛЫ',bg=PANEL,fg=MUTED,font=('Segoe UI',9,'bold')).pack(anchor='w',padx=15,pady=(18,10))
        for label, fn in [('Danya GPT',self.show_chat),('Задачи',self.show_todos),('Личная память',self.show_memory),('Калькулятор',self.show_calc),('База знаний',self.show_knowledge)]:
            tk.Button(nav,text=label,command=fn,bg=PANEL2,fg=TEXT,activebackground='#34445e',activeforeground=TEXT,relief='flat',anchor='w',font=('Segoe UI',10,'bold'),padx=12,pady=10).pack(fill='x',padx=10,pady=4)
        tk.Button(nav,text='Синхронизировать знания',command=self.sync_now,bg='#5b4824',fg='#fff1c9',activebackground='#80632d',relief='flat',font=('Segoe UI',9,'bold'),wraplength=150,pady=9).pack(fill='x',padx=10,pady=(18,4))
        self.content=tk.Frame(body,bg=PANEL); self.content.pack(side='left',fill='both',expand=True)
        self.show_chat()
        footer=tk.Frame(self,bg=BG); footer.pack(fill='x',padx=24,pady=(0,12))
        tk.Label(footer,text='Офлайн-режим доступен • Общая база знаний обновляется отдельно',bg=BG,fg=MUTED,font=('Segoe UI',8)).pack(side='left')
        tk.Label(footer,text='Danya Hub Lite 1.0',bg=BG,fg=MUTED,font=('Segoe UI',8)).pack(side='right')

    def clear_content(self):
        for w in self.content.winfo_children(): w.destroy()
    def section_title(self,title,subtitle=''):
        tk.Label(self.content,text=title,bg=PANEL,fg=TEXT,font=('Segoe UI',19,'bold')).pack(anchor='w',padx=22,pady=(20,2))
        if subtitle: tk.Label(self.content,text=subtitle,bg=PANEL,fg=MUTED,font=('Segoe UI',9)).pack(anchor='w',padx=22,pady=(0,12))
    def _chat_add(self, who, msg):
        self.chat_text.configure(state='normal'); self.chat_text.insert('end',f"{who}: {msg}\n\n"); self.chat_text.see('end'); self.chat_text.configure(state='disabled')
    def show_chat(self):
        self.clear_content(); self.section_title('Danya GPT','Локальный помощник с поиском по общей базе понятий и личной памяти.')
        self.chat_text=tk.Text(self.content,bg='#0f1520',fg=TEXT,insertbackground=TEXT,relief='flat',wrap='word',font=('Segoe UI',10),padx=14,pady=12)
        self.chat_text.pack(fill='both',expand=True,padx=20,pady=8); self.chat_text.configure(state='disabled')
        row=tk.Frame(self.content,bg=PANEL); row.pack(fill='x',padx=20,pady=(0,18))
        self.chat_entry=tk.Entry(row,bg=PANEL2,fg=TEXT,insertbackground=TEXT,relief='flat',font=('Segoe UI',11)); self.chat_entry.pack(side='left',fill='x',expand=True,ipady=10,padx=(0,8)); self.chat_entry.bind('<Return>',lambda e:self.send_chat())
        tk.Button(row,text='Отправить',command=self.send_chat,bg='#725a2b',fg='#fff1c9',relief='flat',font=('Segoe UI',10,'bold'),padx=16,pady=8).pack(side='right')
        self._chat_add('Danya GPT','Привет! Спроси понятие из базы знаний или напиши «запомни: …», чтобы сохранить заметку.')
    def send_chat(self):
        text=self.chat_entry.get().strip()
        if not text:return
        self.chat_entry.delete(0,'end'); self._chat_add('Ты',text)
        low=text.casefold()
        if low.startswith('запомни:'):
            body=text.split(':',1)[1].strip()
            if body: self.store.add_memory('Общее',body); answer='Сохранил в личную память.'
            else: answer='После двоеточия напиши, что сохранить.'
        elif low in ('что ты помнишь','покажи память','моя память'):
            rows=self.store.memories(); answer='Пока личная память пуста.' if not rows else '\n'.join('• '+r['content'] for r in rows[:8])
        else:
            found=self.store.search_knowledge(text)
            if found: answer=f"{found[0]} — {found[1]}"
            else: answer='В моей локальной базе не нашлось достаточно точного совпадения. Попробуй сформулировать вопрос короче или проверь обновление базы знаний.'
        self._chat_add('Danya GPT',answer)
    def show_todos(self):
        self.clear_content(); self.section_title('Задачи','Простой список дел, сохраняется на этом устройстве.')
        row=tk.Frame(self.content,bg=PANEL); row.pack(fill='x',padx=20,pady=10)
        entry=tk.Entry(row,bg=PANEL2,fg=TEXT,insertbackground=TEXT,relief='flat'); entry.pack(side='left',fill='x',expand=True,ipady=9,padx=(0,8))
        tree=ttk.Treeview(self.content,columns=('task','done'),show='headings'); tree.heading('task',text='Задача'); tree.heading('done',text='Статус'); tree.column('task',width=420); tree.column('done',width=100); tree.pack(fill='both',expand=True,padx=20,pady=8)
        def refresh():
            tree.delete(*tree.get_children())
            for r in self.store.todos(): tree.insert('', 'end',iid=str(r['id']),values=(r['task'],'Готово' if r['done'] else 'В планах'))
        def add():
            v=entry.get().strip()
            if v:self.store.add_todo(v);entry.delete(0,'end');refresh()
        def toggle():
            sel=tree.selection()
            if sel:
                r=next((x for x in self.store.todos() if str(x['id'])==sel[0]),None)
                if r:self.store.toggle_todo(r['id'],not r['done']);refresh()
        def delete():
            sel=tree.selection()
            if sel:self.store.delete_todo(int(sel[0]));refresh()
        tk.Button(row,text='Добавить',command=add,bg='#725a2b',fg='#fff1c9',relief='flat',padx=14,pady=7).pack(side='right')
        controls=tk.Frame(self.content,bg=PANEL);controls.pack(fill='x',padx=20,pady=(0,16))
        tk.Button(controls,text='Отметить / снять выполнение',command=toggle,bg=PANEL2,fg=TEXT,relief='flat',padx=10,pady=7).pack(side='left')
        tk.Button(controls,text='Удалить задачу',command=delete,bg='#572c35',fg=TEXT,relief='flat',padx=10,pady=7).pack(side='left',padx=8)
        refresh()
    def show_memory(self):
        self.clear_content(); self.section_title('Личная память','Локальные заметки. Они не отправляются в общую базу.')
        box=tk.Text(self.content,bg='#0f1520',fg=TEXT,relief='flat',wrap='word',font=('Segoe UI',10));box.pack(fill='both',expand=True,padx=20,pady=8)
        for r in self.store.memories():box.insert('end',f"[{r['created_at']}] {r['topic']}\n{r['content']}\n\n")
        box.configure(state='disabled')
        tk.Button(self.content,text='Добавить заметку',command=self.add_memory_dialog,bg='#725a2b',fg='#fff1c9',relief='flat',padx=14,pady=8).pack(anchor='e',padx=20,pady=(0,16))
    def add_memory_dialog(self):
        content=simpledialog.askstring('Личная память','Что сохранить?',parent=self)
        if content and content.strip():self.store.add_memory('Общее',content.strip());self.show_memory()
    def show_calc(self):
        self.clear_content();self.section_title('Калькулятор','Поддерживаются +, −, ×, ÷, скобки и степень **. Вычисление ограничено безопасным набором операций.')
        entry=tk.Entry(self.content,bg=PANEL2,fg=TEXT,insertbackground=TEXT,relief='flat',font=('Segoe UI',16));entry.pack(fill='x',padx=22,pady=12,ipady=10)
        result=tk.Label(self.content,text='Результат появится здесь',bg=PANEL,fg=ACCENT,font=('Segoe UI',16,'bold'));result.pack(anchor='w',padx=22,pady=12)
        def calc():
            try:result.configure(text=str(safe_calculate(entry.get())))
            except Exception as e:messagebox.showerror('Ошибка вычисления',str(e),parent=self)
        tk.Button(self.content,text='Вычислить',command=calc,bg='#725a2b',fg='#fff1c9',relief='flat',padx=16,pady=8).pack(anchor='w',padx=22)
        entry.bind('<Return>',lambda e:calc())
    def show_knowledge(self):
        self.clear_content();self.section_title('Общая база знаний',f"Сохранено понятий на устройстве: {self.store.knowledge_count()}")
        query=tk.Entry(self.content,bg=PANEL2,fg=TEXT,insertbackground=TEXT,relief='flat');query.pack(fill='x',padx=22,pady=10,ipady=9)
        output=tk.Text(self.content,bg='#0f1520',fg=TEXT,relief='flat',wrap='word');output.pack(fill='both',expand=True,padx=22,pady=(0,18))
        def search():
            output.delete('1.0','end');found=self.store.search_knowledge(query.get())
            output.insert('end',f"{found[0]} — {found[1]}" if found else 'Точного совпадения не найдено.')
        tk.Button(self.content,text='Найти понятие',command=search,bg='#725a2b',fg='#fff1c9',relief='flat',padx=14,pady=8).pack(anchor='e',padx=22,pady=(0,8))
        query.bind('<Return>',lambda e:search())
    def _start_sync(self):
        threading.Thread(target=self._sync_worker,daemon=True).start()
    def _sync_worker(self):
        try: msg=self.store.sync_knowledge()
        except (urllib.error.URLError,TimeoutError,ConnectionError) as e:msg=f'Офлайн: оставлена локальная база ({e})'
        except Exception as e:msg=f'Синхронизация не удалась: {e}'
        self.after(0,lambda:self.status.configure(text=msg[:95]))
    def sync_now(self):
        self.status.configure(text='Обновление базы знаний…')
        self._start_sync()
    def refresh_status(self):
        self.status.configure(text=f'Локально: {self.store.knowledge_count()} понятий')

if __name__ == '__main__':
    DanyaHubLite().mainloop()
