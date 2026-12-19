"""TypeFlow: Python/Tkinter interface with a C++ statistics engine."""
from datetime import datetime
import json
import math
from pathlib import Path
import random
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from engine import EngineError, TypingEngine
from history import HistoryError, HistoryStore, Result
from session import Session, State

ROOT = Path(__file__).resolve().parent
DATA_ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else ROOT
BG, PANEL, BORDER = "#f3f4f6", "#ffffff", "#d1d5db"
TEXT, MUTED, ACCENT = "#20252b", "#616975", "#2563eb"


class TypingTrainer:
    def __init__(self, root, engine=None, history_path=None, rng=None):
        self.root = root
        self.engine = engine or TypingEngine()
        self.store = HistoryStore(history_path or DATA_ROOT / "data" / "history.json")
        self.rng = rng or random.Random()
        self.texts = json.loads((ROOT / "texts.json").read_text(encoding="utf-8"))
        self.timer_id = None
        self.session = Session(30)
        self.previous_text = ""
        self.target = ""
        self.last_result = None
        self.saved_results = []
        self.previous_sample = None
        self.mutating = False
        self.language = tk.StringVar(value="Русский")
        self.duration = tk.StringVar(value="30 секунд")
        self.status = tk.StringVar()
        self._build_ui()
        self._refresh_history()
        self.reset()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _build_ui(self):
        root = self.root
        root.title("Тренажёр печати — TypeFlow")
        root.geometry("1000x720")
        root.minsize(900, 660)
        root.configure(bg=BG)
        root.option_add("*Font", ("Segoe UI", 11))
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground=PANEL, background=BORDER,
                        foreground=TEXT, arrowcolor=TEXT, padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", PANEL)],
                  foreground=[("readonly", TEXT)])
        style.configure("TProgressbar", background=ACCENT, troughcolor=BORDER,
                        borderwidth=0, lightcolor=ACCENT, darkcolor=ACCENT)
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                        foreground=TEXT, rowheight=25, borderwidth=0,
                        font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background=BORDER, foreground=TEXT,
                        relief="flat", font=("Segoe UI", 10))
        style.map("Treeview", background=[("selected", "#dbeafe")], foreground=[("selected", TEXT)])

        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=18, pady=16)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(5, weight=1)
        body.rowconfigure(7, weight=1)

        tk.Label(body, text="Тренажёр печати", fg=TEXT, bg=BG,
                 font=("Segoe UI", 16, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 14))

        settings = tk.Frame(body, bg=BG)
        settings.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        tk.Label(settings, text="Язык", fg=MUTED, bg=BG).pack(side="left", padx=(0, 8))
        self.language_box = ttk.Combobox(settings, textvariable=self.language,
                                        values=["Русский", "English"], state="readonly", width=12)
        self.language_box.pack(side="left")
        self.language_box.bind("<<ComboboxSelected>>", self._settings_changed)
        tk.Label(settings, text="Время", fg=MUTED, bg=BG).pack(side="left", padx=(22, 8))
        self.duration_box = ttk.Combobox(settings, textvariable=self.duration,
                                       values=["15 секунд", "30 секунд", "60 секунд"],
                                       state="readonly", width=12)
        self.duration_box.pack(side="left")
        self.duration_box.bind("<<ComboboxSelected>>", self._settings_changed)
        self.start_button = self._button(settings, "Начать", self.focus_input, accent=True)
        self.start_button.pack(side="right", padx=(10, 0))
        self.new_button = self._button(settings, "Новый текст", self.reset)
        self.new_button.pack(side="right")

        stats = tk.Frame(body, bg=BG)
        stats.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        self.stat_vars = {"wpm": tk.StringVar(value="0")}
        for key, label, initial in [("cpm", "Скорость, зн./мин:", "0"),
                                    ("accuracy", "Точность:", "100%"),
                                    ("time", "Осталось:", "30 с")]:
            tk.Label(stats, text=label, fg=MUTED, bg=BG).pack(side="left", padx=(0, 6))
            variable = tk.StringVar(value=initial)
            self.stat_vars[key] = variable
            tk.Label(stats, textvariable=variable, fg=TEXT, bg=BG,
                     font=("Segoe UI", 11, "bold")).pack(side="left", padx=(0, 26))
        self.progress = ttk.Progressbar(body, mode="determinate", maximum=100)

        label_row = tk.Frame(body, bg=BG)
        label_row.grid(row=4, column=0, sticky="ew", pady=(0, 7))
        tk.Label(label_row, text="Текст для набора", fg=TEXT, bg=BG,
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        self.count_label = tk.Label(label_row, fg=MUTED, bg=BG, font=("Segoe UI", 10))
        self.count_label.pack(side="right")
        self.reference = tk.Text(body, height=4, wrap="word", bg=PANEL, fg=MUTED,
                                 font=("Consolas", 14), padx=12, pady=10,
                                 relief="flat", borderwidth=0, spacing1=0, spacing3=0,
                                 takefocus=False, cursor="arrow")
        self.reference.grid(row=5, column=0, sticky="nsew", pady=(0, 12))
        self.reference.tag_configure("correct", foreground="#237746")
        self.reference.tag_configure("wrong", foreground="#b42318", background="#fee4e2")
        self.reference.tag_configure("current", foreground=TEXT, background="#dbeafe")

        tk.Label(body, text="Ваш ввод", fg=TEXT, bg=BG,
                 font=("Segoe UI", 11, "bold")).grid(row=6, column=0, sticky="w", pady=(0, 7))
        self.input = tk.Text(body, height=3, wrap="word", bg=PANEL, fg=TEXT,
                            insertbackground=TEXT, font=("Consolas", 14),
                            padx=12, pady=10, relief="flat", highlightthickness=1,
                            highlightbackground=BORDER, highlightcolor=ACCENT, undo=False)
        self.input.grid(row=7, column=0, sticky="nsew")
        self.input.bind("<<Modified>>", self._modified)
        for event in ("<<Paste>>", "<Control-v>", "<Control-V>", "<Shift-Insert>",
                      "<Button-2>", "<Return>", "<Tab>"):
            self.input.bind(event, lambda _: "break")
        self.input.bind("<Control-a>", self._select_all)

        tk.Label(body, textvariable=self.status, fg=MUTED, bg=BG, anchor="w",
                 font=("Segoe UI", 10), wraplength=1020).grid(row=8, column=0, sticky="ew", pady=(9, 10))
        history_header = tk.Frame(body, bg=BG)
        history_header.grid(row=9, column=0, sticky="ew", pady=(0, 6))
        tk.Label(history_header, text="Последние тренировки", fg=TEXT, bg=BG,
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        self.best_label = tk.Label(history_header, fg=MUTED, bg=BG, font=("Segoe UI", 10))
        self.best_label.pack(side="left", padx=18)
        self._button(history_header, "Экспорт CSV", self.export).pack(side="right")
        columns = ("date", "language", "duration", "cpm", "accuracy", "mistakes")
        self.history_tree = ttk.Treeview(body, columns=columns, show="headings", height=3)
        for column, title, size in zip(columns, ("Дата и время", "Язык", "Режим", "Зн./мин", "Точность", "Ошибки"),
                                       (210, 100, 100, 130, 130, 100)):
            self.history_tree.heading(column, text=title)
            self.history_tree.column(column, width=size, anchor="w")
        self.history_tree.grid(row=10, column=0, sticky="ew")
        tk.Label(body, text="Backspace — исправить ошибку. Вставка текста отключена.",
                 fg=MUTED, bg=BG, font=("Segoe UI", 9)).grid(row=11, column=0, sticky="w", pady=(8, 0))

    @staticmethod
    def _button(parent, text, command, accent=False):
        return ttk.Button(parent, text=text, command=command, padding=(12, 6))

    def _select_all(self, _):
        self.input.tag_add("sel", "1.0", "end-1c")
        return "break"

    def _settings_changed(self, _=None):
        self.reset()

    def _cancel_tick(self):
        if self.timer_id is not None:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None

    def reset(self):
        self._cancel_tick()
        self.language_box.configure(state="readonly")
        self.duration_box.configure(state="readonly")
        self.start_button.configure(text="Начать", state="normal")
        language = "RU" if self.language.get() == "Русский" else "EN"
        duration = int(self.duration.get().split()[0])
        self.session = Session(duration)
        samples = self.texts[language]
        choices = [text for text in samples if text != self.previous_sample] or samples
        first = self.rng.choice(choices)
        self.previous_sample = first
        others = [text for text in samples if text != first]
        self.rng.shuffle(others)
        self.target = " ".join([first] + others)
        self.previous_text = ""
        self.last_result = None
        self.mutating = True
        self.input.configure(state="normal")
        self.input.delete("1.0", "end")
        self.input.edit_modified(False)
        self.mutating = False
        self.reference.configure(state="normal")
        self.reference.delete("1.0", "end")
        self.reference.insert("1.0", self.target)
        self.reference.configure(state="disabled")
        self.progress["value"] = 0
        self.status.set("Начните печатать — таймер запустится с первого символа.")
        self._update_stats()

    def focus_input(self):
        if self.session.state is State.FINISHED:
            self.reset()
        self.input.focus_set()
        self.status.set("Введите первый символ — отсчёт начнётся автоматически.")

    def _replace_input(self, text):
        self.mutating = True
        self.input.delete("1.0", "end")
        self.input.insert("1.0", text)
        self.input.mark_set("insert", "end-1c")
        self.input.edit_modified(False)
        self.mutating = False

    def _modified(self, _=None):
        if self.mutating or not self.input.edit_modified():
            return
        self.input.edit_modified(False)
        if self.session.state is State.FINISHED:
            return
        typed = self.input.get("1.0", "end-1c")
        if self.session.state is State.RUNNING and self.session.remaining <= 0:
            self._replace_input(self.previous_text)
            self.finish()
            return
        if len(typed) > len(self.target):
            typed = typed[:len(self.target)]
            self._replace_input(typed)
        self.previous_text = typed
        if self.session.state is State.READY and typed:
            self.session.start()
            self.language_box.configure(state="disabled")
            self.duration_box.configure(state="disabled")
            self.start_button.configure(state="disabled")
            self.status.set("Зелёный — верно, красный — ошибка. Backspace — исправить.")
            self._schedule_tick()
        self._update_stats()
        if self.session.state is State.RUNNING and len(typed) == len(self.target):
            self.finish()

    def _schedule_tick(self):
        if self.timer_id is None:
            self.timer_id = self.root.after(100, self._tick)

    def _tick(self):
        self.timer_id = None
        if self.session.state is not State.RUNNING:
            return
        if self.session.remaining <= 0:
            self.finish()
        else:
            self._update_stats()
            self._schedule_tick()

    def _update_stats(self):
        metrics = self.engine.analyze(self.target, self.previous_text, self.session.elapsed)
        self.stat_vars["cpm"].set(f"{metrics.cpm:.0f}")
        self.stat_vars["wpm"].set(f"{metrics.wpm:.1f}")
        self.stat_vars["accuracy"].set(f"{metrics.accuracy:.1f}%")
        self.stat_vars["time"].set(f"{math.ceil(self.session.remaining)} с")
        self.count_label.configure(text=f"{metrics.typed} из {len(self.target)} знаков · ошибок: {metrics.mistakes}")
        self.progress["value"] = 100 * self.session.elapsed / self.session.duration
        for tag in ("correct", "wrong", "current"):
            self.reference.tag_remove(tag, "1.0", "end")
        # Group adjacent equal states to avoid hundreds of Tk calls per event.
        start, last_tag = 0, None
        for i, character in enumerate(self.previous_text):
            tag = "correct" if character == self.target[i] else "wrong"
            if last_tag is not None and tag != last_tag:
                self.reference.tag_add(last_tag, f"1.0+{start}c", f"1.0+{i}c")
                start = i
            last_tag = tag
        n = len(self.previous_text)
        if last_tag:
            self.reference.tag_add(last_tag, f"1.0+{start}c", f"1.0+{n}c")
        if n < len(self.target):
            self.reference.tag_add("current", f"1.0+{n}c", f"1.0+{n+1}c")
            self.reference.see(f"1.0+{n}c")
        return metrics

    def finish(self):
        if self.session.state is not State.RUNNING:
            return
        self._cancel_tick()
        self.session.finish()
        metrics = self._update_stats()
        self.input.configure(state="disabled")
        self.start_button.configure(text="Ещё раз", state="normal")
        self.language_box.configure(state="readonly")
        self.duration_box.configure(state="readonly")
        result = Result(datetime.now().astimezone().isoformat(timespec="seconds"),
                        "RU" if self.language.get() == "Русский" else "EN",
                        int(self.session.duration), round(self.session.elapsed, 3),
                        metrics.typed, metrics.correct, metrics.mistakes,
                        round(metrics.accuracy, 2), round(metrics.cpm, 2), round(metrics.wpm, 2))
        self.last_result = result
        try:
            self.saved_results = self.store.append(result)
            self._refresh_history()
            saved = "Результат сохранён."
        except (OSError, HistoryError) as error:
            saved = "Не удалось сохранить результат: " + str(error)
        self.status.set(f"Готово: {metrics.cpm:.0f} зн./мин, точность {metrics.accuracy:.1f}%, ошибок {metrics.mistakes}. {saved}")

    def _refresh_history(self):
        try:
            self.saved_results = self.store.load()
        except (OSError, HistoryError) as error:
            self.saved_results = []
            self.root.after_idle(lambda message=str(error): messagebox.showwarning("История", message, parent=self.root))
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        for result in reversed(self.saved_results[-20:]):
            try:
                timestamp = datetime.fromisoformat(result.timestamp).strftime("%d.%m %H:%M")
            except ValueError:
                timestamp = result.timestamp
            self.history_tree.insert("", "end", values=(timestamp, result.language,
                                     f"{result.duration} с", f"{result.cpm:.0f}",
                                     f"{result.accuracy:.1f}%", result.mistakes))
        best = max((r.cpm for r in self.saved_results), default=0)
        self.best_label.configure(text=f"Лучший результат: {best:.0f} зн./мин" if self.saved_results else "Пока нет результатов")

    def export(self):
        if not self.saved_results:
            messagebox.showinfo("Экспорт", "Сначала завершите хотя бы одну тренировку.", parent=self.root)
            return
        path = filedialog.asksaveasfilename(parent=self.root, title="Сохранить результаты",
                                          defaultextension=".csv", initialfile="typeflow_results.csv",
                                          filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            self.store.export_csv(self.saved_results, path)
        except OSError as error:
            messagebox.showerror("Экспорт", str(error), parent=self.root)
        else:
            self.status.set("История экспортирована в " + path)

    def close(self):
        self._cancel_tick()
        self.root.destroy()


def main():
    root = tk.Tk()
    root.withdraw()
    try:
        app = TypingTrainer(root)
    except (EngineError, OSError, ValueError) as error:
        messagebox.showerror("Не удалось запустить TypeFlow", str(error), parent=root)
        root.destroy()
        return
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
