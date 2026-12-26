from __future__ import annotations

import ast
import calendar
import math
import operator
import io
import keyword
import tokenize
import webbrowser
import secrets
import sqlite3
import string
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "danya_hub_lite.db"
ICON_PATH = APP_DIR / "icon.ico"
BG, PANEL, PANEL2 = "#090d18", "#111a2b", "#17243a"
ACCENT, TEXT, MUTED = "#82aaff", "#f1f5ff", "#9eacc5"


class Store:
    """Локальное SQLite-хранилище задач, заметок и календарных событий."""

    def __init__(self, path: Path = DB_PATH):
        self.path = path
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS todos(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS notes(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL, body TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_date TEXT NOT NULL, event_time TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL, details TEXT NOT NULL DEFAULT ''
                );
            """)
            db.commit()

    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def add_task(self, task):
        with self.connect() as db:
            db.execute("INSERT INTO todos(task,created_at) VALUES(?,?)",
                       (task, datetime.now().isoformat(timespec="minutes")))
            db.commit()

    def tasks(self):
        with self.connect() as db:
            return db.execute("SELECT * FROM todos ORDER BY done,id DESC").fetchall()

    def set_task_done(self, task_id, done):
        with self.connect() as db:
            db.execute("UPDATE todos SET done=? WHERE id=?", (int(done), task_id))
            db.commit()

    def delete_task(self, task_id):
        with self.connect() as db:
            db.execute("DELETE FROM todos WHERE id=?", (task_id,))
            db.commit()

    def notes(self):
        with self.connect() as db:
            return db.execute("SELECT * FROM notes ORDER BY updated_at DESC,id DESC").fetchall()

    def save_note(self, note_id, title, body):
        now = datetime.now().isoformat(timespec="minutes")
        with self.connect() as db:
            if note_id:
                db.execute("UPDATE notes SET title=?,body=?,updated_at=? WHERE id=?",
                           (title, body, now, note_id))
            else:
                db.execute("INSERT INTO notes(title,body,updated_at) VALUES(?,?,?)",
                           (title, body, now))
            db.commit()

    def delete_note(self, note_id):
        with self.connect() as db:
            db.execute("DELETE FROM notes WHERE id=?", (note_id,))
            db.commit()

    def events_for(self, day):
        with self.connect() as db:
            return db.execute("SELECT * FROM events WHERE event_date=? ORDER BY event_time,id",
                              (day.isoformat(),)).fetchall()

    def add_event(self, day, event_time, title, details):
        with self.connect() as db:
            db.execute("INSERT INTO events(event_date,event_time,title,details) VALUES(?,?,?,?)",
                       (day.isoformat(), event_time, title, details))
            db.commit()

    def delete_event(self, event_id):
        with self.connect() as db:
            db.execute("DELETE FROM events WHERE id=?", (event_id,))
            db.commit()


def safe_calculate(source: str):
    """Арифметика через AST: произвольный Python-код не выполняется."""
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
           ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
           ast.Mod: operator.mod, ast.Pow: operator.pow,
           ast.USub: operator.neg, ast.UAdd: operator.pos}
    tree = ast.parse(source, mode="eval")

    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in ops:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 8:
                raise ValueError("Слишком большая степень")
            result = ops[type(node.op)](left, right)
            if not math.isfinite(result) or abs(result) > 10**100:
                raise ValueError("Слишком большой результат")
            return result
        if isinstance(node, ast.UnaryOp) and type(node.op) in ops:
            return ops[type(node.op)](visit(node.operand))
        raise ValueError("Разрешены только числа, скобки и арифметические операции")

    return visit(tree)


class DanyaHubLite(tk.Tk):
    def __init__(self):
        super().__init__()
        self.store = Store()
        self.title("Danya Hub Lite")
        self.geometry("1180x780")
        self.minsize(860, 620)
        self.configure(bg=BG)
        try:
            if ICON_PATH.exists():
                self.iconbitmap(str(ICON_PATH))
        except Exception:
            pass
        self._style()
        self._build_shell()
        self.show_home()

    def _style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", background=PANEL, foreground=TEXT,
                        fieldbackground=PANEL, rowheight=31, borderwidth=0)
        style.configure("Treeview.Heading", background=PANEL2,
                        foreground=ACCENT, relief="flat")
        style.map("Treeview", background=[("selected", "#2d4568")])

    def _build_shell(self):
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=24, pady=(18, 12))
        tk.Label(header, text="DANYA HUB", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 25, "bold")).pack(side="left")
        tk.Label(header, text="LITE", bg=BG, fg=MUTED,
                 font=("Segoe UI", 11, "bold")).pack(side="left", padx=10, pady=(10, 0))
        self.status = tk.Label(header, text="Локальный режим", bg=BG, fg=MUTED,
                               font=("Segoe UI", 9))
        self.status.pack(side="right", pady=12)
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=20, pady=8)
        nav = tk.Frame(body, bg=PANEL, width=205)
        nav.pack(side="left", fill="y", padx=(0, 14))
        nav.pack_propagate(False)
        tk.Label(nav, text="РАЗДЕЛЫ", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=15, pady=(18, 10))
        sections = [
            ("Главная", self.show_home), ("Danya GPT Lite", self.open_gpt_lite), ("Веб-версия Hub", self.open_web_hub), ("Задачи", self.show_tasks),
            ("Заметки", self.show_notes), ("Календарь", self.show_calendar),
            ("Калькулятор", self.show_calculator),
            ("Генератор паролей", self.show_passwords),
            ("QR-инструмент", self.show_qr), ("Мини-рисовалка", self.show_paint),
            ("Редактор кода", self.show_code_editor),
        ]
        for label, callback in sections:
            tk.Button(nav, text=label, command=callback, bg=PANEL2, fg=TEXT,
                      activebackground="#34445e", activeforeground=TEXT,
                      relief="flat", anchor="w", font=("Segoe UI", 10, "bold"),
                      padx=12, pady=10).pack(fill="x", padx=10, pady=4)
        self.content = tk.Frame(body, bg=PANEL)
        self.content.pack(side="left", fill="both", expand=True)
        footer = tk.Frame(self, bg=BG)
        footer.pack(fill="x", padx=24, pady=(0, 12))
        tk.Label(footer, text="Локальные данные остаются на этом устройстве",
                 bg=BG, fg=MUTED, font=("Segoe UI", 8)).pack(side="left")
        tk.Label(footer, text="Danya Hub Lite • GPT Lite доступен отдельно и внутри Web Edition",
                 bg=BG, fg=MUTED, font=("Segoe UI", 8)).pack(side="right")

    def open_gpt_lite(self):
        """Открывает самостоятельный Danya GPT Lite в браузере."""
        webbrowser.open("https://kubikrubik1311.github.io/Danya-GPT-GitHub-Version-Lite/online.html")
        self.status.configure(text="Danya GPT Lite открыт в браузере")

    def open_web_hub(self):
        """Открывает браузерную версию Hub со встроенным GPT Lite и студиями."""
        webbrowser.open("https://kubikrubik1311.github.io/Danya-Hub-Lite/hub.html")
        self.status.configure(text="Web Edition открыта в браузере")

    def clear_content(self):
        for widget in self.content.winfo_children():
            widget.destroy()

    def section_title(self, title, subtitle=""):
        tk.Label(self.content, text=title, bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 19, "bold")).pack(anchor="w", padx=22, pady=(20, 2))
        if subtitle:
            tk.Label(self.content, text=subtitle, bg=PANEL, fg=MUTED,
                     font=("Segoe UI", 9), wraplength=700, justify="left").pack(
                         anchor="w", padx=22, pady=(0, 12))

    def make_button(self, parent, text, command, accent=False):
        return tk.Button(parent, text=text, command=command,
                         bg="#315b91" if accent else PANEL2,
                         fg="#ffffff" if accent else TEXT,
                         activebackground="#416fa8" if accent else "#2d4568",
                         activeforeground=TEXT, relief="flat",
                         font=("Segoe UI", 10, "bold"), padx=13, pady=8)

    def show_home(self):
        self.clear_content()
        self.section_title("Danya Hub Lite",
                           "Твоё рабочее пространство: инструменты на ПК и расширенная Web Edition с Danya GPT Lite.")
        cards = [
            ("Задачи", "Планируй дела и отмечай выполненное.", self.show_tasks),
            ("Заметки", "Сохраняй идеи и полезную информацию.", self.show_notes),
            ("Календарь", "Добавляй события по датам.", self.show_calendar),
            ("Калькулятор", "Вычисляй выражения безопасно.", self.show_calculator),
            ("Генератор паролей", "Создавай случайные пароли.", self.show_passwords),
            ("QR-инструмент", "Создавай QR-коды (нужен qrcode[pil]).", self.show_qr),
            ("Мини-рисовалка", "Делай быстрые наброски.", self.show_paint),
            ("Редактор кода", "Открывай, редактируй и сохраняй текстовые файлы.", self.show_code_editor),
            ("Danya GPT Lite", "Открой самостоятельную веб-версию ИИ.", self.open_gpt_lite),
            ("Game AI и 3D Lab", "Перейди к экспериментальным студиям браузерной версии.", self.open_web_hub),
        ]
        grid = tk.Frame(self.content, bg=PANEL)
        grid.pack(fill="both", expand=True, padx=16, pady=10)
        for i, (title, desc, callback) in enumerate(cards):
            card = tk.Frame(grid, bg=PANEL2, highlightthickness=1,
                            highlightbackground="#29364b")
            card.grid(row=i // 2, column=i % 2, sticky="nsew", padx=7, pady=7)
            tk.Label(card, text=title, bg=PANEL2, fg=ACCENT,
                     font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=14, pady=(14, 4))
            tk.Label(card, text=desc, bg=PANEL2, fg=MUTED, font=("Segoe UI", 9),
                     wraplength=250, justify="left").pack(anchor="w", padx=14, pady=(0, 10))
            self.make_button(card, "Открыть", callback).pack(anchor="w", padx=14, pady=(0, 14))
            grid.columnconfigure(i % 2, weight=1)
            grid.rowconfigure(i // 2, weight=1)

    def show_tasks(self):
        self.clear_content()
        self.section_title("Задачи", "Локальный список дел с отметкой выполнения.")
        row = tk.Frame(self.content, bg=PANEL)
        row.pack(fill="x", padx=20, pady=10)
        entry = tk.Entry(row, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                         relief="flat", font=("Segoe UI", 10))
        entry.pack(side="left", fill="x", expand=True, ipady=10, padx=(0, 8))
        tree = ttk.Treeview(self.content, columns=("task", "status"), show="headings")
        tree.heading("task", text="Задача")
        tree.heading("status", text="Статус")
        tree.column("task", width=450)
        tree.column("status", width=110, anchor="center")
        tree.pack(fill="both", expand=True, padx=20, pady=8)

        def refresh():
            tree.delete(*tree.get_children())
            for item in self.store.tasks():
                tree.insert("", "end", iid=str(item["id"]),
                            values=(item["task"], "Готово" if item["done"] else "В планах"))

        def add():
            value = entry.get().strip()
            if value:
                self.store.add_task(value)
                entry.delete(0, "end")
                refresh()

        def toggle():
            selected = tree.selection()
            if selected:
                item = next((x for x in self.store.tasks() if str(x["id"]) == selected[0]), None)
                if item:
                    self.store.set_task_done(item["id"], not item["done"])
                    refresh()

        def delete():
            selected = tree.selection()
            if selected:
                self.store.delete_task(int(selected[0]))
                refresh()

        self.make_button(row, "Добавить", add, True).pack(side="right")
        entry.bind("<Return>", lambda _event: add())
        controls = tk.Frame(self.content, bg=PANEL)
        controls.pack(fill="x", padx=20, pady=(0, 16))
        self.make_button(controls, "Выполнено / вернуть", toggle).pack(side="left")
        self.make_button(controls, "Удалить", delete).pack(side="left", padx=8)
        refresh()

    def show_notes(self):
        self.clear_content()
        self.section_title("Заметки", "Создавай, редактируй и удаляй локальные заметки.")
        layout = tk.Frame(self.content, bg=PANEL)
        layout.pack(fill="both", expand=True, padx=18, pady=8)
        left = tk.Frame(layout, bg=PANEL)
        left.pack(side="left", fill="y", padx=(0, 12))
        right = tk.Frame(layout, bg=PANEL)
        right.pack(side="left", fill="both", expand=True)
        listing = tk.Listbox(left, bg=PANEL2, fg=TEXT, selectbackground="#34445e",
                             relief="flat", width=23, font=("Segoe UI", 10))
        listing.pack(fill="y", expand=True)
        title = tk.Entry(right, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                         relief="flat", font=("Segoe UI", 11))
        title.pack(fill="x", pady=(0, 8), ipady=8)
        body = tk.Text(right, bg="#0f1520", fg=TEXT, insertbackground=TEXT,
                       relief="flat", wrap="word", font=("Segoe UI", 10))
        body.pack(fill="both", expand=True)
        selected_id = {"value": None}
        records = []

        def refresh(select_id=None):
            nonlocal records
            records = list(self.store.notes())
            listing.delete(0, "end")
            for item in records:
                listing.insert("end", item["title"])
            if select_id:
                for index, item in enumerate(records):
                    if item["id"] == select_id:
                        listing.selection_set(index)
                        load_selected()
                        break

        def load_selected(_event=None):
            selection = listing.curselection()
            if not selection:
                return
            item = records[selection[0]]
            selected_id["value"] = item["id"]
            title.delete(0, "end")
            title.insert(0, item["title"])
            body.delete("1.0", "end")
            body.insert("1.0", item["body"])

        def new_note():
            selected_id["value"] = None
            listing.selection_clear(0, "end")
            title.delete(0, "end")
            body.delete("1.0", "end")
            title.focus_set()

        def save():
            name = title.get().strip()
            content = body.get("1.0", "end-1c").strip()
            if not name:
                messagebox.showwarning("Заметки", "Укажи название заметки.", parent=self)
                return
            self.store.save_note(selected_id["value"], name, content)
            refresh()
            self.status.configure(text="Заметка сохранена")

        def delete():
            if selected_id["value"] is None:
                return
            if messagebox.askyesno("Удалить заметку", "Удалить выбранную заметку?", parent=self):
                self.store.delete_note(selected_id["value"])
                new_note()
                refresh()

        listing.bind("<<ListboxSelect>>", load_selected)
        controls = tk.Frame(right, bg=PANEL)
        controls.pack(fill="x", pady=8)
        self.make_button(controls, "Новая", new_note).pack(side="left")
        self.make_button(controls, "Сохранить", save, True).pack(side="left", padx=7)
        self.make_button(controls, "Удалить", delete).pack(side="left")
        refresh()

    def show_code_editor(self):
        self.clear_content()
        self.section_title(
            "Редактор кода",
            "Открывай и редактируй текстовые файлы. Подсветка Python, поиск и сохранение. Код здесь не запускается."
        )
        state = {"path": None, "dirty": False, "highlight_job": None}
        toolbar = tk.Frame(self.content, bg=PANEL)
        toolbar.pack(fill="x", padx=18, pady=(4, 8))
        path_label = tk.Label(toolbar, text="Новый файл", bg=PANEL, fg=MUTED,
                              font=("Segoe UI", 9))
        path_label.pack(side="left", padx=(0, 10))
        editor_frame = tk.Frame(self.content, bg=PANEL)
        editor_frame.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        editor = tk.Text(editor_frame, bg="#0f1520", fg=TEXT, insertbackground=TEXT,
                         selectbackground="#34445e", relief="flat", undo=True,
                         wrap="none", font=("Consolas", 11), tabs=("4c",))
        ybar = ttk.Scrollbar(editor_frame, orient="vertical", command=editor.yview)
        xbar = ttk.Scrollbar(editor_frame, orient="horizontal", command=editor.xview)
        editor.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        editor.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")
        editor_frame.rowconfigure(0, weight=1)
        editor_frame.columnconfigure(0, weight=1)
        for tag, color in (("keyword", "#d7a7ff"), ("string", "#a8d7a0"),
                           ("comment", "#81909f"), ("number", "#e7bd78")):
            editor.tag_configure(tag, foreground=color)

        def mark_changed(_event=None):
            state["dirty"] = True
            name = Path(state["path"]).name if state["path"] else "Новый файл"
            path_label.configure(text="● " + name)
            if state["highlight_job"]:
                self.after_cancel(state["highlight_job"])
            state["highlight_job"] = self.after(450, highlight_python)

        def highlight_python():
            state["highlight_job"] = None
            for tag in ("keyword", "string", "comment", "number"):
                editor.tag_remove(tag, "1.0", "end")
            source = editor.get("1.0", "end-1c")
            try:
                tokens = tokenize.generate_tokens(io.StringIO(source).readline)
                for token in tokens:
                    if token.type == tokenize.NAME and keyword.iskeyword(token.string):
                        tag = "keyword"
                    elif token.type == tokenize.STRING:
                        tag = "string"
                    elif token.type == tokenize.COMMENT:
                        tag = "comment"
                    elif token.type == tokenize.NUMBER:
                        tag = "number"
                    else:
                        continue
                    start = f"{token.start[0]}.{token.start[1]}"
                    end = f"{token.end[0]}.{token.end[1]}"
                    editor.tag_add(tag, start, end)
            except (tokenize.TokenError, IndentationError):
                pass

        def confirm_discard():
            if not state["dirty"]:
                return True
            return messagebox.askyesno(
                "Несохранённые изменения",
                "Изменения не сохранены. Продолжить без сохранения?",
                parent=self
            )

        def load_file():
            if not confirm_discard():
                return
            path = filedialog.askopenfilename(
                parent=self,
                filetypes=[("Текстовые файлы", "*.py *.txt *.md *.json *.html *.css *.js *.xml *.yaml *.yml *.ini *.toml"),
                           ("Все файлы", "*.*")]
            )
            if not path:
                return
            try:
                file_path = Path(path)
                if file_path.stat().st_size > 2 * 1024 * 1024:
                    raise ValueError("Файл больше 2 МБ. Для первой версии редактора установлен лимит 2 МБ.")
                content = file_path.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError, ValueError) as error:
                messagebox.showerror("Не удалось открыть файл", str(error), parent=self)
                return
            editor.delete("1.0", "end")
            editor.insert("1.0", content)
            state["path"] = str(file_path)
            state["dirty"] = False
            path_label.configure(text=file_path.name)
            highlight_python()
            self.status.configure(text="Файл открыт")

        def save_file(save_as=False):
            path = state["path"]
            if save_as or not path:
                path = filedialog.asksaveasfilename(
                    parent=self, defaultextension=".py",
                    filetypes=[("Python", "*.py"), ("Текст", "*.txt"), ("Все файлы", "*.*")]
                )
                if not path:
                    return
            content = editor.get("1.0", "end-1c")
            try:
                if len(content.encode("utf-8")) > 2 * 1024 * 1024:
                    raise ValueError("Размер текста превышает лимит 2 МБ.")
                Path(path).write_text(content, encoding="utf-8")
            except (OSError, UnicodeError, ValueError) as error:
                messagebox.showerror("Не удалось сохранить файл", str(error), parent=self)
                return
            state["path"] = str(Path(path))
            state["dirty"] = False
            path_label.configure(text=Path(path).name)
            self.status.configure(text="Файл сохранён")

        def find_text():
            query = simpledialog.askstring("Поиск", "Что найти в документе:", parent=self)
            if not query:
                return
            editor.tag_remove("search_hit", "1.0", "end")
            editor.tag_configure("search_hit", background="#725a2b", foreground="#fff1c9")
            start = "1.0"
            count = 0
            while True:
                pos = editor.search(query, start, stopindex="end", nocase=True)
                if not pos:
                    break
                finish = f"{pos}+{len(query)}c"
                editor.tag_add("search_hit", pos, finish)
                start = finish
                count += 1
            if count:
                editor.mark_set("insert", pos)
                editor.see(pos)
                self.status.configure(text=f"Найдено совпадений: {count}")
            else:
                self.status.configure(text="Совпадений нет")

        self.make_button(toolbar, "Открыть", load_file).pack(side="left", padx=3)
        self.make_button(toolbar, "Сохранить", lambda: save_file(), True).pack(side="left", padx=3)
        self.make_button(toolbar, "Сохранить как", lambda: save_file(True)).pack(side="left", padx=3)
        self.make_button(toolbar, "Найти", find_text).pack(side="left", padx=3)
        editor.bind("<<Modified>>", lambda _event: (
            editor.edit_modified(False), mark_changed()
        ) if editor.edit_modified() else None)
        editor.edit_modified(False)
        editor.focus_set()

    def show_calendar(self):
        self.clear_content()
        today = date.today()
        state = {"year": today.year, "month": today.month, "day": today}
        self.section_title("Календарь", "Выбирай день и добавляй события. Всё хранится локально.")
        top = tk.Frame(self.content, bg=PANEL)
        top.pack(fill="x", padx=20, pady=8)
        month_label = tk.Label(top, bg=PANEL, fg=ACCENT, font=("Segoe UI", 13, "bold"))
        month_label.pack(side="left", expand=True)
        calendar_area = tk.Frame(self.content, bg=PANEL)
        calendar_area.pack(fill="x", padx=20)
        events_label = tk.Label(self.content, text="", bg=PANEL, fg=TEXT,
                                font=("Segoe UI", 12, "bold"))
        events_label.pack(anchor="w", padx=22, pady=(14, 5))
        events_list = tk.Listbox(self.content, bg="#0f1520", fg=TEXT,
                                 selectbackground="#34445e", relief="flat", height=7)
        events_list.pack(fill="both", expand=True, padx=22, pady=(0, 8))
        event_records = []

        def refresh_events():
            nonlocal event_records
            events_list.delete(0, "end")
            event_records = list(self.store.events_for(state["day"]))
            events_label.configure(text=f"События: {state['day'].strftime('%d.%m.%Y')}")
            for item in event_records:
                prefix = (item["event_time"] + " · ") if item["event_time"] else ""
                events_list.insert("end", prefix + item["title"])

        def select_day(day):
            state["day"] = day
            refresh_events()
            draw_calendar()

        def draw_calendar():
            for child in calendar_area.winfo_children():
                child.destroy()
            month_label.configure(text=f"{calendar.month_name[state['month']]} {state['year']}")
            names = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
            for col, name in enumerate(names):
                tk.Label(calendar_area, text=name, bg=PANEL, fg=MUTED,
                         font=("Segoe UI", 9, "bold")).grid(row=0, column=col,
                         sticky="nsew", padx=2, pady=2)
                calendar_area.columnconfigure(col, weight=1)
            for row, week in enumerate(calendar.monthcalendar(state["year"], state["month"]), start=1):
                for col, number in enumerate(week):
                    if number:
                        day = date(state["year"], state["month"], number)
                        chosen = day == state["day"]
                        tk.Button(calendar_area, text=str(number),
                                  command=lambda d=day: select_day(d),
                                  bg="#725a2b" if chosen else PANEL2,
                                  fg="#fff1c9" if chosen else TEXT,
                                  relief="flat", padx=7, pady=7).grid(
                                      row=row, column=col, sticky="nsew", padx=2, pady=2)

        def shift_month(delta):
            month, year = state["month"] + delta, state["year"]
            if month < 1:
                month, year = 12, year - 1
            elif month > 12:
                month, year = 1, year + 1
            state["month"], state["year"] = month, year
            state["day"] = date(year, month, min(state["day"].day, calendar.monthrange(year, month)[1]))
            draw_calendar()
            refresh_events()

        self.make_button(top, "‹", lambda: shift_month(-1)).pack(side="left")
        self.make_button(top, "›", lambda: shift_month(1)).pack(side="right")

        def add_event():
            name = simpledialog.askstring("Новое событие", "Название события:", parent=self)
            if not name or not name.strip():
                return
            time_value = simpledialog.askstring("Время", "Время (например, 14:30). Можно оставить пустым:", parent=self) or ""
            details = simpledialog.askstring("Описание", "Дополнительная информация (необязательно):", parent=self) or ""
            self.store.add_event(state["day"], time_value.strip(), name.strip(), details.strip())
            refresh_events()

        def delete_event():
            selection = events_list.curselection()
            if not selection:
                return
            item = event_records[selection[0]]
            if messagebox.askyesno("Удалить событие", "Удалить выбранное событие?", parent=self):
                self.store.delete_event(item["id"])
                refresh_events()

        controls = tk.Frame(self.content, bg=PANEL)
        controls.pack(fill="x", padx=22, pady=(0, 14))
        self.make_button(controls, "Добавить событие", add_event, True).pack(side="left")
        self.make_button(controls, "Удалить событие", delete_event).pack(side="left", padx=8)
        draw_calendar()
        refresh_events()

    def show_calculator(self):
        self.clear_content()
        self.section_title("Калькулятор", "Поддерживает +, −, ×, ÷, %, скобки и степень **.")
        expression = tk.Entry(self.content, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                              relief="flat", font=("Segoe UI", 17))
        expression.pack(fill="x", padx=22, pady=12, ipady=11)
        result = tk.Label(self.content, text="Результат появится здесь", bg=PANEL,
                          fg=ACCENT, font=("Segoe UI", 17, "bold"))
        result.pack(anchor="w", padx=22, pady=12)

        def calculate():
            try:
                result.configure(text=str(safe_calculate(expression.get())))
            except Exception as error:
                messagebox.showerror("Ошибка вычисления", str(error), parent=self)

        self.make_button(self.content, "Вычислить", calculate, True).pack(anchor="w", padx=22)
        expression.bind("<Return>", lambda _event: calculate())

    def show_passwords(self):
        self.clear_content()
        self.section_title("Генератор паролей",
                           "Создаёт случайную строку локально. Не сохраняет и никуда не отправляет её.")
        options = tk.Frame(self.content, bg=PANEL)
        options.pack(fill="x", padx=22, pady=12)
        tk.Label(options, text="Длина:", bg=PANEL, fg=TEXT).pack(side="left")
        length = tk.IntVar(value=20)
        tk.Spinbox(options, from_=8, to=64, textvariable=length, width=5,
                   bg=PANEL2, fg=TEXT, buttonbackground=PANEL2).pack(side="left", padx=10)
        upper, digits, symbols = tk.BooleanVar(value=True), tk.BooleanVar(value=True), tk.BooleanVar(value=True)
        for label, variable in [("Заглавные", upper), ("Цифры", digits), ("Символы", symbols)]:
            tk.Checkbutton(options, text=label, variable=variable, bg=PANEL, fg=TEXT,
                           selectcolor=PANEL2, activebackground=PANEL).pack(side="left", padx=6)
        output = tk.Entry(self.content, bg="#0f1520", fg=ACCENT, insertbackground=TEXT,
                          relief="flat", font=("Consolas", 14))
        output.pack(fill="x", padx=22, pady=12, ipady=12)

        def generate():
            alphabet = string.ascii_lowercase
            if upper.get(): alphabet += string.ascii_uppercase
            if digits.get(): alphabet += string.digits
            if symbols.get(): alphabet += "!@#$%^&*()-_=+[]{}?"
            output.delete(0, "end")
            output.insert(0, "".join(secrets.choice(alphabet)
                                     for _ in range(max(8, min(64, length.get())))))

        def copy():
            if output.get():
                self.clipboard_clear()
                self.clipboard_append(output.get())
                self.status.configure(text="Скопировано в буфер обмена")

        controls = tk.Frame(self.content, bg=PANEL)
        controls.pack(anchor="w", padx=22)
        self.make_button(controls, "Создать", generate, True).pack(side="left")
        self.make_button(controls, "Копировать", copy).pack(side="left", padx=8)
        generate()

    def show_qr(self):
        self.clear_content()
        self.section_title("QR-инструмент", "Генерация QR-кода из текста или ссылки. Нужен пакет qrcode[pil].")
        value = tk.Text(self.content, height=4, bg=PANEL2, fg=TEXT,
                        insertbackground=TEXT, relief="flat", wrap="word")
        value.pack(fill="x", padx=22, pady=12)
        preview = tk.Label(self.content, text="Здесь появится QR-код", bg=PANEL, fg=MUTED)
        preview.pack(expand=True, pady=10)

        def generate():
            data = value.get("1.0", "end-1c").strip()
            if not data:
                messagebox.showinfo("QR-инструмент", "Сначала введи текст или ссылку.", parent=self)
                return
            try:
                import qrcode
                from PIL import ImageTk
                qr = qrcode.QRCode(box_size=7, border=3)
                qr.add_data(data)
                qr.make(fit=True)
                image = qr.make_image(fill_color="black", back_color="white")
                image.thumbnail((300, 300))
                photo = ImageTk.PhotoImage(image)
                preview.configure(image=photo, text="")
                preview.image = photo
                self.qr_image = image
            except ImportError:
                messagebox.showerror("Не найден модуль",
                                     "Установи: python -m pip install qrcode[pil]", parent=self)
            except Exception as error:
                messagebox.showerror("Ошибка QR", str(error), parent=self)

        def save():
            if not hasattr(self, "qr_image"):
                messagebox.showinfo("QR-инструмент", "Сначала создай QR-код.", parent=self)
                return
            from tkinter import filedialog
            path = filedialog.asksaveasfilename(parent=self, defaultextension=".png",
                                                filetypes=[("PNG image", "*.png")])
            if path:
                self.qr_image.save(path)
                self.status.configure(text="QR-код сохранён")

        controls = tk.Frame(self.content, bg=PANEL)
        controls.pack(pady=12)
        self.make_button(controls, "Создать QR", generate, True).pack(side="left", padx=5)
        self.make_button(controls, "Сохранить PNG", save).pack(side="left", padx=5)

    def show_paint(self):
        self.clear_content()
        self.section_title("Мини-рисовалка", "Простой холст для набросков. Выбирай цвет и очищай рисунок.")
        controls = tk.Frame(self.content, bg=PANEL)
        controls.pack(fill="x", padx=18, pady=8)
        state = {"color": ACCENT, "last": None}
        canvas = tk.Canvas(self.content, bg="#ffffff", highlightthickness=0, cursor="cross")
        canvas.pack(fill="both", expand=True, padx=18, pady=(0, 18))

        def choose_color():
            picked = colorchooser.askcolor(color=state["color"], parent=self)[1]
            if picked:
                state["color"] = picked

        def start(event):
            state["last"] = (event.x, event.y)

        def draw(event):
            if state["last"]:
                x, y = state["last"]
                canvas.create_line(x, y, event.x, event.y, fill=state["color"],
                                   width=4, capstyle=tk.ROUND, smooth=True)
                state["last"] = (event.x, event.y)

        def stop(_event):
            state["last"] = None

        def clear():
            canvas.delete("all")

        def save():
            from tkinter import filedialog
            path = filedialog.asksaveasfilename(parent=self, defaultextension=".ps",
                                                filetypes=[("PostScript", "*.ps")])
            if path:
                canvas.postscript(file=path, colormode="color")
                self.status.configure(text="Рисунок сохранён в PostScript")

        self.make_button(controls, "Цвет", choose_color).pack(side="left")
        self.make_button(controls, "Очистить", clear).pack(side="left", padx=7)
        self.make_button(controls, "Сохранить", save).pack(side="left")
        canvas.bind("<Button-1>", start)
        canvas.bind("<B1-Motion>", draw)
        canvas.bind("<ButtonRelease-1>", stop)


if __name__ == "__main__":
    DanyaHubLite().mainloop()
