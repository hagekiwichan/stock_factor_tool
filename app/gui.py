from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict

from app.calc import DCFCalculator, DCFError, DCFInputs, ValuationResult
from app.const import APP_TITLE, DEFAULT_SAVE_PATH, MIN_WINDOW_SIZE, WINDOW_SIZE
from app.repository import WatchlistRepository


class DCFApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry(WINDOW_SIZE)
        self.root.minsize(*MIN_WINDOW_SIZE)

        self.repo = WatchlistRepository()
        self.entries: Dict[str, tk.StringVar] = {}
        self.result_vars: Dict[str, tk.StringVar] = {}
        self.defaults = {
            "company_name": "NTT",
            "current_fcf": "2000000000000",
            "growth_years": "10",
            "growth_rate": "0.03",
            "discount_rate": "0.08",
            "terminal_growth_rate": "0.01",
            "net_debt": "0",
            "shares_outstanding": "90000000000",
            "margin_of_safety": "0.25",
            "current_price": "0",
        }

        self._configure_style()
        self._build_ui()
        self.refresh_watchlist()
        self.reset_defaults()

    def _configure_style(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("Title.TLabel", font=("Yu Gothic UI", 10, "bold"))
        style.configure("ResultGood.TLabel", foreground="#137333")
        style.configure("ResultBad.TLabel", foreground="#b3261e")
        style.configure("ResultNeutral.TLabel", foreground="#444444")

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        main = ttk.Frame(self.root, padding=12)
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(0, weight=0)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(0, weight=1)

        left = ttk.Frame(main)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 12))
        left.rowconfigure(1, weight=1)

        input_frame = ttk.LabelFrame(left, text="入力", padding=12)
        input_frame.grid(row=0, column=0, sticky="new")
        input_frame.columnconfigure(1, weight=1)

        fields = [
            ("company_name", "会社名", self.defaults["company_name"]),
            ("current_fcf", "現在の年間FCF", self.defaults["current_fcf"]),
            ("growth_years", "高成長を見込む年数", self.defaults["growth_years"]),
            ("growth_rate", "成長率 (例: 0.03)", self.defaults["growth_rate"]),
            ("discount_rate", "割引率 (例: 0.08)", self.defaults["discount_rate"]),
            ("terminal_growth_rate", "永続成長率 (例: 0.01)", self.defaults["terminal_growth_rate"]),
            ("net_debt", "純有利子負債 (借金-現金)", self.defaults["net_debt"]),
            ("shares_outstanding", "発行済株式数", self.defaults["shares_outstanding"]),
            ("margin_of_safety", "安全域 (例: 0.25)", self.defaults["margin_of_safety"]),
            ("current_price", "現在株価", self.defaults["current_price"]),
        ]

        for i, (key, label, default) in enumerate(fields):
            ttk.Label(input_frame, text=label).grid(row=i, column=0, sticky="w", pady=(0, 4))
            var = tk.StringVar(value=default)
            self.entries[key] = var
            ttk.Entry(input_frame, textvariable=var, width=30).grid(row=i, column=1, sticky="ew", pady=(0, 10))

        ttk.Label(input_frame, text="投資メモ").grid(row=len(fields), column=0, sticky="nw", pady=(0, 4))
        self.notes_text = tk.Text(input_frame, width=30, height=7, wrap="word")
        self.notes_text.grid(row=len(fields), column=1, sticky="ew", pady=(0, 10))

        btn_frame = ttk.Frame(input_frame)
        btn_frame.grid(row=len(fields) + 1, column=0, columnspan=2, sticky="ew")
        for col in range(2):
            btn_frame.columnconfigure(col, weight=1)

        ttk.Button(btn_frame, text="計算する", command=self.calculate).grid(row=0, column=0, sticky="ew", padx=(0, 6), pady=3)
        ttk.Button(btn_frame, text="感応度分析", command=self.run_sensitivity).grid(row=0, column=1, sticky="ew", padx=(6, 0), pady=3)
        ttk.Button(btn_frame, text="保存 / 更新", command=self.save_current).grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=3)
        ttk.Button(btn_frame, text="初期値に戻す", command=self.reset_defaults).grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=3)

        watchlist_frame = ttk.LabelFrame(left, text="保存済み銘柄", padding=10)
        watchlist_frame.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        watchlist_frame.columnconfigure(0, weight=1)
        watchlist_frame.rowconfigure(0, weight=1)

        self.watchlist = tk.Listbox(watchlist_frame, height=14, exportselection=False)
        self.watchlist.grid(row=0, column=0, sticky="nsew")
        list_scroll = ttk.Scrollbar(watchlist_frame, orient="vertical", command=self.watchlist.yview)
        list_scroll.grid(row=0, column=1, sticky="ns")
        self.watchlist.configure(yscrollcommand=list_scroll.set)
        self.watchlist.bind("<<ListboxSelect>>", self.load_selected)

        watchlist_btns = ttk.Frame(watchlist_frame)
        watchlist_btns.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        watchlist_btns.columnconfigure((0, 1), weight=1)
        ttk.Button(watchlist_btns, text="読込", command=self.load_selected).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(watchlist_btns, text="削除", command=self.delete_selected).grid(row=0, column=1, sticky="ew", padx=(6, 0))

        right = ttk.Frame(main)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)
        right.rowconfigure(2, weight=1)
        right.rowconfigure(3, weight=1)

        summary = ttk.LabelFrame(right, text="計算結果", padding=12)
        summary.grid(row=0, column=0, sticky="ew")
        summary.columnconfigure(1, weight=1)

        self.result_vars = {
            "enterprise_value": tk.StringVar(value="-"),
            "equity_value": tk.StringVar(value="-"),
            "intrinsic_value_per_share": tk.StringVar(value="-"),
            "buy_below_price": tk.StringVar(value="-"),
            "current_price": tk.StringVar(value="-"),
            "gap_pct": tk.StringVar(value="-"),
            "valuation_label": tk.StringVar(value="-"),
            "safety_label": tk.StringVar(value="-"),
            "terminal_value": tk.StringVar(value="-"),
            "pv_terminal_value": tk.StringVar(value="-"),
            "save_path": tk.StringVar(value=str(DEFAULT_SAVE_PATH)),
        }

        labels = [
            ("企業価値 (EV)", "enterprise_value"),
            ("株主価値 (Equity Value)", "equity_value"),
            ("1株あたり内在価値", "intrinsic_value_per_share"),
            ("買いたい価格の目安", "buy_below_price"),
            ("現在株価", "current_price"),
            ("内在価値との差", "gap_pct"),
            ("割安 / 割高", "valuation_label"),
            ("安全域判定", "safety_label"),
            ("永続価値 (TV)", "terminal_value"),
            ("永続価値の現在価値", "pv_terminal_value"),
            ("保存先", "save_path"),
        ]

        self.result_labels: Dict[str, ttk.Label] = {}
        for i, (label, key) in enumerate(labels):
            ttk.Label(summary, text=label).grid(row=i, column=0, sticky="w", pady=2)
            style_name = "ResultNeutral.TLabel" if key in {"valuation_label", "safety_label", "gap_pct"} else "TLabel"
            value_label = ttk.Label(summary, textvariable=self.result_vars[key], style=style_name)
            value_label.grid(row=i, column=1, sticky="w", pady=2)
            self.result_labels[key] = value_label

        detail_frame = ttk.LabelFrame(right, text="年ごとのFCF予測", padding=8)
        detail_frame.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        detail_frame.columnconfigure(0, weight=1)
        detail_frame.rowconfigure(0, weight=1)
        self.detail_text = tk.Text(detail_frame, height=12, wrap="none")
        self.detail_text.grid(row=0, column=0, sticky="nsew")
        detail_scroll = ttk.Scrollbar(detail_frame, orient="vertical", command=self.detail_text.yview)
        detail_scroll.grid(row=0, column=1, sticky="ns")
        self.detail_text.configure(yscrollcommand=detail_scroll.set)

        sensitivity_frame = ttk.LabelFrame(right, text="感応度分析", padding=8)
        sensitivity_frame.grid(row=2, column=0, sticky="nsew", pady=(12, 0))
        sensitivity_frame.columnconfigure(0, weight=1)
        sensitivity_frame.rowconfigure(0, weight=1)
        self.sensitivity_text = tk.Text(sensitivity_frame, height=12, wrap="none")
        self.sensitivity_text.grid(row=0, column=0, sticky="nsew")
        sensitivity_scroll = ttk.Scrollbar(sensitivity_frame, orient="vertical", command=self.sensitivity_text.yview)
        sensitivity_scroll.grid(row=0, column=1, sticky="ns")
        self.sensitivity_text.configure(yscrollcommand=sensitivity_scroll.set)

        comment_frame = ttk.LabelFrame(right, text="コメント", padding=8)
        comment_frame.grid(row=3, column=0, sticky="nsew", pady=(12, 0))
        comment_frame.columnconfigure(0, weight=1)
        comment_frame.rowconfigure(0, weight=1)
        self.comment_text = tk.Text(comment_frame, height=6, wrap="word")
        self.comment_text.grid(row=0, column=0, sticky="nsew")

    def format_yen(self, value: float) -> str:
        return f"¥{value:,.2f}"

    def reset_defaults(self) -> None:
        for key, value in self.defaults.items():
            self.entries[key].set(value)
        self.notes_text.delete("1.0", tk.END)
        self.notes_text.insert("1.0", "通信・ブランド・規制リスクなどをメモ")
        self.clear_outputs()

    def clear_outputs(self) -> None:
        for key, var in self.result_vars.items():
            if key == "save_path":
                var.set(str(self.repo.file_path))
            else:
                var.set("-")
        self._set_result_style("gap_pct", "neutral")
        self._set_result_style("valuation_label", "neutral")
        self._set_result_style("safety_label", "neutral")
        self.detail_text.delete("1.0", tk.END)
        self.sensitivity_text.delete("1.0", tk.END)
        self.comment_text.delete("1.0", tk.END)

    def _set_result_style(self, key: str, kind: str) -> None:
        style_map = {
            "good": "ResultGood.TLabel",
            "bad": "ResultBad.TLabel",
            "neutral": "ResultNeutral.TLabel",
        }
        self.result_labels[key].configure(style=style_map[kind])

    def read_inputs(self) -> DCFInputs:
        try:
            return DCFInputs(
                company_name=self.entries["company_name"].get().strip(),
                current_fcf=float(self.entries["current_fcf"].get().replace(",", "")),
                growth_years=int(self.entries["growth_years"].get().replace(",", "")),
                growth_rate=float(self.entries["growth_rate"].get().replace(",", "")),
                discount_rate=float(self.entries["discount_rate"].get().replace(",", "")),
                terminal_growth_rate=float(self.entries["terminal_growth_rate"].get().replace(",", "")),
                net_debt=float(self.entries["net_debt"].get().replace(",", "")),
                shares_outstanding=float(self.entries["shares_outstanding"].get().replace(",", "")),
                margin_of_safety=float(self.entries["margin_of_safety"].get().replace(",", "")),
                current_price=float(self.entries["current_price"].get().replace(",", "")),
                notes=self.notes_text.get("1.0", tk.END).strip(),
            )
        except ValueError as exc:
            raise DCFError("数値欄に文字が入っています。カンマ区切りはOKですが、数値で入力してください。") from exc

    def calculate(self) -> None:
        try:
            inputs = self.read_inputs()
            result = DCFCalculator.calculate(inputs)
            self.show_result(inputs, result)
        except Exception as e:
            messagebox.showerror("エラー", str(e))

    def show_result(self, inputs: DCFInputs, result: ValuationResult) -> None:
        self.result_vars["enterprise_value"].set(self.format_yen(result.enterprise_value))
        self.result_vars["equity_value"].set(self.format_yen(result.equity_value))
        self.result_vars["intrinsic_value_per_share"].set(self.format_yen(result.intrinsic_value_per_share))
        self.result_vars["buy_below_price"].set(self.format_yen(result.buy_below_price))
        self.result_vars["current_price"].set(self.format_yen(result.current_price) if result.current_price > 0 else "-")
        self.result_vars["terminal_value"].set(self.format_yen(result.terminal_value))
        self.result_vars["pv_terminal_value"].set(self.format_yen(result.pv_terminal_value))
        self.result_vars["valuation_label"].set(result.valuation_label)
        self.result_vars["safety_label"].set(result.safety_label)
        self.result_vars["save_path"].set(str(self.repo.file_path))

        if result.current_price > 0:
            sign = "+" if result.gap_pct >= 0 else ""
            self.result_vars["gap_pct"].set(f"{sign}{result.gap_pct:.2f}%")
        else:
            self.result_vars["gap_pct"].set("-")

        if result.valuation_label == "割安":
            self._set_result_style("valuation_label", "good")
            self._set_result_style("gap_pct", "good")
        elif result.valuation_label == "割高":
            self._set_result_style("valuation_label", "bad")
            self._set_result_style("gap_pct", "bad")
        else:
            self._set_result_style("valuation_label", "neutral")
            self._set_result_style("gap_pct", "neutral")

        if result.safety_label == "安全域あり":
            self._set_result_style("safety_label", "good")
        elif result.safety_label == "安全域なし":
            self._set_result_style("safety_label", "bad")
        else:
            self._set_result_style("safety_label", "neutral")

        self.detail_text.delete("1.0", tk.END)
        header = f"{'年':<6}{'FCF':>20}{'現在価値':>20}\n"
        self.detail_text.insert(tk.END, header)
        self.detail_text.insert(tk.END, "-" * 50 + "\n")
        for i, (fcf, pv) in enumerate(zip(result.projected_fcfs, result.pv_projected_fcfs), start=1):
            self.detail_text.insert(tk.END, f"{i:<6}{fcf:>20,.2f}{pv:>20,.2f}\n")

        comment_lines = [
            f"{inputs.company_name} の試算コメント",
            f"・理論上の1株価値は {self.format_yen(result.intrinsic_value_per_share)}",
            f"・安全域込みの買い目安は {self.format_yen(result.buy_below_price)}",
        ]
        if result.current_price > 0:
            if result.valuation_label == "割安":
                comment_lines.append(f"・現在株価に対して {result.upside_pct:.2f}% ほど割安という計算")
            else:
                comment_lines.append(f"・現在株価に対して {result.downside_pct:.2f}% ほど割高という計算")
            comment_lines.append(f"・安全域判定は「{result.safety_label}」")
        else:
            comment_lines.append("・現在株価が未入力なので、割安率・割高率の判定は未実施")
        if inputs.notes:
            comment_lines.append(f"・メモ: {inputs.notes}")

        self.comment_text.delete("1.0", tk.END)
        self.comment_text.insert(tk.END, "\n".join(comment_lines))

    def run_sensitivity(self) -> None:
        try:
            inputs = self.read_inputs()
            result = DCFCalculator.calculate(inputs)
            self.show_result(inputs, result)

            growth_rates = [
                inputs.growth_rate - 0.02,
                inputs.growth_rate - 0.01,
                inputs.growth_rate,
                inputs.growth_rate + 0.01,
                inputs.growth_rate + 0.02,
            ]
            discount_rates = [
                inputs.discount_rate - 0.02,
                inputs.discount_rate - 0.01,
                inputs.discount_rate,
                inputs.discount_rate + 0.01,
                inputs.discount_rate + 0.02,
            ]
            table = DCFCalculator.sensitivity_analysis(inputs, growth_rates, discount_rates)

            self.sensitivity_text.delete("1.0", tk.END)
            self.sensitivity_text.insert(tk.END, "成長率と割引率を少しずつ動かしたときの1株あたり内在価値\n")
            self.sensitivity_text.insert(tk.END, "-" * 72 + "\n")
            for g, r, value in table:
                self.sensitivity_text.insert(
                    tk.END,
                    f"成長率 {g:.2%} / 割引率 {r:.2%} -> {self.format_yen(value)}\n",
                )
        except Exception as e:
            messagebox.showerror("エラー", str(e))

    def save_current(self) -> None:
        try:
            inputs = self.read_inputs()
            self.repo.upsert(inputs)
            self.refresh_watchlist(select_name=inputs.company_name)
            messagebox.showinfo("保存完了", f"{inputs.company_name} を保存 / 更新しました。")
        except Exception as e:
            messagebox.showerror("保存エラー", str(e))

    def refresh_watchlist(self, select_name: str | None = None) -> None:
        self.watchlist.delete(0, tk.END)
        items = self.repo.load_all()
        target_index = None
        for i, item in enumerate(items):
            self.watchlist.insert(tk.END, item.company_name)
            if select_name is not None and item.company_name == select_name:
                target_index = i
        if target_index is not None:
            self.watchlist.selection_clear(0, tk.END)
            self.watchlist.selection_set(target_index)
            self.watchlist.activate(target_index)

    def load_selected(self, event=None) -> None:
        selection = self.watchlist.curselection()
        if not selection:
            return
        company_name = self.watchlist.get(selection[0])
        item = next((x for x in self.repo.load_all() if x.company_name == company_name), None)
        if item is None:
            return

        self.entries["company_name"].set(item.company_name)
        self.entries["current_fcf"].set(str(item.current_fcf))
        self.entries["growth_years"].set(str(item.growth_years))
        self.entries["growth_rate"].set(str(item.growth_rate))
        self.entries["discount_rate"].set(str(item.discount_rate))
        self.entries["terminal_growth_rate"].set(str(item.terminal_growth_rate))
        self.entries["net_debt"].set(str(item.net_debt))
        self.entries["shares_outstanding"].set(str(item.shares_outstanding))
        self.entries["margin_of_safety"].set(str(item.margin_of_safety))
        self.entries["current_price"].set(str(item.current_price))
        self.notes_text.delete("1.0", tk.END)
        self.notes_text.insert("1.0", item.notes)

        try:
            result = DCFCalculator.calculate(item)
            self.show_result(item, result)
        except Exception as e:
            messagebox.showerror("読込エラー", str(e))

    def delete_selected(self) -> None:
        selection = self.watchlist.curselection()
        if not selection:
            messagebox.showwarning("未選択", "削除する銘柄を選んでください。")
            return
        company_name = self.watchlist.get(selection[0])
        self.repo.delete(company_name)
        self.refresh_watchlist()
        messagebox.showinfo("削除完了", f"{company_name} を削除しました。")
