import os
import sys
import json
import customtkinter as ctk
from tkinter import messagebox, scrolledtext

# ------------------------------
# 配置文件路径
# ------------------------------
CONFIG_FILE = os.path.join(os.path.dirname(__file__), "tasks_config.json")

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

class HoverTaskNote:
    def __init__(self):
        self.tasks = []
        self.current_font_size = 12
        self.is_visible = False

        # ---------- 拖动属性 ----------
        self.drag_threshold = 5
        self.dragging = False
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.drag_start_window_x = 0
        self.drag_start_window_y = 0

        # ---------- 窗口拖动属性 ----------
        self.dragging_window = False   # 是否正在拖动标题栏

        # ---------- 调整大小属性 ----------
        self.resizing = False
        self.resize_edge = None
        self.resize_start_x = 0
        self.resize_start_y = 0
        self.resize_start_width = 0
        self.resize_start_height = 0
        self.resize_start_root_x = 0
        self.resize_start_root_y = 0

        # 加载配置（包括窗口大小和位置）
        self.load_config()
        
        # 是否正在添加/编辑任务
        self.adding_task = False   

        # 主窗口
        self.root = ctk.CTk()
        self.root.title("")
        # 应用保存的尺寸和位置
        saved_width = self.config.get("window_width", 380)
        saved_height = self.config.get("window_height", 500)
        saved_x = self.config.get("window_x")
        saved_y = self.config.get("window_y")
        if saved_x is not None and saved_y is not None:
            self.root.geometry(f"{saved_width}x{saved_height}+{saved_x}+{saved_y}")
        else:
            screen_width = self.root.winfo_screenwidth()
            screen_height = self.root.winfo_screenheight()
            default_x = screen_width - 400
            default_y = screen_height - 550
            self.root.geometry(f"{saved_width}x{saved_height}+{default_x}+{default_y}")

        # 无边框 + 透明效果
        self.root.overrideredirect(True)
        self.root.attributes('-alpha', 0.98)
        self.root.attributes('-topmost', True)

        # 主框架
        self.main_frame = ctk.CTkFrame(self.root, corner_radius=15)
        self.main_frame.pack(fill="both", expand=True, padx=2, pady=2)

        # 自定义标题栏
        self.title_bar_frame = ctk.CTkFrame(self.main_frame, height=35, corner_radius=0, fg_color="transparent")
        self.title_bar_frame.pack(fill="x", padx=10, pady=(5, 0))

        title_label = ctk.CTkLabel(self.title_bar_frame, text="📝 任务记事本", font=ctk.CTkFont(size=14, weight="bold"))
        title_label.pack(side="left", padx=5)

        close_btn = ctk.CTkButton(self.title_bar_frame, text="✕", width=30, height=30, fg_color="transparent", hover_color="#333333", command=self.on_close)
        close_btn.pack(side="right", padx=2)

        min_btn = ctk.CTkButton(self.title_bar_frame, text="−", width=30, height=30, fg_color="transparent", hover_color="#333333", command=self.hide_window)
        min_btn.pack(side="right", padx=2)

        # 绑定标题栏拖动
        self.title_bar_frame.bind("<Button-1>", self.start_move)
        self.title_bar_frame.bind("<B1-Motion>", self.on_move)
        self.title_bar_frame.bind("<ButtonRelease-1>", self.stop_move)

        # ---------- 四边拖拽支持 ----------
        self.root.bind("<Motion>", self.on_mouse_move)
        self.root.bind("<Button-1>", self.on_left_button_down)
        self.root.bind("<B1-Motion>", self.on_left_button_drag)
        self.root.bind("<ButtonRelease-1>", self.on_left_button_up)

        # 任务列表区域
        self.create_task_list_area()
        self.create_button_area()
        self.create_font_area()
        self.create_autostart_area()

        # 状态栏
        self.status_label = ctk.CTkLabel(self.main_frame, text=f"任务数量: {len(self.tasks)} / 10", font=ctk.CTkFont(size=10))
        self.status_label.pack(side="bottom", pady=5)

        self.update_task_list()
        self.root.withdraw()

        # 创建触发区域
        self.create_trigger_area()

        # 鼠标离开主窗口时自动隐藏（但拖动/调整大小时除外）
        self.root.bind("<Leave>", self.on_mouse_leave)

        self.root.mainloop()

    # ------------------------------ 四边拖拽相关方法 ------------------------------
    def get_resize_edge(self, x, y):
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        margin = 8

        if y < margin:
            if x < margin:
                return 'top-left'
            if x > width - margin:
                return 'top-right'
            return 'top'

        if y > height - margin:
            if x < margin:
                return 'bottom-left'
            if x > width - margin:
                return 'bottom-right'
            return 'bottom'

        if x < margin:
            return 'left'
        if x > width - margin:
            return 'right'

        title_bar_height = self.title_bar_frame.winfo_height()
        if y < title_bar_height + 10:
            return None

        return None

    def set_cursor_for_edge(self, edge):
        if edge is None:
            self.root.config(cursor="")
        elif edge in ('top', 'bottom'):
            self.root.config(cursor="sb_v_double_arrow")
        elif edge in ('left', 'right'):
            self.root.config(cursor="sb_h_double_arrow")
        elif edge in ('top-left', 'bottom-right'):
            self.root.config(cursor="size_nw_se")
        elif edge in ('top-right', 'bottom-left'):
            self.root.config(cursor="size_ne_sw")

    def on_mouse_move(self, event):
        if self.resizing:
            return
        edge = self.get_resize_edge(event.x, event.y)
        self.set_cursor_for_edge(edge)

    def on_left_button_down(self, event):
        edge = self.get_resize_edge(event.x, event.y)
        if edge:
            self.resizing = True
            self.resize_edge = edge
            self.resize_start_x = event.x_root
            self.resize_start_y = event.y_root
            self.resize_start_width = self.root.winfo_width()
            self.resize_start_height = self.root.winfo_height()
            self.resize_start_root_x = self.root.winfo_x()
            self.resize_start_root_y = self.root.winfo_y()
            return "break"

    def on_left_button_drag(self, event):
        if not self.resizing:
            return
        dx = event.x_root - self.resize_start_x
        dy = event.y_root - self.resize_start_y

        new_width = self.resize_start_width
        new_height = self.resize_start_height
        new_x = self.resize_start_root_x
        new_y = self.resize_start_root_y

        edge = self.resize_edge
        min_w, min_h = 300, 200

        if 'left' in edge:
            new_w = self.resize_start_width - dx
            if new_w >= min_w:
                new_width = new_w
                new_x = self.resize_start_root_x + dx
        if 'right' in edge:
            new_w = self.resize_start_width + dx
            if new_w >= min_w:
                new_width = new_w
        if 'top' in edge:
            new_h = self.resize_start_height - dy
            if new_h >= min_h:
                new_height = new_h
                new_y = self.resize_start_root_y + dy
        if 'bottom' in edge:
            new_h = self.resize_start_height + dy
            if new_h >= min_h:
                new_height = new_h

        self.root.geometry(f"{new_width}x{new_height}+{new_x}+{new_y}")

    def on_left_button_up(self, event):
        if self.resizing:
            self.resizing = False
            self.resize_edge = None
            self.save_config()
            self.set_cursor_for_edge(self.get_resize_edge(event.x, event.y))

    # ------------------------------ 窗口拖动 ------------------------------
    def start_move(self, event):
        self.dragging_window = True
        self.x = event.x
        self.y = event.y

    def on_move(self, event):
        deltax = event.x - self.x
        deltay = event.y - self.y
        x = self.root.winfo_x() + deltax
        y = self.root.winfo_y() + deltay
        self.root.geometry(f"+{x}+{y}")

    def stop_move(self, event):
        self.dragging_window = False
        self.save_config()

    # ------------------------------ 触发条相关方法 ------------------------------
    def create_trigger_area(self):
        self.trigger = ctk.CTkToplevel(self.root)
        self.trigger.title("")
        self.trigger.geometry("60x30")
        screen_width = self.trigger.winfo_screenwidth()
        screen_height = self.trigger.winfo_screenheight()
        x = screen_width - 60
        y = screen_height - 30 - 10
        self.trigger.geometry(f"60x30+{x}+{y}")

        self.trigger.overrideredirect(True)
        self.trigger.attributes('-topmost', True)
        self.trigger.lift()

        trigger_frame = ctk.CTkFrame(self.trigger, corner_radius=10, fg_color="#2b2b2b")
        trigger_frame.pack(fill="both", expand=True)

        hint_label = ctk.CTkLabel(trigger_frame, text="📋", font=ctk.CTkFont(size=16), text_color="#ffffff")
        hint_label.pack(expand=True)

        # 拖动逻辑（图标拖动）
        def on_press(event):
            self.dragging = False
            self.drag_start_x = event.x_root
            self.drag_start_y = event.y_root
            self.drag_start_window_x = self.trigger.winfo_x()
            self.drag_start_window_y = self.trigger.winfo_y()
            self.press_time = event.time

        def on_drag(event):
            dx = event.x_root - self.drag_start_x
            dy = event.y_root - self.drag_start_y
            if abs(dx) > self.drag_threshold or abs(dy) > self.drag_threshold:
                self.dragging = True
                new_x = self.drag_start_window_x + dx
                new_y = self.drag_start_window_y + dy
                self.trigger.geometry(f"60x30+{new_x}+{new_y}")

        def on_release(event):
            duration = event.time - self.press_time
            if not self.dragging and duration < 200:
                self.show_window()
            self.dragging = False

        hint_label.bind("<Button-1>", on_press)
        hint_label.bind("<B1-Motion>", on_drag)
        hint_label.bind("<ButtonRelease-1>", on_release)
        trigger_frame.bind("<Button-1>", on_press)
        trigger_frame.bind("<B1-Motion>", on_drag)
        trigger_frame.bind("<ButtonRelease-1>", on_release)

        self.trigger.bind("<Enter>", self.show_window)
        trigger_frame.bind("<Enter>", self.show_window)
        hint_label.bind("<Enter>", self.show_window)

        self.trigger.protocol("WM_DELETE_WINDOW", self.on_close)

    def show_window(self, event=None):
        if not self.is_visible:
            self.root.deiconify()
            self.root.lift()
            self.is_visible = True

    def hide_window(self, event=None):
        if self.is_visible:
            self.root.withdraw()
            self.is_visible = False

    def on_mouse_leave(self, event):
        if self.adding_task:
            return
        if self.dragging_window or self.resizing:
            return
        x = self.root.winfo_pointerx()
        y = self.root.winfo_pointery()
        root_x = self.root.winfo_x()
        root_y = self.root.winfo_y()
        root_width = self.root.winfo_width()
        root_height = self.root.winfo_height()
        if not (root_x <= x <= root_x + root_width and root_y <= y <= root_y + root_height):
            self.hide_window()

    # ------------------------------ 界面组件 ------------------------------
    def create_task_list_area(self):
        list_frame = ctk.CTkFrame(self.main_frame)
        list_frame.pack(fill="both", expand=True, padx=10, pady=(5, 5))
        self.scroll_frame = ctk.CTkScrollableFrame(list_frame, label_text="任务列表")
        self.scroll_frame.pack(fill="both", expand=True)
        self.task_labels = []

    def update_task_list(self):
        for label in self.task_labels:
            label.destroy()
        self.task_labels.clear()

        for i, task in enumerate(self.tasks):
            task_frame = ctk.CTkFrame(self.scroll_frame, corner_radius=8)
            task_frame.pack(fill="x", padx=5, pady=3)

            task_text = ctk.CTkTextbox(task_frame, height=60, font=ctk.CTkFont(size=self.current_font_size, weight="bold"), wrap="word")
            task_text.insert("1.0", task)
            task_text.configure(state="disabled")
            task_text.pack(side="left", fill="both", expand=True, padx=5, pady=5)

            btn_frame = ctk.CTkFrame(task_frame, fg_color="transparent")
            btn_frame.pack(side="right", padx=5, pady=5)

            edit_btn = ctk.CTkButton(btn_frame, text="编辑", width=50, height=30, command=lambda idx=i: self.edit_task(idx))
            edit_btn.pack(pady=2)

            del_btn = ctk.CTkButton(btn_frame, text="删除", width=50, height=30, fg_color="#8B0000", hover_color="#5a0000", command=lambda idx=i: self.delete_task(idx))
            del_btn.pack(pady=2)

            self.task_labels.append(task_frame)

        self.status_label.configure(text=f"任务数量: {len(self.tasks)} / 10")

    def create_button_area(self):
        btn_frame = ctk.CTkFrame(self.main_frame)
        btn_frame.pack(fill="x", padx=10, pady=5)
        add_btn = ctk.CTkButton(btn_frame, text="➕ 添加任务", command=self.add_task, font=ctk.CTkFont(size=13, weight="bold"))
        add_btn.pack(side="left", expand=True, fill="x", padx=2)

    def create_font_area(self):
        font_frame = ctk.CTkFrame(self.main_frame)
        font_frame.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(font_frame, text="字体大小:", font=ctk.CTkFont(size=12)).pack(side="left", padx=5)

        self.font_size_var = ctk.IntVar(value=self.current_font_size)

        def on_font_change(value):
            self.current_font_size = int(value)
            self.save_config()
            self.update_task_list()

        font_slider = ctk.CTkSlider(font_frame, from_=8, to=28, number_of_steps=20, variable=self.font_size_var, command=on_font_change)
        font_slider.pack(side="left", fill="x", expand=True, padx=5)

        size_label = ctk.CTkLabel(font_frame, textvariable=self.font_size_var, width=30)
        size_label.pack(side="right", padx=5)

    def create_autostart_area(self):
        autostart_frame = ctk.CTkFrame(self.main_frame)
        autostart_frame.pack(fill="x", padx=10, pady=5)
        self.autostart_var = ctk.BooleanVar(value=self.check_autostart())

        def toggle_autostart():
            if self.autostart_var.get():
                self.set_autostart(True)
            else:
                self.set_autostart(False)

        chk = ctk.CTkCheckBox(autostart_frame, text="开机自动启动", variable=self.autostart_var, command=toggle_autostart)
        chk.pack(side="left", padx=5)

    # ------------------------------ 任务操作 ------------------------------
    def add_task(self):
        if len(self.tasks) >= 10:
            messagebox.showwarning("警告", "最多只能添加10个任务！")
            return

        self.adding_task = True

        root_x = self.root.winfo_x()
        root_y = self.root.winfo_y()
        root_width = self.root.winfo_width()
        root_height = self.root.winfo_height()

        dialog = ctk.CTkToplevel(self.root)
        dialog.title("添加任务")
        dlg_width = 500
        dlg_height = 400
        dialog.geometry(f"{dlg_width}x{dlg_height}")

        screen_width = dialog.winfo_screenwidth()
        screen_height = dialog.winfo_screenheight()
        x_pos = root_x + root_width + 10
        y_pos = root_y
        if x_pos + dlg_width > screen_width:
            x_pos = root_x - dlg_width - 10
            if x_pos < 0:
                x_pos = root_x
                y_pos = root_y + root_height + 10
                if y_pos + dlg_height > screen_height:
                    x_pos = (screen_width - dlg_width) // 2
                    y_pos = (screen_height - dlg_height) // 2
        if y_pos + dlg_height > screen_height:
            y_pos = max(0, screen_height - dlg_height - 10)
        if y_pos < 0:
            y_pos = 10

        dialog.geometry(f"{dlg_width}x{dlg_height}+{x_pos}+{y_pos}")
        dialog.attributes('-topmost', True)
        dialog.minsize(400, 300)

        dialog.grid_rowconfigure(0, weight=1)
        dialog.grid_columnconfigure(0, weight=1)

        text_area = scrolledtext.ScrolledText(
            dialog, wrap="word",
            bg="#1e1e1e", fg="white", insertbackground="white",
            font=("SimHei", self.current_font_size)
        )
        text_area.grid(row=0, column=0, padx=10, pady=(10, 5), sticky="nsew")
        text_area.focus_set()

        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="ew")
        btn_frame.grid_columnconfigure(0, weight=1)
        btn_frame.grid_columnconfigure(1, weight=1)

        save_btn = ctk.CTkButton(btn_frame, text="保存", command=lambda: self._save_task(dialog, text_area))
        save_btn.grid(row=0, column=0, padx=5, pady=5, sticky="ew")

        cancel_btn = ctk.CTkButton(btn_frame, text="取消", command=lambda: self._cancel_task(dialog))
        cancel_btn.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        dialog.protocol("WM_DELETE_WINDOW", lambda: self._cancel_task(dialog))

    def edit_task(self, index):
        self.adding_task = True

        root_x = self.root.winfo_x()
        root_y = self.root.winfo_y()
        root_width = self.root.winfo_width()
        root_height = self.root.winfo_height()

        dialog = ctk.CTkToplevel(self.root)
        dialog.title("编辑任务")
        dlg_width = 500
        dlg_height = 400
        dialog.geometry(f"{dlg_width}x{dlg_height}")

        screen_width = dialog.winfo_screenwidth()
        screen_height = dialog.winfo_screenheight()
        x_pos = root_x + root_width + 10
        y_pos = root_y
        if x_pos + dlg_width > screen_width:
            x_pos = root_x - dlg_width - 10
            if x_pos < 0:
                x_pos = root_x
                y_pos = root_y + root_height + 10
                if y_pos + dlg_height > screen_height:
                    x_pos = (screen_width - dlg_width) // 2
                    y_pos = (screen_height - dlg_height) // 2
        if y_pos + dlg_height > screen_height:
            y_pos = max(0, screen_height - dlg_height - 10)
        if y_pos < 0:
            y_pos = 10

        dialog.geometry(f"{dlg_width}x{dlg_height}+{x_pos}+{y_pos}")
        dialog.attributes('-topmost', True)
        dialog.minsize(400, 300)

        dialog.grid_rowconfigure(0, weight=1)
        dialog.grid_columnconfigure(0, weight=1)

        text_area = scrolledtext.ScrolledText(
            dialog, wrap="word",
            bg="#1e1e1e", fg="white", insertbackground="white",
            font=("SimHei", self.current_font_size)
        )
        text_area.grid(row=0, column=0, padx=10, pady=(10, 5), sticky="nsew")
        text_area.insert("1.0", self.tasks[index])
        text_area.focus_set()

        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="ew")
        btn_frame.grid_columnconfigure(0, weight=1)
        btn_frame.grid_columnconfigure(1, weight=1)

        save_btn = ctk.CTkButton(btn_frame, text="更新", command=lambda: self._update_task(dialog, text_area, index))
        save_btn.grid(row=0, column=0, padx=5, pady=5, sticky="ew")

        cancel_btn = ctk.CTkButton(btn_frame, text="取消", command=lambda: self._cancel_task(dialog))
        cancel_btn.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        dialog.protocol("WM_DELETE_WINDOW", lambda: self._cancel_task(dialog))

    def _save_task(self, dialog, text_area):
        content = text_area.get("1.0", "end-1c").strip()
        if content:
            self.tasks.append(content)
            self.update_task_list()
            self.save_config()
            self.adding_task = False
            dialog.destroy()
        else:
            messagebox.showwarning("提示", "任务内容不能为空")

    def _update_task(self, dialog, text_area, index):
        new_content = text_area.get("1.0", "end-1c").strip()
        if new_content:
            self.tasks[index] = new_content
            self.update_task_list()
            self.save_config()
            self.adding_task = False
            dialog.destroy()
        else:
            messagebox.showwarning("提示", "任务内容不能为空")

    def _cancel_task(self, dialog):
        self.adding_task = False
        dialog.destroy()

    def delete_task(self, index):
        if messagebox.askyesno("确认", "确定要删除这个任务吗？"):
            del self.tasks[index]
            self.update_task_list()
            self.save_config()

    # ------------------------------ 配置保存与加载 ------------------------------
    def save_config(self):
        data = {
            "tasks": self.tasks,
            "font_size": self.current_font_size,
            "window_width": self.root.winfo_width(),
            "window_height": self.root.winfo_height(),
            "window_x": self.root.winfo_x(),
            "window_y": self.root.winfo_y()
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存失败：{e}")

    def load_config(self):
        self.config = {}
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    self.config = json.load(f)
                self.tasks = self.config.get("tasks", [])[:10]
                self.current_font_size = self.config.get("font_size", 12)
            except:
                self.tasks = []
        else:
            self.tasks = []

    def set_autostart(self, enable):
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        key_name = "HoverTaskNote"
        script_path = os.path.abspath(sys.argv[0])
        pythonw_path = sys.executable.replace("python.exe", "pythonw.exe")
        command = f'"{pythonw_path}" "{script_path}"'
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_WRITE)
            if enable:
                winreg.SetValueEx(key, key_name, 0, winreg.REG_SZ, command)
            else:
                try:
                    winreg.DeleteValue(key, key_name)
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
        except Exception as e:
            messagebox.showerror("错误", f"设置开机启动失败：{e}")

    def check_autostart(self):
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        key_name = "HoverTaskNote"
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ)
            try:
                winreg.QueryValueEx(key, key_name)
                winreg.CloseKey(key)
                return True
            except FileNotFoundError:
                winreg.CloseKey(key)
                return False
        except:
            return False

    def on_close(self):
        self.save_config()
        self.root.quit()
        self.root.destroy()
        sys.exit(0)


if __name__ == "__main__":
    try:
        app = HoverTaskNote()
    except Exception as e:
        import traceback
        traceback.print_exc()
        input("按回车键退出...")