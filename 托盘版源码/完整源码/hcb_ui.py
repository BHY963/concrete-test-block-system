'''
混凝土试块留置系统 - 主UI界面
现代扁平蓝白风格，基于 ttkbootstrap
'''

import os
import sys
import threading
import tkinter as tk
from tkinter import messagebox, filedialog
from datetime import (datetime, date, timedelta)
import tkinter.ttk as std_ttk
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
import hcb_db
import hcb_core
_CN_MONTHS = ['一月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '十一月', '十二月']
_CN_WEEKDAYS = ['一', '二', '三', '四', '五', '六', '日']

def _patch_calendar_month_chinese():
    '''把 ttkbootstrap 日期选择弹层的月份标题与星期表头改为中文。'''

    try:
        from ttkbootstrap.dialogs.datepicker import DatePickerDialog
        def _set_title_cn(self):
            month = _CN_MONTHS[self.date.month - 1]
            self.titlevar.set(f'{month!s} {self.date.strftime('%Y')!s}')

        def _header_columns_cn(self):
            weekdays = list(_CN_WEEKDAYS)
            return weekdays[self.first_weekday:] + weekdays[:self.first_weekday]

        DatePickerDialog._set_title = _set_title_cn
        DatePickerDialog._header_columns = _header_columns_cn
        return
    except Exception:
        return

_patch_calendar_month_chinese()
if getattr(sys, 'frozen', False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

def _tong_offset_from(mode):
    '''「同养记录设置」的开始日期相对取样日期的偏移（当天=0，次日=1）'''

    return 1 if str(mode or '').strip() == hcb_core.TONG_START_NEXT_DAY else 0

def _tong_start_from(sample, mode):
    '''按「同养记录设置」把取样日期换算成同养记录的开始日期'''

    return sample + timedelta(days=_tong_offset_from(mode))

def _block_label(records, bid):
    '''试块显示文字：工程部位 + 取样日期（不含试块ID编号）'''

    for r in records or []:
        if str(r.get('id', '')).strip() != str(bid).strip():
            continue
        part = str(r.get('工程部位', '') or '').strip()
        sdate = str(r.get('取样日期', '') or '').strip()
        return ' '.join([x for x in (part, sdate) if x]) or '未命名试块'
    return '未命名试块'

THEME_DARK_NAME = 'bootstrap-dark'
THEME_LIGHT_NAME = 'bootstrap-light'
GRID_LINE_DARK = '#5b636b'
GRID_LINE_LIGHT = '#c3c9cf'
ROW_ODD_DARK = '#262b31'
ROW_EVEN_DARK = '#2b3138'
ROW_ODD_LIGHT = '#f5f7f9'
ROW_EVEN_LIGHT = '#ffffff'

class TableGridOverlay:
    '''在 ttk.Treeview 之上叠加 1px 行列分隔线，使表格呈现清晰的界限。
    不改动 Treeview 自身逻辑，仅按行列位置叠加细线；随滚动、缩放、数据变化重绘。'''

    def __init__(self, tree, is_dark):
        self.tree = tree
        self._vlines = []
        self._hlines = []
        self._pending = None
        self.set_theme(is_dark)
        tree.bind('<Configure>', self._schedule, add='+')
        tree.bind('<MouseWheel>', self._schedule, add='+')
        tree.bind('<Expose>', self._schedule, add='+')
        tree.bind('<<TreeviewSelect>>', self._schedule, add='+')
        tree.bind('<ButtonRelease-1>', self._schedule, add='+')

    def set_theme(self, is_dark):
        if is_dark:
            self.color = GRID_LINE_DARK
            return
        self.color = GRID_LINE_LIGHT

    def refresh(self):
        self._schedule()

    def _schedule(self, *_):
        try:
            top = self.tree.winfo_toplevel()
        except Exception:
            return
        if self._pending:
            try:
                top.after_cancel(self._pending)
            except Exception:
                pass
        self._pending = top.after(15, self._draw)

    def _pool(self, pool, n):
        while len(pool) < n:
            pool.append(tk.Frame(self.tree.master, bd=0, highlightthickness=0))
        for i, f in enumerate(pool):
            if i >= n:
                f.place_forget()
        return pool

    def _draw(self):
        self._pending = None
        t = self.tree
        try:
            if not t.winfo_ismapped():
                return
            cols = list(t['columns'])
            kids = t.get_children()
            tw, th = t.winfo_width(), t.winfo_height()
            if not cols or tw <= 1 or th <= 1:
                return
        except Exception:
            return
        try:
            widths = [t.column(c, 'width') for c in cols]
            x0 = y0 = h0 = None
            if kids:
                bb = t.bbox(kids[0], cols[0])
                if bb and bb[2]:
                    x0, y0, _, h0 = bb
            if x0 is None:
                x0, y0, h0 = 0, 0, 26
            xs = [x0]
            for w in widths:
                xs.append(xs[-1] + w)
            vp = self._pool(self._vlines, len(xs))
            for i, x in enumerate(xs):
                f = vp[i]
                if -1 <= x <= tw:
                    f.configure(bg=self.color)
                    f.place(x=int(x), y=0, width=1, height=th)
                    f.lift()
            ys = []
            lastb = None
            for k in kids:
                bb = t.bbox(k, cols[0])
                if not bb:
                    continue
                if bb[3]:
                    if -h0 <= bb[1] <= th:
                        ys.append(bb[1])
                    lastb = bb
            if lastb is not None:
                ys.append(lastb[1] + lastb[3])
            ys = sorted(set((y for y in ys if y is not None)))
            if y0 and (not ys or ys[0] != y0):
                ys.insert(0, y0)
            hp = self._pool(self._hlines, len(ys))
            for i, y in enumerate(ys):
                f = hp[i]
                if 0 <= y <= th:
                    f.configure(bg=self.color)
                    f.place(x=0, y=int(y), width=tw, height=1)
                    f.lift()
            return
        except Exception:
            return


class HCBApp:
    '''主应用窗口'''

    def __init__(self):
        self.config = hcb_core.read_ini()
        self._is_dark = self.config.get('界面主题', hcb_core.THEME_DARK) != hcb_core.THEME_LIGHT
        self.root = ttk.Window(title='混凝土试块留置系统 V3.0', themename=THEME_DARK_NAME if self._is_dark else THEME_LIGHT_NAME, size=(1280, 800), minsize=(1000, 600))
        self._apply_table_style()
        self.db_path = hcb_core.get_db_path(self.config)
        self.city = self.config.get('地区', '北京')
        self.tong_start = self.config.get('同养开始', hcb_core.TONG_START_SAME_DAY)
        self._auto_email_day = ''
        self.schema_msg = ''
        try:
            _ok, _msg = hcb_db.ensure_schema_once(self.db_path)
            if not _ok:
                self.schema_msg = _msg
        except Exception as _e:
            self.schema_msg = str(_e)
        self.all_records = []
        self.filtered_records = []
        self.tree_expanded = set()
        self._gcxx_iid_rid = {}
        self._skxx_iid_rid = {}
        self._build_menubar()
        self._build_main_layout()
        self._build_statusbar()
        self._init_table_overlays()
        self.root.after(80, self._apply_window_titlebar)
        self.root.after(100, self._refresh_data)
        self._start_auto_weather_update()
        self.root.after(1500, self._auto_check_expiry)
        self._start_daily_scheduler()

    def _build_menubar(self):
        '''自绘菜单栏：不用 root.config(menu=...)（那会创建 Win32 系统菜单栏，
        位于非客户区、由 OS 绘制白底，深色主题无法覆盖）。
        改为客户区内 tk.Menubutton + tk.Menu，按界面主题手动配色，消除顶部白带。
        注意：下拉菜单必须创建为对应菜单按钮的「子控件」，否则 Tk 的 tk::MbPost
        会因菜单不是按钮的后代而报 POST_NONCHILD 错误、点击无法弹出。'''

        self._menubar_frame = tk.Frame(self.root, bd=0, highlightthickness=0)
        self._menubar_frame.pack(side=TOP, fill=X)
        self._menu_buttons = []
        data_menu = self._add_menubutton('数据')
        data_menu.add_command(label='获取当天天气', command=self._action_get_weather)
        data_menu.add_command(label='自动更新历史+未来天气', command=(lambda: self._start_auto_weather_update(manual=True)))
        data_menu.add_command(label='检查到期试块', command=self._action_check_expiry)
        data_menu.add_separator()
        data_menu.add_command(label='导出试块记录(Excel)', command=(lambda: self._action_export('gcxx', 'xlsx')))
        data_menu.add_command(label='导出试块记录(CSV)', command=(lambda: self._action_export('gcxx', 'csv')))
        data_menu.add_command(label='导出同养记录(Excel)', command=(lambda: self._action_export('skxx', 'xlsx')))
        data_menu.add_command(label='导出同养记录(CSV)', command=(lambda: self._action_export('skxx', 'csv')))
        settings_menu = self._add_menubutton('设置')
        settings_menu.add_command(label='系统设置…', command=self._open_system_settings)
        settings_menu.add_separator()
        settings_menu.add_command(label='选择数据库文件', command=self._choose_database)
        settings_menu.add_command(label='新建数据库', command=self._create_database)
        settings_menu.add_separator()
        settings_menu.add_command(label='邮件提醒设置', command=self._open_email_settings)
        settings_menu.add_command(label='天气地区设置', command=self._open_city_settings)
        settings_menu.add_separator()
        settings_menu.add_command(label='设置开机自启动', command=self._setup_autostart)
        settings_menu.add_command(label='取消开机自启动', command=self._cancel_autostart)
        help_menu = self._add_menubutton('帮助')
        help_menu.add_command(label='关于', command=self._show_about)
        self._apply_menubar_colors()

    def _add_menubutton(self, label):
        '''创建菜单按钮，并把下拉菜单作为其子控件挂上（Tk 要求菜单须为按钮后代），
        单击时显式弹出；返回该菜单，便于随后继续添加菜单项。'''

        mb = tk.Menubutton(self._menubar_frame, text=label, bd=0, relief='flat', padx=12, pady=3, font=('微软雅黑', 10), cursor='hand2', activebackground='#3d8bfd', activeforeground='white')
        mb.pack(side=LEFT)
        menu = tk.Menu(mb, tearoff=False)
        mb.config(menu=menu)
        mb.bind('<Button-1>', (lambda e, m=menu, b=mb: self._popup_menu(b, m)))
        mb.bind('<ButtonRelease-1>', (lambda e: 'break'))
        self._menu_buttons.append((mb, menu))
        return menu

    def _popup_menu(self, mb, menu):
        '''单击菜单按钮时显式弹出下拉菜单，并阻止默认按下/释放逻辑把菜单立即收起'''

        try:
            menu.tk_popup(mb.winfo_rootx(), mb.winfo_rooty() + mb.winfo_height())
        except Exception:
            pass
        finally:
            try:
                menu.grab_release()
            except Exception:
                pass
        return 'break'

    def _apply_menubar_colors(self):
        '''菜单栏是 tk 控件，不随 ttk 主题变色，按界面主题手动着色'''

        _bg = '#212529' if self._is_dark else '#ffffff'
        _fg = '#f8f9fa' if self._is_dark else '#212529'
        _act = '#3d8bfd' if self._is_dark else '#0d6efd'
        try:
            self._menubar_frame.config(bg=_bg)
            for mb, menu in self._menu_buttons:
                mb.config(bg=_bg, fg=_fg, activebackground=_act, activeforeground='white')
                menu.config(bg=_bg, fg=_fg, activebackground=_act, activeforeground='white')
            return
        except Exception:
            return

    def _build_main_layout(self):
        main_paned = ttk.Panedwindow(self.root, orient=HORIZONTAL)
        main_paned.pack(fill=BOTH, expand=YES, padx=5, pady=5)
        left_frame = ttk.Frame(main_paned, width=280)
        main_paned.add(left_frame, weight=0)
        self._build_tree_panel(left_frame)
        right_frame = ttk.Frame(main_paned)
        main_paned.add(right_frame, weight=1)
        self._build_data_panel(right_frame)

    def _build_tree_panel(self, parent):
        ttk.Label(parent, text='工程导航', font=('微软雅黑', 12, 'bold'), bootstyle=PRIMARY).pack(anchor=W, padx=10, pady=(10, 5))
        search_frame = ttk.Frame(parent)
        search_frame.pack(fill=X, padx=10, pady=5)
        self.search_var = ttk.StringVar(value='搜索工程名称...')
        self._search_initialized = False
        self._search_active = False
        self.search_var.trace('w', self._on_search_change)
        search_entry = ttk.Entry(search_frame, textvariable=self.search_var, bootstyle=PRIMARY)
        search_entry.pack(side=LEFT, fill=X, expand=YES)
        search_entry.bind('<FocusIn>', (lambda e: self._on_search_focus_in()))
        search_entry.bind('<FocusOut>', (lambda e: self._on_search_focus_out()))
        tree_frame = ttk.Frame(parent)
        tree_frame.pack(fill=BOTH, expand=YES, padx=10, pady=5)
        self.tree = ttk.Treeview(tree_frame, columns=('count',), show='tree', bootstyle=PRIMARY, style='HCB.Treeview')
        self.tree.heading('#0', text='工程名称')
        self.tree.column('#0', width=200)
        self.tree.column('count', width=50, anchor=CENTER)
        self.tree.heading('count', text='试块数')
        tree_scroll = ttk.Scrollbar(tree_frame, orient=VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)
        self.tree.pack(side=LEFT, fill=BOTH, expand=YES)
        tree_scroll.pack(side=RIGHT, fill=Y)
        self.tree.bind('<<TreeviewSelect>>', self._on_tree_select)
        alert_frame = ttk.Labelframe(parent, text='到期提醒', padding=10)
        alert_frame.pack(fill=X, padx=10, pady=10)
        self.alert_label = ttk.Label(alert_frame, text='点击菜单[数据]-[检查到期试块]', wraplength=200, font=('微软雅黑', 9))
        self.alert_label.pack(anchor=W)
        self.alert_btn = ttk.Button(alert_frame, text='立即检查', command=self._action_check_expiry, bootstyle=WARNING)
        self.alert_btn.pack(fill=X, pady=(5, 0))

    def _build_data_panel(self, parent):
        toolbar = ttk.Frame(parent)
        toolbar.pack(fill=X, padx=10, pady=(10, 5))
        ttk.Button(toolbar, text='+ 新增试块', command=self._open_add_dialog, bootstyle=SUCCESS).pack(side=LEFT, padx=(0, 5))
        ttk.Button(toolbar, text='修改', command=self._open_edit_dialog, bootstyle=INFO).pack(side=LEFT, padx=5)
        ttk.Button(toolbar, text='删除', command=self._action_delete, bootstyle=DANGER).pack(side=LEFT, padx=5)
        ttk.Separator(toolbar, orient=VERTICAL).pack(side=LEFT, fill=Y, padx=10)
        ttk.Button(toolbar, text='标养委托', command=(lambda: self._mark_entrust('标养')), bootstyle=PRIMARY).pack(side=LEFT, padx=5)
        ttk.Button(toolbar, text='同养委托', command=(lambda: self._mark_entrust('同养')), bootstyle=PRIMARY).pack(side=LEFT, padx=5)
        notebook = ttk.Notebook(parent, bootstyle=PRIMARY)
        notebook.pack(fill=BOTH, expand=YES, padx=10, pady=5)
        self.notebook = notebook
        tab1 = ttk.Frame(notebook)
        notebook.add(tab1, text='试块列表')
        self._build_gcxx_tab(tab1)
        tab2 = ttk.Frame(notebook)
        notebook.add(tab2, text='同养记录')
        self.skxx_tab = tab2
        self._build_skxx_tab(tab2)
        tab3 = ttk.Frame(notebook)
        notebook.add(tab3, text='到期汇总')
        self._build_expiry_tab(tab3)

    def _build_gcxx_tab(self, parent):
        table_frame = ttk.Frame(parent)
        table_frame.pack(fill=BOTH, expand=YES, padx=5, pady=5)
        columns = ('序号', '取样日期', '工程名称', '工程部位', '强度等级', '标养状态', '同养状态', '标养组数', '同养组数', '拆模组数', '标养委托日期', '同养委托日期', '剩余天数')
        self.gcxx_table = std_ttk.Treeview(table_frame, columns=columns, show='headings', selectmode='browse', style='HCB.Treeview')
        col_config = {'序号': {'width': 50, 'stretch': False, 'anchor': 'center'}, '取样日期': {'width': 100, 'stretch': False, 'anchor': 'center'}, '工程名称': {'width': 200, 'stretch': False, 'anchor': 'center'}, '工程部位': {'width': 200, 'stretch': False, 'anchor': 'center'}, '强度等级': {'width': 80, 'stretch': False, 'anchor': 'center'}, '标养状态': {'width': 80, 'stretch': False, 'anchor': 'center'}, '同养状态': {'width': 80, 'stretch': False, 'anchor': 'center'}, '标养组数': {'width': 70, 'stretch': False, 'anchor': 'center'}, '同养组数': {'width': 70, 'stretch': False, 'anchor': 'center'}, '拆模组数': {'width': 70, 'stretch': False, 'anchor': 'center'}, '标养委托日期': {'width': 100, 'stretch': False, 'anchor': 'center'}, '同养委托日期': {'width': 100, 'stretch': False, 'anchor': 'center'}, '剩余天数': {'width': 120, 'stretch': False, 'anchor': 'center'}}
        for col in columns:
            cfg = col_config[col]
            self.gcxx_table.heading(col, text=col, command=(lambda c=col: self._sort_tree(self.gcxx_table, c, False)))
            self.gcxx_table.column(col, width=cfg['width'], minwidth=40, stretch=cfg['stretch'], anchor=cfg['anchor'])
        vsb = std_ttk.Scrollbar(table_frame, orient=VERTICAL, command=(lambda *a: (self.gcxx_table.yview(*a), self._refresh_overlay('gcxx'))))
        hsb = std_ttk.Scrollbar(table_frame, orient=HORIZONTAL, command=(lambda *a: (self.gcxx_table.xview(*a), self._refresh_overlay('gcxx'))))
        self.gcxx_table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.gcxx_table.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)
        self.gcxx_table.bind('<Double-1>', self._on_table_double_click)
        self.gcxx_table.bind('<<TreeviewSelect>>', self._on_gcxx_select)
        self.gcxx_menu = tk.Menu(self.root, tearoff=False)
        self.gcxx_menu.add_command(label='查看该试块同养记录', command=self._jump_to_tongyang_record)
        self.gcxx_menu.add_command(label='导出该试块同养记录(Excel)', command=(lambda: self._export_selected_tongyang('xlsx')))
        self.gcxx_menu.add_command(label='导出该试块同养记录(CSV)', command=(lambda: self._export_selected_tongyang('csv')))
        self.gcxx_menu.add_separator()
        self.gcxx_menu.add_command(label='标记试块委托…', command=self._mark_entrust_selected)
        self.gcxx_table.bind('<Button-3>', self._on_gcxx_right_click)
        self._apply_gcxx_menu_colors()

    def _build_skxx_tab(self, parent):
        toolbar = ttk.Frame(parent)
        toolbar.pack(fill=X, padx=5, pady=5)
        ttk.Button(toolbar, text='获取当天天气', command=self._action_get_weather, bootstyle=INFO).pack(side=LEFT, padx=5)
        ttk.Button(toolbar, text='手动添加', command=self._open_add_temp_dialog, bootstyle=SUCCESS).pack(side=LEFT, padx=5)
        ttk.Label(toolbar, text='工程:').pack(side=LEFT, padx=(12, 2))
        self.proj_filter_var = ttk.StringVar(value='')
        self.proj_filter_cb = ttk.Combobox(toolbar, textvariable=self.proj_filter_var, values=[], state='readonly', width=20)
        self.proj_filter_cb.pack(side=LEFT, padx=5)
        self.proj_filter_cb.bind('<<ComboboxSelected>>', self._on_proj_filter)
        ttk.Label(toolbar, text='试块:').pack(side=LEFT, padx=(12, 2))
        self.block_filter_var = ttk.StringVar(value='')
        self.block_filter_cb = ttk.Combobox(toolbar, textvariable=self.block_filter_var, values=[], state='readonly', width=26)
        self.block_filter_cb.pack(side=LEFT, padx=5)
        self.block_filter_cb.bind('<<ComboboxSelected>>', self._on_block_filter)
        ttk.Button(toolbar, text='删除记录', command=self._action_delete_temp, bootstyle=DANGER).pack(side=LEFT, padx=5)
        self.weather_label = ttk.Label(parent, text='', font=('微软雅黑', 9), bootstyle=INFO)
        self.weather_label.pack(anchor=W, padx=10)
        table_frame = ttk.Frame(parent)
        table_frame.pack(fill=BOTH, expand=YES, padx=5, pady=5)
        columns = ('天数', '养护记录', '温度记录', '最高温度', '最低温度', '累计温度')
        self.skxx_table = std_ttk.Treeview(table_frame, columns=columns, show='headings', style='HCB.Treeview')
        col_config = {'天数': {'width': 50, 'stretch': False, 'anchor': 'center'}, '养护记录': {'width': 110, 'stretch': False, 'anchor': 'center'}, '温度记录': {'width': 90, 'stretch': False, 'anchor': 'center'}, '最高温度': {'width': 90, 'stretch': False, 'anchor': 'center'}, '最低温度': {'width': 90, 'stretch': False, 'anchor': 'center'}, '累计温度': {'width': 110, 'stretch': False, 'anchor': 'center'}}
        for col in columns:
            cfg = col_config[col]
            self.skxx_table.heading(col, text=col, command=(lambda c=col: self._sort_tree(self.skxx_table, c, False)))
            self.skxx_table.column(col, width=cfg['width'], minwidth=40, stretch=cfg['stretch'], anchor=cfg['anchor'])
        vsb = std_ttk.Scrollbar(table_frame, orient=VERTICAL, command=(lambda *a: (self.skxx_table.yview(*a), self._refresh_overlay('skxx'))))
        hsb = std_ttk.Scrollbar(table_frame, orient=HORIZONTAL, command=(lambda *a: (self.skxx_table.xview(*a), self._refresh_overlay('skxx'))))
        self.skxx_table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.skxx_table.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

    def _build_expiry_tab(self, parent):
        toolbar = ttk.Frame(parent)
        toolbar.pack(fill=X, padx=5, pady=5)
        ttk.Button(toolbar, text='刷新检测', command=self._action_check_expiry, bootstyle=WARNING).pack(side=LEFT, padx=5)
        ttk.Button(toolbar, text='发送邮件提醒', command=self._action_send_email, bootstyle=PRIMARY).pack(side=LEFT, padx=5)
        info_label = ttk.Label(parent, text='标养到期: 取样后28天 | 同养到期: 累计温度达600C·d 或 龄期达60天(满足任一即到期)', font=('微软雅黑', 9), bootstyle=SECONDARY)
        info_label.pack(anchor=W, padx=10, pady=5)
        table_frame = ttk.Frame(parent)
        table_frame.pack(fill=BOTH, expand=YES, padx=5, pady=5)
        columns = ('工程名称', '工程部位', '强度等级', '类型', '状态', '取样日期', '原因')
        self.expiry_table = std_ttk.Treeview(table_frame, columns=columns, show='headings', style='HCB.Treeview')
        col_config = {'工程名称': {'width': 150, 'stretch': True, 'anchor': 'w'}, '工程部位': {'width': 150, 'stretch': True, 'anchor': 'w'}, '强度等级': {'width': 80, 'stretch': False, 'anchor': 'center'}, '类型': {'width': 60, 'stretch': False, 'anchor': 'center'}, '状态': {'width': 100, 'stretch': False, 'anchor': 'center'}, '取样日期': {'width': 100, 'stretch': False, 'anchor': 'center'}, '原因': {'width': 200, 'stretch': True, 'anchor': 'w'}}
        for col in columns:
            cfg = col_config[col]
            self.expiry_table.heading(col, text=col, command=(lambda c=col: self._sort_tree(self.expiry_table, c, False)))
            self.expiry_table.column(col, width=cfg['width'], minwidth=40, stretch=cfg['stretch'], anchor=cfg['anchor'])
        vsb = std_ttk.Scrollbar(table_frame, orient=VERTICAL, command=(lambda *a: (self.expiry_table.yview(*a), self._refresh_overlay('expiry'))))
        hsb = std_ttk.Scrollbar(table_frame, orient=HORIZONTAL, command=(lambda *a: (self.expiry_table.xview(*a), self._refresh_overlay('expiry'))))
        self.expiry_table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.expiry_table.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

    def _build_statusbar(self):
        self.status_var = ttk.StringVar(value='就绪')
        statusbar = ttk.Label(self.root, textvariable=self.status_var, anchor=W, bootstyle=SECONDARY, padding=(10, 3))
        statusbar.pack(side=BOTTOM, fill=X)
        self.status_var.set(f'数据库: {os.path.basename(self.db_path)} | 地区: {self.city}')

    def _sort_tree(self, tree, col, reverse):
        '''点击表头排序'''

        data = [(tree.set(child, col), child) for child in tree.get_children('')]
        try:
            data.sort(key=(lambda t: float(t[0]) if t[0] not in (None, '') else -1), reverse=reverse)
        except (ValueError, TypeError):
            data.sort(key=(lambda t: str(t[0])), reverse=reverse)
        for idx, (_, item) in enumerate(data):
            tree.move(item, '', idx)
        tree.heading(col, command=(lambda: self._sort_tree(tree, col, not reverse)))

    def _refresh_data(self):
        '''刷新所有数据：数据库读取放到后台线程，主线程只负责渲染。
        原实现在主线程里同步调用VBS读库（每次数百毫秒甚至数秒），
        启动或刷新时窗口会长时间无响应；改为后台读取后界面始终保持可用。
        防重入：刷新过程中再次请求只标记待刷新，完成后自动补一次。'''

        if getattr(self, '_refreshing', False):
            self._refresh_pending = True
            return
        self._refreshing = True
        self._refresh_pending = False
        if not os.path.exists(self.db_path):
            self._refreshing = False
            self.status_var.set(f'数据库不存在: {self.db_path}')
            if messagebox.askyesno('数据库未找到', f'当前数据库文件不存在:\n{self.db_path}\n\n是否选择一个数据库文件?'):
                self._choose_database()
            return
        self.status_var.set('正在加载数据...')
        db_path = self.db_path
        def worker():
            payload = {'records': [], 'temps': [], 'err': None}
            try:
                payload['records'] = hcb_db.gcxx_select_all(db_path)
                payload['temps'] = hcb_db.skxx_select_all(db_path)
            except Exception as e:
                payload['err'] = e
            try:
                self.root.after(0, self._apply_refresh_data, payload)
            except Exception:
                return

        threading.Thread(target=worker, daemon=True).start()

    def _apply_refresh_data(self, payload):
        '''（主线程）渲染后台读取到的数据'''

        try:
            if payload.get('err') is not None:
                self.status_var.set(f"加载失败: {payload['err']}")
                return
            self.all_records = payload.get('records') or []
            self.all_temp_records = payload.get('temps') or []
            self._temp_index_built = False
            self.filtered_records = self.all_records[:]
            self._populate_tree(self.all_records)
            self._refresh_proj_filter_options()
            self._refresh_block_filter_options()
            self._rebuild_cum_map()
            self._populate_gcxx_table(self.filtered_records)
            self._on_block_filter(None)
            self._search_initialized = True
            _extra = ' | ' + self.schema_msg if getattr(self, 'schema_msg', '') else ''
            self.status_var.set(f'数据库: {os.path.basename(self.db_path)} | 地区: {self.city} | 试块: {len(self.all_records)}条 | 温度: {len(self.all_temp_records)}条' + _extra)
        except Exception as e:
            self.status_var.set(f'加载失败: {e}')
        finally:
            self._refreshing = False
            if getattr(self, '_refresh_pending', False):
                self._refresh_pending = False
                self.root.after(10, self._refresh_data)

    def _populate_tree(self, records):
        '''填充树形导航'''

        self.tree.delete(*self.tree.get_children())
        projects = {}
        for r in records:
            proj = r.get('工程名称', '未分类')
            if proj not in projects:
                projects[proj] = []
            projects[proj].append(r)
        for proj, recs in sorted(projects.items()):
            node = self.tree.insert('', 'end', text=proj, values=(len(recs),), open=False)

    def _populate_gcxx_table(self, records):
        '''填充试块列表表格：首列为「序号」，按取样日期先后排列、自 1 递增'''

        children = self.gcxx_table.get_children()
        if children:
            self.gcxx_table.delete(*children)
        self._gcxx_iid_rid = {}
        ordered = sorted(records, key=(lambda r: (str(r.get('取样日期', '') or ''), str(r.get('id', '') or ''))))
        for seq, r in enumerate(ordered, 1):
            iid = self.gcxx_table.insert('', 'end', values=(seq, r.get('取样日期', ''), r.get('工程名称', ''), r.get('工程部位', ''), r.get('强度等级', ''), self._status_text(r.get('标养状态', ''), r.get('标养委托日期', '')), self._status_text(r.get('同养状态', ''), r.get('同养委托日期', '')), r.get('标养组数', ''), r.get('同养组数', ''), r.get('拆模组数', ''), self._calc_biao_deadline(r), self._calc_tong_deadline(r), self._calc_remain_text(r)), tags=('row_odd',) if seq % 2 else ('row_even',))
            self._gcxx_iid_rid[iid] = r.get('id', '')
            continue
        self._refresh_overlay('gcxx')

    def _skxx_display_rows(self, records):
        '''按试块分组计算同养记录的显示行：天数自 1 起逐日递增、逐日累计温度；
        当累计温度达到 600C·d 或天数达到 60 天时停止累积（后续记录不再显示）。
        返回 [(天数, 记录字典, 累计温度), ...]'''

        out = []
        cum = {}
        day = {}
        for r in records:
            gid = str(r.get('试块ID', '') or '').strip() or '__shared__'
            if cum.get(gid, 0.0) >= 600 or day.get(gid, 0) >= 60:
                continue
            cum[gid] = cum.get(gid, 0.0) + float(r.get('温度记录', 0) or 0)
            day[gid] = day.get(gid, 0) + 1
            out.append((day[gid], r, round(cum[gid], 1)))
        return out

    def _populate_skxx_table(self, records):
        '''填充同条件养护记录表格：首列为「天数」（自 1 起），含逐日累计温度'''

        children = self.skxx_table.get_children()
        if children:
            self.skxx_table.delete(*children)
        self._skxx_iid_rid = {}
        for day_no, r, cum_val in self._skxx_display_rows(records):
            iid = self.skxx_table.insert('', 'end', values=(day_no, r.get('养护记录', ''), r.get('温度记录', 0), r.get('最高温度', 0), r.get('最低温度', 0), cum_val), tags=('row_odd',) if day_no % 2 else ('row_even',))
            self._skxx_iid_rid[iid] = r.get('id', '')
        self._refresh_overlay('skxx')

    def _populate_expiry_table(self, blocks):
        '''填充到期汇总表格'''

        children = self.expiry_table.get_children()
        if children:
            self.expiry_table.delete(*children)
        row_no = 0
        for b in blocks:
            for alert_type, due_date, days_left, cum_temp, reason in b['alerts']:
                row_no += 1
                if days_left < 0:
                    status = f'已过期{abs(days_left)}天'
                elif days_left == 0:
                    status = '今天到期'
                else:
                    status = f'还有{days_left}天到期'
                self.expiry_table.insert('', 'end', values=(b.get('project', ''), b.get('part', ''), b.get('grade', ''), alert_type, status, b.get('date', ''), reason or ''), tags=('row_odd',) if row_no % 2 else ('row_even',))
        self._refresh_overlay('expiry')

    def _calc_remain_text(self, r):
        '''计算试块标养/同养剩余天数显示文字（标养28天；同养60天或600C·d任一到）'''

        try:
            sample = datetime.strptime(r.get('取样日期', ''), '%Y-%m-%d').date()
        except Exception:
            return ''
        today = date.today()
        parts = []
        if r.get('标养状态', '') != '已委托':
            rem = (sample + timedelta(days=28) - today).days
            parts.append(f'标养{max(rem, 0)}天')
        if r.get('同养状态', '') != '已委托':
            start = _tong_start_from(sample, getattr(self, 'tong_start', hcb_core.TONG_START_SAME_DAY))
            days_rem = (start + timedelta(days=60) - today).days
            cum = self._cum_map.get(str(r.get('id', '')).strip(), {'temp': 0.0, 'days': 0})
            cum_temp = cum['temp']
            cum_days = cum['days']
            if cum_temp >= 600:
                temp_rem = 0
            elif cum_days > 0 and cum_temp > 0:
                temp_rem = int((600 - cum_temp) / (cum_temp / cum_days))
            else:
                temp_rem = None
            rem = days_rem if temp_rem is None else min(days_rem, temp_rem)
            parts.append(f'同养{max(rem, 0)}天')
        if parts:
            return ' '.join(parts)
        return '-'

    def _status_text(self, status, entrust_date):
        '''委托状态显示：已委托时显示实际委托日期，未委托仍显示未委托'''

        status = (status or '').strip()
        if status == '已委托':
            d = str(entrust_date or '').strip()
            if d:
                return d
            return '已委托'
        return status or '未委托'

    def _calc_biao_deadline(self, r):
        '''标养委托日期列=取样日期+28天的固定应送样日期'''

        try:
            sample = datetime.strptime(str(r.get('取样日期', '')).strip(), '%Y-%m-%d').date()
        except Exception:
            return ''
        return (sample + timedelta(days=28)).strftime('%Y-%m-%d')

    def _calc_tong_deadline(self, r):
        '''同养委托日期列：默认=取样日期+60天；累计温度达到600C*d 时显示达到600当天日期'''

        try:
            sample = datetime.strptime(str(r.get('取样日期', '')).strip(), '%Y-%m-%d').date()
        except Exception:
            return ''
        d600 = self._tong_600_date(r.get('id', ''), sample)
        if d600 is not None:
            return d600.strftime('%Y-%m-%d')
        start = _tong_start_from(sample, getattr(self, 'tong_start', hcb_core.TONG_START_SAME_DAY))
        return (start + timedelta(days=60)).strftime('%Y-%m-%d')

    def _tong_600_date(self, bid, sample):
        '''按日期顺序累计该试块同养温度，返回首次达到600C*d的日期；未达到返回None'''

        try:
            rows = self._block_temp_rows(bid)
        except Exception:
            return
        start = _tong_start_from(sample, getattr(self, 'tong_start', hcb_core.TONG_START_SAME_DAY))
        total = 0.0
        for x in rows:
            d = str(x.get('养护记录', '') or '').strip()
            try:
                dd = datetime.strptime(d, '%Y-%m-%d').date()
            except Exception:
                continue
            if dd < start:
                continue
            total += float(x.get('温度记录', 0) or 0)
            if not total >= 600:
                continue
            return dd

    def _history_projects(self):
        '''获取历史工程名称列表（去重排序），供新增/修改对话框下拉选择'''

        names = []
        seen = set()
        for r in self.all_records:
            p = (r.get('工程名称', '') or '').strip()
            if not p:
                continue
            if p not in seen:
                seen.add(p)
                names.append(p)
        return sorted(names)

    def _refresh_proj_filter_options(self):
        '''刷新同养记录页「选择工程」下拉（不含“全部”，为空时无选中）'''

        if not hasattr(self, 'proj_filter_var'):
            return
        projects = self._history_projects()
        prev = self.proj_filter_var.get()
        self.proj_filter_cb.configure(values=projects)
        if prev in projects:
            self.proj_filter_var.set(prev)
            return
        if projects:
            self.proj_filter_var.set(projects[0])
            return
        self.proj_filter_var.set('')

    def _refresh_block_filter_options(self):
        '''刷新同养记录页「选择试块」下拉：只列出当前所选工程下的试块（不含“全部”）。
        显示文字为「工程部位 取样日期」，不再显示试块ID编号；
        下拉文字与真实试块id用平行列表对应，避免依赖文字解析。'''

        if not hasattr(self, 'block_filter_var'):
            return
        proj = self.proj_filter_var.get() if hasattr(self, 'proj_filter_var') else ''
        items = []
        for r in self.all_records:
            bid = str(r.get('id', '')).strip()
            if not bid:
                continue
            if proj:
                if (r.get('工程名称', '') or '') != proj:
                    continue
            part = str(r.get('工程部位', '') or '').strip()
            sdate = str(r.get('取样日期', '') or '').strip()
            label = ' '.join([x for x in (part, sdate) if x]) or '未命名试块'
            items.append((int(bid) if bid.isdigit() else 0, bid, label))
            continue
        items.sort(key=(lambda x: (x[0], x[1])))
        self._block_filter_ids = [it[1] for it in items]
        self._block_filter_labels = [it[2] for it in items]
        self.block_filter_cb.configure(values=self._block_filter_labels)
        prev = self.block_filter_var.get()
        idx = None
        if prev in self._block_filter_labels:
            idx = self._block_filter_labels.index(prev)
        elif self._block_filter_labels:
            idx = 0
        if idx is None:
            self.block_filter_var.set('')
            return
        self.block_filter_var.set(self._block_filter_labels[idx])
        try:
            self.block_filter_cb.current(idx)
        except Exception:
            return

    @staticmethod
    def _as_block_id(value):
        try:
            return int(str(value).strip())
        except Exception:
            return

    def _get_filter_block_id(self):
        '''取当前选中试块的真实id；未选择或无匹配时返回 None'''

        sel = self.block_filter_var.get()
        if not sel:
            return
        ids = list(getattr(self, '_block_filter_ids', []) or [])
        labels = list(getattr(self, '_block_filter_labels', []) or [])
        try:
            idx = self.block_filter_cb.current()
        except Exception:
            idx = -1
        if 0 <= idx < len(labels) and labels[idx] == sel:
            return self._as_block_id(ids[idx])
        if sel in labels:
            return self._as_block_id(ids[labels.index(sel)])

    def _block_sample_date(self, bid):
        '''取某试块的取样日期，用于界定其同条件养护期'''

        for r in self.all_records:
            if str(r.get('id', '')).strip() == str(bid).strip():
                try:
                    return datetime.strptime(r.get('取样日期', ''), '%Y-%m-%d').date()
                except Exception:
                    return None
        return None

    def _ensure_temp_index(self):
        '''按试块ID分组缓存温度记录，避免每次筛选都全表扫描'''

        if getattr(self, '_temp_index_built', False):
            return
        by_block = {}
        unbound = []
        for t in getattr(self, 'all_temp_records', None) or []:
            rid = str(t.get('试块ID', '') or '').strip()
            if rid:
                by_block.setdefault(rid, []).append(t)
            else:
                unbound.append(t)
        self._temp_by_block = by_block
        self._temp_unbound = unbound
        self._temp_index_built = True

    def _rebuild_cum_map(self):
        '''计算各试块自取样日期起、截至今天的累计温度与天数（用于剩余天数与列表展示）'''

        self._ensure_temp_index()
        today_s = date.today().strftime('%Y-%m-%d')
        self._cum_map = {}
        for r in self.all_records:
            bid = str(r.get('id', '')).strip()
            if bid:
                rows = self._block_temp_rows(bid)
                temps = [float(x.get('温度记录', 0) or 0) for x in rows if str(x.get('养护记录', '') or '') <= today_s]
                self._cum_map[bid] = {'temp': round(sum(temps), 1), 'days': len(temps)}

    def _block_temp_rows(self, bid):
        '''返回某试块自己的同条件养护记录（按日期去重、升序）。
        开始日期按「同养记录设置」取取样当天或取样次日。
        只按 试块ID 精确匹配该试块的记录，因此每个试块只看到自己的记录；
        仅当该试块还没有任何专属记录时，才按日期（>=取样日期）兜底纳入
        旧库中未绑定试块的记录，避免旧数据让所有试块互相显示对方的记录。'''

        bid_s = str(bid).strip()
        self._ensure_temp_index()
        sample = self._block_sample_date(bid)
        start = None
        if sample is not None:
            start = _tong_start_from(sample, getattr(self, 'tong_start', hcb_core.TONG_START_SAME_DAY))
        by_date = {}
        for r in self._temp_by_block.get(bid_s, []):
            d = str(r.get('养护记录', '') or '').strip()
            if d:
                by_date[d] = r
        if not by_date and start is not None:
            for r in self._temp_unbound:
                d = str(r.get('养护记录', '') or '').strip()
                if not d or d in by_date:
                    continue
                try:
                    rd = datetime.strptime(d, '%Y-%m-%d').date()
                except Exception:
                    continue
                if rd >= start:
                    rr = dict(r)
                    rr['试块ID'] = bid_s
                    by_date[d] = rr
        if start is not None:
            keep = {}
            for k, v in by_date.items():
                try:
                    kd = datetime.strptime(k, '%Y-%m-%d').date()
                except Exception:
                    continue
                if kd >= start:
                    keep[k] = v
            by_date = keep
        return [by_date[k] for k in sorted(by_date.keys())]

    def _all_temp_rows(self):
        '''全部试块的温度记录，按试块与日期排序'''

        def _key(r):
            bid = str(r.get('试块ID', '') or '').strip()
            try:
                bid_key = 0, int(bid)
            except Exception:
                bid_key = (1, 0)
            return bid_key, str(r.get('养护记录', '') or '')

        return sorted(self.all_temp_records, key=_key)

    def _update_skxx_summary(self, rows, bid):
        '''同养记录页顶部信息：天数与截至今天的累计温度；无记录时给出明确空态提示'''

        if not hasattr(self, 'weather_label'):
            return
        today_s = date.today().strftime('%Y-%m-%d')
        cum_today = round(sum((float(r.get('温度记录', 0) or 0) for r in rows if str(r.get('养护记录', '') or '') <= today_s)), 1)
        if bid is None:
            self.weather_label.config(text='请在上方选择「工程」与「试块」后查看同条件养护记录')
            return
        if not rows:
            self.weather_label.config(text='试块 %s：暂无同条件养护记录（可在[数据]菜单执行“自动更新历史+未来天气”后重试）' % _block_label(self.all_records, bid))
            return
        self.weather_label.config(text='试块 %s | 养护记录 %d 天 | 截至今天累计温度 %s C·d（满 600 C·d 或龄期 60 天到期）' % (_block_label(self.all_records, bid), len(rows), cum_today))

    def _on_proj_filter(self, event=None):
        '''切换「选择工程」：刷新该工程下的试块下拉并显示第一个试块的记录'''

        if not hasattr(self, 'all_temp_records'):
            return
        self._refresh_block_filter_options()
        self._on_block_filter(None)

    def _on_block_filter(self, event=None):
        '''按试块筛选同条件养护记录'''

        if not hasattr(self, 'all_temp_records'):
            return
        bid = self._get_filter_block_id()
        if bid is None:
            rows = []
        else:
            rows = self._block_temp_rows(bid)
        self._populate_skxx_table(rows)
        self._update_skxx_summary(rows, bid)

    def _on_tree_select(self, event):
        selection = self.tree.selection()
        if not selection:
            return
        item = self.tree.item(selection[0])
        proj_name = item.get('text', '')
        if proj_name:
            self.filtered_records = [r for r in self.all_records if r.get('工程名称') == proj_name]
        else:
            self.filtered_records = self.all_records[:]
        self._populate_gcxx_table(self.filtered_records)

    def _on_gcxx_select(self, event=None):
        '''在[试块列表]中选中某试块时，[同养记录]页同步切到该试块（只显示它自己的记录）'''

        if not hasattr(self, 'gcxx_table'):
            return
        sel = self.gcxx_table.selection()
        if not sel:
            return
        bid = str(self._gcxx_iid_rid.get(sel[0], '')).strip()
        if not bid:
            return
        self.selected_block_id = bid
        if not hasattr(self, 'block_filter_var'):
            return
        proj = ''
        for r in self.all_records:
            if str(r.get('id', '')).strip() != bid:
                continue
            proj = r.get('工程名称', '') or ''
            break
        if hasattr(self, 'proj_filter_var') and proj and self.proj_filter_var.get() != proj:
            self.proj_filter_var.set(proj)
        self._refresh_block_filter_options()
        target = None
        ids = list(getattr(self, '_block_filter_ids', []) or [])
        labels = list(getattr(self, '_block_filter_labels', []) or [])
        for i, known in enumerate(ids):
            if not str(known).strip() == bid:
                continue
            target = labels[i]
            break
        if target is None:
            return
        if self.block_filter_var.get() != target:
            self.block_filter_var.set(target)
        self._on_block_filter(None)

    def _on_search_change(self, *args):
        if not hasattr(self, 'gcxx_table') or not self._search_initialized:
            return
        raw = self.search_var.get()
        keyword = '' if raw == '搜索工程名称...' else raw.strip()
        if not keyword and not getattr(self, '_search_active', False):
            return
        self._search_active = bool(keyword)
        if keyword:
            kw = keyword.lower()
            self.filtered_records = [r for r in self.all_records if kw in str(r.get('工程名称', '')).lower() or kw in str(r.get('工程部位', '')).lower()]
        else:
            self.filtered_records = self.all_records[:]
        self._populate_tree(self.filtered_records)
        self._populate_gcxx_table(self.filtered_records)

    def _on_search_focus_in(self):
        if self.search_var.get() == '搜索工程名称...':
            self.search_var.set('')

    def _on_search_focus_out(self):
        if not self.search_var.get().strip():
            self.search_var.set('搜索工程名称...')

    def _get_selected_record(self):
        '''获取表格中选中的记录（首列已改为序号，按行 iid 映射回真实数据库 id）'''

        row = self.gcxx_table.selection()
        if not row:
            messagebox.showwarning('提示', '请先选择一条记录')
            return
        rid = str(self._gcxx_iid_rid.get(row[0], '')).strip()
        if not rid:
            return
        for r in self.all_records:
            if str(r.get('id', '')).strip() == rid:
                return dict(r)

    def _open_add_dialog(self):
        '''打开新增试块对话框'''

        dialog = HCBEditDialog(self.root, '新增试块记录', self.city, project_names=self._history_projects())
        self.root.wait_window(dialog.top)
        if dialog.result:
            r = dialog.result
            ok, new_id = hcb_db.gcxx_insert(self.db_path, r['date'], r['project'], r['part'], r['grade'], r['b_status'], r['t_status'], r['b_count'], r['t_count'], r['d_count'])
            if ok:
                messagebox.showinfo('成功', '试块记录已添加')
                self._refresh_data()
                if new_id:
                    def _bf_worker():
                        bok, bcnt, bmsg = hcb_core.backfill_temperature(self.db_path, self.city, r['date'], new_id)
                        self.root.after(0, (lambda: self.status_var.set(bmsg)))

                    threading.Thread(target=_bf_worker, daemon=True).start()
                    return
                return
            messagebox.showerror('错误', '添加失败，请检查数据')

    def _start_auto_weather_update(self, manual=False):
        '''后台自动获取历史+未来7天气温并入库。
        非手动触发时受「自动记录温度」开关控制，手动点击菜单始终执行。'''

        if not manual and not self.config.get('自动记录温度', True):
            try:
                self.status_var.set('已按设置跳过自动记录温度（可在「系统设置」中开启）')
            except Exception:
                pass
            return
        def worker():
            ok, count, msg = hcb_core.auto_update_weather(self.db_path, self.city)
            self.root.after(0, self._apply_auto_update_result, ok, count, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _set_status_after_refresh(self, msg, attempt=0):
        '''等待所有刷新链结束后再设置状态栏消息，避免被汇总刷新覆盖'''

        if getattr(self, '_refreshing', False) or getattr(self, '_refresh_pending', False):
            if attempt < 40:
                self.root.after(200, self._set_status_after_refresh, msg, attempt + 1)
                return
            return
        self.status_var.set(msg)

    def _apply_auto_update_result(self, ok, count, msg):
        '''天气自动更新完成后的主线程UI更新'''

        self._refresh_data()
        self.root.after(50, (lambda: self._set_status_after_refresh(msg, 0)))

    def _apply_backfill_result(self, ok, count, msg):
        '''温度回填完成后的主线程UI更新'''

        self._refresh_data()
        self.root.after(50, (lambda: self._set_status_after_refresh(msg, 0)))

    def _open_edit_dialog(self):
        '''打开编辑试块对话框'''

        record = self._get_selected_record()
        if not record:
            return
        dialog = HCBEditDialog(self.root, '修改试块记录', self.city, record, project_names=self._history_projects())
        self.root.wait_window(dialog.top)
        if dialog.result:
            r = dialog.result
            r['id'] = record.get('id', '')
            ok = hcb_db.gcxx_update(self.db_path, r['id'], r['date'], r['project'], r['part'], r['grade'], r['b_status'], r['t_status'], r['b_count'], r['t_count'], r['d_count'])
            if ok:
                messagebox.showinfo('成功', '试块记录已修改')
                self._refresh_data()
                return
            messagebox.showerror('错误', '修改失败，请检查数据')

    def _action_delete(self):
        '''删除试块记录'''

        record = self._get_selected_record()
        if not record:
            return
        if messagebox.askyesno('确认删除', f'确定要删除这条记录吗?\n\n工程: {record.get('工程名称', '')}\n部位: {record.get('工程部位', '')}'):
            ok = hcb_db.gcxx_delete(self.db_path, record['id'])
            if ok:
                messagebox.showinfo('成功', '记录已删除')
                self._refresh_data()
                self._run_expiry_check(interactive=False)
                return
            messagebox.showerror('错误', '删除失败')

    def _action_set_status(self, field, status):
        '''设置委托状态，同时写入对应的委托日期'''

        record = self._get_selected_record()
        if not record:
            return
        entrust_field = None
        entrust_date = None
        if status == '已委托':
            entrust_field = '标养委托日期' if field == '标养状态' else '同养委托日期'
            entrust_date = date.today()
        ok = hcb_db.gcxx_update_status(self.db_path, record['id'], field, status, entrust_field=entrust_field, entrust_date=entrust_date)
        if ok:
            messagebox.showinfo('成功', f'{field}已设置为{status}')
            self._refresh_data()
            return
        messagebox.showerror('错误', f'设置{field}失败')

    def _mark_entrust(self, entrust_type=None):
        '''标记试块委托：弹出对话框选择委托类型与委托日期（支持补录历史日期）'''

        record = self._get_selected_record()
        if not record:
            return
        dlg_title = entrust_type + '委托' if entrust_type in ('标养', '同养') else '标记试块委托'
        dialog = HCBEntrustDialog(self.root, dlg_title, entrust_type)
        self.root.wait_window(dialog.top)
        if not dialog.result:
            return
        ed = dialog.result['date']
        all_ok = True
        for t in dialog.result['types']:
            if t == '标养':
                field, entrust_field = '标养状态', '标养委托日期'
            else:
                field, entrust_field = '同养状态', '同养委托日期'
            ok = hcb_db.gcxx_update_status(self.db_path, record['id'], field, '已委托', entrust_field=entrust_field, entrust_date=ed)
            all_ok = all_ok and ok
        if all_ok:
            messagebox.showinfo('成功', '已标记委托（委托日期 %s）' % ed)
            self._refresh_data()
            self._run_expiry_check(interactive=False)
            return
        messagebox.showerror('错误', '标记委托失败')

    def _mark_entrust_selected(self):
        '''右键菜单：标记试块委托（类型可选）'''

        self._mark_entrust(None)

    def _on_gcxx_right_click(self, event):
        '''试块列表右键：选中光标所在行并弹出菜单'''

        row = self.gcxx_table.identify_row(event.y)
        if row:
            self.gcxx_table.selection_set(row)
        try:
            self.gcxx_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.gcxx_menu.grab_release()

    def _export_selected_tongyang(self, fmt):
        '''右键菜单：只导出所选试块的同养记录'''

        record = self._get_selected_record()
        if not record:
            return
        try:
            bid = int(str(record.get('id', '')).strip())
        except Exception:
            bid = None
        self._action_export('skxx', fmt, block_id=bid)

    def _jump_to_tongyang_record(self):
        '''右键菜单：切换到[同养记录]页并定位到所选试块'''

        record = self._get_selected_record()
        if not record:
            return
        bid = str(record.get('id', '')).strip()
        if not bid:
            return
        try:
            if hasattr(self, 'notebook') and hasattr(self, 'skxx_tab'):
                self.notebook.select(self.skxx_tab)
        except Exception:
            pass
        proj = record.get('工程名称', '') or ''
        if hasattr(self, 'proj_filter_var'):
            self.proj_filter_var.set(proj)
            self._refresh_block_filter_options()
        target = None
        ids = list(getattr(self, '_block_filter_ids', []) or [])
        labels = list(getattr(self, '_block_filter_labels', []) or [])
        for i, known in enumerate(ids):
            if not str(known).strip() == bid:
                continue
            target = labels[i]
            break
        if target is not None:
            self.block_filter_var.set(target)
        self._on_block_filter(None)
        children = self.skxx_table.get_children()
        if children:
            self.skxx_table.selection_set(children[0])
            self.skxx_table.see(children[0])

    def _on_table_double_click(self, event):
        '''双击表格行编辑'''

        self._open_edit_dialog()

    def _open_add_temp_dialog(self):
        '''打开添加温度记录对话框（写入当前筛选的试块）'''

        block_id = self._get_filter_block_id()
        if block_id is None:
            messagebox.showwarning('提示', '请先在[同养记录]页选择试块')
            return
        dialog = HCBTempDialog(self.root, '添加温度记录')
        self.root.wait_window(dialog.top)
        if dialog.result:
            r = dialog.result
            ok = hcb_db.skxx_upsert(self.db_path, block_id, r['date'], r['tavg'], r['tmax'], r['tmin'])
            if ok:
                messagebox.showinfo('成功', '温度记录已保存')
                self._refresh_data()
                return
            messagebox.showerror('错误', '保存失败')

    def _action_delete_temp(self):
        '''删除温度记录'''

        row = self.skxx_table.selection()
        if not row:
            messagebox.showwarning('提示', '请先选择一条温度记录')
            return
        rid = self._skxx_iid_rid.get(row[0], '')
        if rid in ('', None):
            return
        if messagebox.askyesno('确认删除', '确定要删除这条温度记录吗?'):
            ok = hcb_db.skxx_delete(self.db_path, rid)
            if ok:
                messagebox.showinfo('成功', '温度记录已删除')
                self._refresh_data()
                return
            messagebox.showerror('错误', '删除失败')

    def _action_get_weather(self):
        '''获取当天天气'''

        self.status_var.set('正在获取天气数据...')
        self.root.update_idletasks()
        def worker():
            block_id = self._get_filter_block_id()
            if block_id is None:
                self.root.after(0, (lambda: messagebox.showwarning('提示', '请先在[同养记录]页选择试块')))
                return
            weather = hcb_core.get_weather(self.city)
            if weather:
                tmax, tmin, tavg = weather
                today_str = date.today().strftime('%Y-%m-%d')
                ok = hcb_db.skxx_upsert(self.db_path, block_id, today_str, tavg, tmax, tmin)
                msg = f'天气: 最高{tmax}C 最低{tmin}C 平均{tavg}C'
                self.root.after(0, self._apply_weather_result, ok, today_str, msg)
                return
            self.root.after(0, self._show_weather_fail)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_weather_result(self, ok, today_str, msg):
        '''天气获取完成后的主线程UI更新'''

        if ok:
            self.weather_label.config(text=f'已获取({today_str}): {msg}')
            self.status_var.set(f'天气已更新: {msg}')
            self._refresh_data()
            return
        self.status_var.set(f'天气获取成功但写入失败: {msg}')

    def _show_weather_fail(self):
        '''天气获取失败提示（主线程）'''

        self.status_var.set('天气获取失败，请检查网络')
        messagebox.showwarning('提示', '获取天气失败，请检查网络连接')

    def _action_check_expiry(self):
        '''手动检查到期试块（交互式提示）'''

        self._run_expiry_check(interactive=True)

    def _auto_check_expiry(self):
        '''自动检测到期试块（启动/定时执行，不弹窗打扰）'''

        self._run_expiry_check(interactive=False)
        self.root.after(1800000, self._auto_check_expiry)

    def _start_daily_scheduler(self):
        '''每天 09:00 与 15:00 自动刷新天气并重新检测到期提醒（程序运行期间生效）。
        程序启动时已各自补一次（启动即刷新天气 + 启动即检测到期）。'''

        try:
            self._daily_hours = tuple(getattr(hcb_core, 'DAILY_REFRESH_HOURS', (9, 15)))
        except Exception:
            self._daily_hours = (9, 15)
        self._schedule_next_daily()

    def _schedule_next_daily(self):
        '''按下一个 09:00/15:00 时点安排一次性回调（回调执行后再排下一个）'''

        try:
            now = datetime.now()
            nxt = hcb_core.next_daily_slot(now, self._daily_hours)
            delay_ms = max(int((nxt - now).total_seconds() * 1000), 1000)
            self.root.after(delay_ms, self._on_daily_tick)
            return
        except Exception:
            self.root.after(3600000, self._on_daily_tick)

    def _on_daily_tick(self):
        '''到达 09:00/15:00：刷新天气 + 重新检测到期提醒 + 刷新试块列表'''

        try:
            self._start_auto_weather_update()
            self._refresh_data()
            self._run_expiry_check(interactive=False)
            try:
                self.status_var.set('已按计划(每天 09:00/15:00)自动刷新天气与到期提醒')
            except Exception:
                pass
        finally:
            self._schedule_next_daily()

    def _run_expiry_check(self, interactive=True):
        '''在后台线程执行到期检测，避免数据库访问阻塞主线程造成界面未响应'''

        if getattr(self, '_expiry_running', False):
            return
        self._expiry_running = True
        if interactive:
            self.status_var.set('正在检查到期试块...')
        def worker():
            blocks = None
            err = None
            try:
                offset = _tong_offset_from(getattr(self, 'tong_start', hcb_core.TONG_START_SAME_DAY))
                blocks = hcb_core.check_expiring_blocks(self.db_path, tong_start_offset=offset)
            except Exception as e:
                err = e
            self.root.after(0, self._apply_expiry_result, blocks, err, interactive)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_expiry_result(self, blocks, err, interactive):
        '''到期检测结果回填（主线程）'''

        self._expiry_running = False
        if err is not None:
            self.status_var.set('检查失败: %s' % err)
            if interactive:
                messagebox.showerror('错误', '检查到期试块失败: %s' % err)
            return
        try:
            blocks = blocks or []
            self._populate_expiry_table(blocks)
            count = sum((len(b['alerts']) for b in blocks))
            if count > 0:
                self.alert_label.config(text=f'发现 {count} 条到期/即将到期试块', bootstyle=DANGER)
                self.status_var.set(f'发现 {count} 条到期提醒')
                title, message = hcb_core.format_alerts_message(blocks)
                if title:
                    threading.Thread(target=hcb_core.show_notification, args=(title, message), daemon=True).start()
                if self.config.get('邮件提醒', False):
                    self._maybe_auto_send_email()
            else:
                self.alert_label.config(text='暂无到期试块', bootstyle=SUCCESS)
                self.status_var.set('暂无到期试块')
            if interactive:
                if count > 0:
                    messagebox.showinfo('到期提醒', f'发现 {count} 条到期/即将到期试块，详见到期汇总页')
                    return
                return
        except Exception as e:
            self.status_var.set(f'检查失败: {e}')
            if interactive:
                messagebox.showerror('错误', f'检查到期试块失败:\n{e}')

    def _maybe_auto_send_email(self):
        '''「邮件提醒」开启时，到期检测发现提醒后自动发一封（同一天只发一次）'''

        day = date.today().strftime('%Y-%m-%d')
        if getattr(self, '_auto_email_day', '') == day:
            return
        email_config = self._load_email_config()
        if not email_config.get('receiver'):
            return
        self._auto_email_day = day
        offset = _tong_offset_from(getattr(self, 'tong_start', hcb_core.TONG_START_SAME_DAY))
        def worker():
            try:
                ok, msg = hcb_core.send_expiry_email(self.db_path, email_config, tong_start_offset=offset)
            except Exception as e:
                msg = str(e)
            self.root.after(0, (lambda: self.status_var.set('邮件提醒: %s' % msg)))

        threading.Thread(target=worker, daemon=True).start()

    def _action_send_email(self):
        '''发送到期提醒邮件'''

        email_config = self._load_email_config()
        if not email_config.get('receiver'):
            messagebox.showwarning('提示', '请先在设置中配置邮件参数')
            self._open_email_settings()
            return
        self.status_var.set('正在发送邮件...')
        self.root.update_idletasks()
        def worker():
            offset = _tong_offset_from(getattr(self, 'tong_start', hcb_core.TONG_START_SAME_DAY))
            ok, msg = hcb_core.send_expiry_email(self.db_path, email_config, tong_start_offset=offset)
            self.root.after(0, (lambda: self.status_var.set(f'邮件: {msg}')))
            if ok:
                self.root.after(0, (lambda: messagebox.showinfo('成功', msg)))
                return
            self.root.after(0, (lambda: messagebox.showerror('错误', msg)))

        threading.Thread(target=worker, daemon=True).start()

    def _load_email_config(self):
        '''从ini文件读取邮件配置'''

        import configparser
        ini_path = os.path.join(APP_DIR, 'Temp.ini')
        config = {'smtp_server': 'smtp.163.com', 'port': 465, 'sender': '', 'password': '', 'receiver': '', 'use_ssl': True}
        if not os.path.exists(ini_path):
            return config
        try:
            with open(ini_path, 'r', encoding='gbk') as f:
                content = f.read()
            cp = configparser.ConfigParser()
            cp.read_string(content)
            if cp.has_section('邮件配置'):
                config['smtp_server'] = cp.get('邮件配置', 'smtp服务器', fallback=config['smtp_server'])
                config['port'] = cp.getint('邮件配置', '端口', fallback=config['port'])
                config['sender'] = cp.get('邮件配置', '发件人', fallback='')
                config['password'] = cp.get('邮件配置', '密码', fallback='')
                config['receiver'] = cp.get('邮件配置', '收件人', fallback='')
        except Exception:
            pass
        return config

    def _save_email_config(self, config):
        '''保存邮件配置到ini文件'''

        import configparser
        ini_path = os.path.join(APP_DIR, 'Temp.ini')
        cp = configparser.ConfigParser()
        with open(ini_path, 'r', encoding='gbk') as f:
            cp.read_string(f.read())
        if not cp.has_section('邮件配置'):
            cp.add_section('邮件配置')
        cp.set('邮件配置', 'smtp服务器', config['smtp_server'])
        cp.set('邮件配置', '端口', str(config['port']))
        cp.set('邮件配置', '发件人', config['sender'])
        cp.set('邮件配置', '密码', config['password'])
        cp.set('邮件配置', '收件人', config['receiver'])
        with open(ini_path, 'w', encoding='gbk') as f:
            cp.write(f)

    def _open_email_settings(self):
        '''打开邮件设置对话框'''

        config = self._load_email_config()
        dialog = HCBEmailDialog(self.root, '邮件提醒设置', config)
        self.root.wait_window(dialog.top)
        if dialog.result:
            self._save_email_config(dialog.result)
            messagebox.showinfo('成功', '邮件配置已保存')

    def _action_export(self, table_type, fmt, block_id=None):
        '''导出数据（block_id 非空时强制导出该试块的同养记录）'''

        if table_type == 'gcxx':
            data = []
            ordered = sorted(self.all_records, key=(lambda r: (str(r.get('取样日期', '') or ''), str(r.get('id', '') or ''))))
            for seq, r in enumerate(ordered, 1):
                row = dict(r)
                row['序号'] = seq
                row['标养状态'] = self._status_text(r.get('标养状态', ''), r.get('标养委托日期', ''))
                row['同养状态'] = self._status_text(r.get('同养状态', ''), r.get('同养委托日期', ''))
                row['标养委托日期'] = self._calc_biao_deadline(r)
                row['同养委托日期'] = self._calc_tong_deadline(r)
                row['剩余天数'] = self._calc_remain_text(r)
                data.append(row)
            headers = ['序号', '取样日期', '工程名称', '工程部位', '强度等级', '标养状态', '同养状态', '标养组数', '同养组数', '拆模组数', '标养委托日期', '同养委托日期', '剩余天数']
            default_name = '试块留置记录'
        else:
            bid = block_id if block_id is not None else self._get_filter_block_id()
            if bid is None:
                rows = self._all_temp_rows()
            else:
                rows = self._block_temp_rows(bid)
            data = []
            for day_no, r, cum_val in self._skxx_display_rows(rows):
                data.append({'天数': day_no, '养护记录': r.get('养护记录', ''), '温度记录': r.get('温度记录', 0), '最高温度': r.get('最高温度', 0), '最低温度': r.get('最低温度', 0), '累计温度': cum_val})
            headers = ['天数', '养护记录', '温度记录', '最高温度', '最低温度', '累计温度']
            if bid is not None:
                default_name = '同条件养护记录_' + _block_label(self.all_records, bid).replace(' ', '_')
            else:
                default_name = '同条件养护记录'
        if not data:
            messagebox.showwarning('提示', '无数据可导出')
            return
        ext = '.xlsx' if fmt == 'xlsx' else '.csv'
        filepath = filedialog.asksaveasfilename(defaultextension=ext, initialfile=f'{default_name}_{date.today().strftime('%Y%m%d')}{ext}', filetypes=[(f'{'Excel' if fmt == 'xlsx' else 'CSV'}文件', f'*{ext}')])
        if not filepath:
            return
        self.status_var.set(f'正在导出到 {filepath}...')
        self.root.update_idletasks()
        if fmt == 'xlsx':
            ok, msg = hcb_core.export_to_excel(data, filepath, headers, default_name)
        else:
            ok, msg = hcb_core.export_to_csv(data, filepath, headers)
        if ok:
            self.status_var.set(f'已导出: {filepath}')
            messagebox.showinfo('成功', f'已导出到:\n{filepath}')
            return
        self.status_var.set(f'导出失败: {msg}')
        messagebox.showerror('错误', f'导出失败:\n{msg}')

    def _choose_database(self):
        '''选择数据库文件'''

        filetypes = [('Access数据库', '*.dat *.mdb *.accdb'), ('所有文件', '*.*')]
        filepath = filedialog.askopenfilename(title='选择数据库文件', filetypes=filetypes, initialdir=APP_DIR)
        if not filepath:
            return
        if not hcb_db.test_connection(filepath):
            messagebox.showerror('错误', '无法连接该数据库，请确认文件格式正确')
            return
        self.db_path = filepath
        self.config['文件名'] = filepath
        hcb_core.save_ini(self.config)
        self._refresh_data()
        self.status_var.set(f'数据库: {os.path.basename(self.db_path)} | 地区: {self.city}')
        messagebox.showinfo('成功', f'已切换到数据库:\n{filepath}')

    def _create_database(self):
        '''新建一个空的 Access 97 数据库并创建表结构'''

        filepath = filedialog.asksaveasfilename(title='新建数据库', defaultextension='.dat', initialfile='新建数据库.dat', filetypes=[('Access数据库', '*.dat *.mdb'), ('所有文件', '*.*')], initialdir=APP_DIR)
        if not filepath:
            return
        if os.path.exists(filepath):
            if not messagebox.askyesno('确认覆盖', f'文件已存在:\n{filepath}\n\n是否覆盖?'):
                return
            try:
                os.remove(filepath)
            except Exception as e:
                messagebox.showerror('错误', f'无法删除现有文件:\n{e}')
                return
        self.status_var.set('正在创建数据库...')
        self.root.update_idletasks()
        ok, msg = hcb_db.create_db(filepath)
        if ok:
            self.db_path = filepath
            self.config['文件名'] = filepath
            hcb_core.save_ini(self.config)
            self.status_var.set(f'数据库: {os.path.basename(self.db_path)} | 地区: {self.city}')
            messagebox.showinfo('成功', f'数据库已创建:\n{filepath}')
            self._refresh_data()
            return
        self.status_var.set(f'创建失败: {msg}')
        messagebox.showerror('错误', f'创建数据库失败:\n{msg}')

    def _open_city_settings(self):
        '''打开城市设置对话框'''

        dialog = HCBCityDialog(self.root, '天气地区设置', self.city)
        self.root.wait_window(dialog.top)
        if dialog.result:
            self.city = dialog.result
            self.config['地区'] = self.city
            hcb_core.save_ini(self.config)
            self.status_var.set(f'数据库: {os.path.basename(self.db_path)} | 地区: {self.city}')
            messagebox.showinfo('成功', f'地区已设置为: {self.city}')

    def _init_table_overlays(self):
        '''为三个数据表格叠加网格线（表格界限可见）'''

        self.gcxx_overlay = TableGridOverlay(self.gcxx_table, self._is_dark)
        self.skxx_overlay = TableGridOverlay(self.skxx_table, self._is_dark)
        self.expiry_overlay = TableGridOverlay(self.expiry_table, self._is_dark)
        self._apply_table_style()

    def _refresh_overlay(self, which):
        '''按名称刷新对应表格的网格线（滚动/数据变化后调用）'''

        ov = getattr(self, which + '_overlay', None)
        if ov is not None:
            ov.refresh()

    def _apply_window_titlebar(self):
        '''深色主题下把 Windows 系统标题栏也设为深色，保持整体一致'''

        if os.name != 'nt':
            return
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            if not hwnd:
                return
            val = ctypes.c_int(1 if self._is_dark else 0)
            try:
                _ver = ctypes.windll.ntdll.RtlGetVersion
                class _OSV(ctypes.Structure):
                    _fields_ = [('dwOSVersionInfoSize', ctypes.c_ulong), ('dwMajorVersion', ctypes.c_ulong), ('dwMinorVersion', ctypes.c_ulong), ('dwBuildNumber', ctypes.c_ulong), ('dwPlatformId', ctypes.c_ulong), ('szCSDVersion', ctypes.c_wchar * 128)]

                _osv = _OSV()
                _osv.dwOSVersionInfoSize = ctypes.sizeof(_OSV)
                _ver(ctypes.byref(_osv))
                _attr = 19 if _osv.dwBuildNumber < 18985 else 20
            except Exception:
                _attr = 20
            else:
                if _attr == 19:
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(val), ctypes.sizeof(val))
                else:
                    for _a in (20, 19):
                        if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, _a, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                            break
        except Exception:
            return
        try:
            try:
                ctypes.windll.user32.ShowWindow(hwnd, 0)
                self.root.update_idletasks()
                ctypes.windll.user32.ShowWindow(hwnd, 5)
                ctypes.windll.user32.RedrawWindow(hwnd, None, None, 133)
            except Exception:
                return
        except Exception:
            return

    def _apply_table_style(self):
        '''应用表格选中高亮样式（界面主题切换后需重新应用）'''

        try:
            _tv_style = std_ttk.Style()
            _tv_style.configure('HCB.Treeview', rowheight=26)
            _dark_sel = '#3d8bfd' if self._is_dark else '#0d6efd'
            _tv_style.map('HCB.Treeview', background=[('selected', _dark_sel)], foreground=[('selected', 'white')])
            _odd = ROW_ODD_DARK if self._is_dark else ROW_ODD_LIGHT
            _even = ROW_EVEN_DARK if self._is_dark else ROW_EVEN_LIGHT
            for _tv in self.gcxx_table, self.skxx_table, self.expiry_table:
                _tv.tag_configure('row_odd', background=_odd)
                _tv.tag_configure('row_even', background=_even)
            for _ov in getattr(self, 'gcxx_overlay', None), getattr(self, 'skxx_overlay', None), getattr(self, 'expiry_overlay', None):
                if _ov is not None:
                    _ov.set_theme(self._is_dark)
                    _ov.refresh()
            return
        except Exception:
            return

    def _apply_gcxx_menu_colors(self):
        '''右键菜单是 tk.Menu，不随 ttk 主题变色，按界面主题手动着色'''

        _bg = '#212529' if self._is_dark else '#ffffff'
        _fg = '#f8f9fa' if self._is_dark else '#212529'
        _act = '#3d8bfd' if self._is_dark else '#0d6efd'
        try:
            self.gcxx_menu.config(bg=_bg, fg=_fg, activebackground=_act, activeforeground='white')
            return
        except Exception:
            return

    def _open_system_settings(self):
        '''打开「系统设置」：自动记录温度 / 邮件提醒 / 同养记录设置 / 开机启动 / 界面主题'''

        dialog = HCBSystemSettingsDialog(self.root, '系统设置', self.config, autostart=self._autostart_installed())
        self.root.wait_window(dialog.top)
        if not dialog.result:
            return
        res = dialog.result
        self.config['自动记录温度'] = bool(res.get('自动记录温度'))
        self.config['邮件提醒'] = bool(res.get('邮件提醒'))
        self.config['同养开始'] = res.get('同养开始', hcb_core.TONG_START_SAME_DAY)
        self.tong_start = self.config['同养开始']
        self.config['界面主题'] = res.get('界面主题', hcb_core.THEME_DARK)
        self._is_dark = self.config['界面主题'] != hcb_core.THEME_LIGHT
        try:
            hcb_core.save_ini(self.config)
        except Exception as e:
            messagebox.showerror('错误', f'保存设置失败: {e}')
            return
        try:
            self.root.style.theme_use(THEME_DARK_NAME if self._is_dark else THEME_LIGHT_NAME)
            self._apply_table_style()
            self._apply_gcxx_menu_colors()
            self._apply_menubar_colors()
            self._apply_window_titlebar()
        except Exception as e:
            messagebox.showerror('错误', f'切换界面主题失败: {e}')
            return
        want = bool(res.get('开机启动'))
        if want and not self._autostart_installed():
            self._setup_autostart(silent=True)
        elif not want:
            if self._autostart_installed():
                self._cancel_autostart(silent=True)
        try:
            self._rebuild_cum_map()
            self._populate_gcxx_table(self.filtered_records)
            self._refresh_block_filter_options()
            self._on_block_filter(None)
        except Exception:
            pass
        self.status_var.set('系统设置已保存')

    def _autostart_vbs_path(self):
        '''开机自启动脚本路径（启动文件夹内的 VBS）'''

        startup_dir = os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup')
        return os.path.join(startup_dir, '混凝土试块系统.vbs')

    def _autostart_vbs_candidates(self):
        '''历史上可能写入过的自启脚本（设置/取消时统一处理）'''

        startup_dir = os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup')
        return [os.path.join(startup_dir, name) for name in ('混凝土试块系统.vbs', '混凝土试块助手.vbs')]

    def _autostart_installed(self):
        '''当前是否已设置开机自启动'''

        for p in self._autostart_vbs_candidates():
            try:
                if os.path.exists(p) and os.path.getsize(p) > 0:
                    return True
            except Exception:
                continue
        return False

    def _setup_autostart(self, silent=False):
        '''设置开机自启动（silent=True 由设置窗口调用，不弹提示）'''

        vbs_path = self._autostart_vbs_path()
        if getattr(sys, 'frozen', False):
            target = os.path.join(APP_DIR, os.path.basename(sys.executable))
            run_cmd = f'WshShell.Run """{target}"", 0, False\r\n'
        else:
            run_cmd = f'WshShell.Run "cmd /c cd /d ""{APP_DIR}"" && python ""{os.path.join(APP_DIR, 'hcb_ui.py')}""", 0, False\r\n'
        vbs_content = f'Set WshShell = CreateObject("WScript.Shell")\r\n{run_cmd}'
        try:
            with open(vbs_path, 'w', encoding='mbcs') as f:
                f.write(vbs_content)
        except Exception:
            with open(vbs_path, 'w', encoding='gbk') as f:
                f.write(vbs_content)
        for legacy in self._autostart_vbs_candidates():
            if legacy == vbs_path:
                continue
            if os.path.exists(legacy):
                try:
                    os.remove(legacy)
                except Exception:
                    continue
        if silent:
            try:
                self.status_var.set('已设置开机自启动')
            except Exception:
                pass
            return
        messagebox.showinfo('设置完成', '开机自启动已设置\n\n开机时将自动运行本软件\n\n如需取消，可用「设置 - 取消开机自启动」')

    def _cancel_autostart(self, silent=False):
        '''取消开机自启动：删除启动文件夹里的自启脚本'''

        targets = [p for p in self._autostart_vbs_candidates() if os.path.exists(p)]
        if not targets:
            if not silent:
                messagebox.showinfo('提示', '当前未设置开机自启动，无需取消')
            return
        if not silent and not messagebox.askyesno('取消开机自启动', '确定要取消开机自启动吗？\n\n将删除:\n' + '\n'.join(targets)):
            return
        failed = []
        for p in targets:
            try:
                os.remove(p)
            except Exception as e:
                failed.append(f'{p}: {e}')
                continue
        if failed:
            if not silent:
                messagebox.showerror('错误', '取消开机自启动失败:\n' + '\n'.join(failed))
            return
        try:
            self.status_var.set('已取消开机自启动')
        except Exception:
            pass
        if not silent:
            messagebox.showinfo('已完成', '已取消开机自启动，下次开机不再自动运行本软件')

    def _show_about(self):
        messagebox.showinfo('关于', '混凝土试块留置系统 V3.0\n\n功能: 试块管理 / 同养记录 / 天气自动获取 / 自动到期提醒\n\n标养到期: 取样后固定28天\n同养到期: 累计温度600C·d 或 龄期60天，任一满足即到期\n\n数据库: 兼容Access 97格式')

    def run(self):
        self.root.mainloop()


class HCBEditDialog:
    '''试块编辑对话框'''

    def __init__(self, parent, title, city, record=None, project_names=None):
        self.result = None
        self._project_names = list(project_names or [])
        self.top = ttk.Toplevel(title=title)
        self.top.transient(parent)
        self.top.grab_set()
        self.top.resizable(False, False)
        self.top.geometry('420x520')
        self.top.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - 420) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - 520) // 2
        self.top.geometry(f'+{x}+{y}')
        frame = ttk.Frame(self.top, padding=20)
        frame.pack(fill=BOTH, expand=YES)
        ttk.Label(frame, text=title, font=('微软雅黑', 13, 'bold'), bootstyle=PRIMARY).grid(row=0, column=0, columnspan=2, sticky=W, pady=(0, 15))
        ttk.Label(frame, text='取样日期:').grid(row=1, column=0, sticky=W, pady=5)
        self.date_var = ttk.StringVar(value=record.get('取样日期', date.today().strftime('%Y-%m-%d')) if record else date.today().strftime('%Y-%m-%d'))
        ttk.Entry(frame, textvariable=self.date_var, bootstyle=PRIMARY).grid(row=1, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='工程名称:').grid(row=2, column=0, sticky=W, pady=5)
        self.project_var = ttk.StringVar(value=record.get('工程名称', '') if record else '')
        ttk.Combobox(frame, textvariable=self.project_var, values=self._project_names, state='normal', bootstyle=PRIMARY).grid(row=2, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='工程部位:').grid(row=3, column=0, sticky=W, pady=5)
        self.part_var = ttk.StringVar(value=record.get('工程部位', '') if record else '')
        ttk.Entry(frame, textvariable=self.part_var, bootstyle=PRIMARY).grid(row=3, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='强度等级:').grid(row=4, column=0, sticky=W, pady=5)
        self.grade_var = ttk.StringVar(value=record.get('强度等级', 'C30') if record else 'C30')
        grade_cb = ttk.Combobox(frame, textvariable=self.grade_var, values=['C15', 'C20', 'C25', 'C30', 'C35', 'C40', 'C45', 'C50', 'C55', 'C60'], state='readonly', bootstyle=PRIMARY)
        grade_cb.grid(row=4, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='标养状态:').grid(row=5, column=0, sticky=W, pady=5)
        self.bstatus_var = ttk.StringVar(value=record.get('标养状态', '未委托') if record else '未委托')
        ttk.Combobox(frame, textvariable=self.bstatus_var, values=['未委托', '已委托'], state='readonly', bootstyle=PRIMARY).grid(row=5, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='同养状态:').grid(row=6, column=0, sticky=W, pady=5)
        self.tstatus_var = ttk.StringVar(value=record.get('同养状态', '未委托') if record else '未委托')
        ttk.Combobox(frame, textvariable=self.tstatus_var, values=['未委托', '已委托'], state='readonly', bootstyle=PRIMARY).grid(row=6, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='标养组数:').grid(row=7, column=0, sticky=W, pady=5)
        self.bcount_var = ttk.StringVar(value=record.get('标养组数', '1') if record else '1')
        ttk.Entry(frame, textvariable=self.bcount_var, bootstyle=PRIMARY).grid(row=7, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='同养组数:').grid(row=8, column=0, sticky=W, pady=5)
        self.tcount_var = ttk.StringVar(value=record.get('同养组数', '1') if record else '1')
        ttk.Entry(frame, textvariable=self.tcount_var, bootstyle=PRIMARY).grid(row=8, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='拆模组数:').grid(row=9, column=0, sticky=W, pady=5)
        self.dcount_var = ttk.StringVar(value=record.get('拆模组数', '0') if record else '0')
        ttk.Entry(frame, textvariable=self.dcount_var, bootstyle=PRIMARY).grid(row=9, column=1, sticky=EW, pady=5)
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=10, column=0, columnspan=2, pady=20)
        ttk.Button(btn_frame, text='保存', command=self._on_save, bootstyle=SUCCESS).pack(side=LEFT, padx=10)
        ttk.Button(btn_frame, text='取消', command=self._on_cancel, bootstyle=SECONDARY).pack(side=LEFT, padx=10)
        frame.columnconfigure(1, weight=1)

    def _on_save(self):
        self.result = {'id': None, 'date': self.date_var.get().strip(), 'project': self.project_var.get().strip(), 'part': self.part_var.get().strip(), 'grade': self.grade_var.get().strip(), 'b_status': self.bstatus_var.get().strip(), 't_status': self.tstatus_var.get().strip(), 'b_count': self.bcount_var.get().strip(), 't_count': self.tcount_var.get().strip(), 'd_count': self.dcount_var.get().strip()}
        if not self.result['project']:
            messagebox.showwarning('提示', '请输入工程名称')
            return
        if not self.result['date']:
            messagebox.showwarning('提示', '请输入取样日期')
            return
        self.top.destroy()

    def _on_cancel(self):
        self.top.destroy()


class HCBEntrustDialog:
    '''标记试块委托对话框：可选择委托类型与委托日期（支持补录此前忘记标记的日期）'''

    def __init__(self, parent, title, entrust_type=None):
        self.result = None
        self.top = ttk.Toplevel(title=title)
        self.top.transient(parent)
        self.top.resizable(False, False)
        self.top.geometry('380x240')
        self.top.update_idletasks()
        x = parent.winfo_rootx() + max((parent.winfo_width() - 380) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - 240) // 2, 0)
        self.top.geometry(f'+{x}+{y}')
        self.top.update_idletasks()
        self.top.lift()
        self.top.attributes('-topmost', True)
        self.top.after(200, self._clear_topmost)
        self.top.focus_force()
        frame = ttk.Frame(self.top, padding=20)
        frame.pack(fill=BOTH, expand=YES)
        ttk.Label(frame, text=title, font=('微软雅黑', 13, 'bold'), bootstyle=PRIMARY).grid(row=0, column=0, columnspan=2, sticky=W, pady=(0, 12))
        ttk.Label(frame, text='委托类型:').grid(row=1, column=0, sticky=W, pady=8)
        if entrust_type in ('标养', '同养'):
            self.type_var = ttk.StringVar(value=entrust_type)
            type_cb = ttk.Combobox(frame, textvariable=self.type_var, values=[entrust_type], state='disabled', bootstyle=PRIMARY)
        else:
            self.type_var = ttk.StringVar(value='标养+同养')
            type_cb = ttk.Combobox(frame, textvariable=self.type_var, values=['标养', '同养', '标养+同养'], state='readonly', bootstyle=PRIMARY)
        type_cb.grid(row=1, column=1, sticky=EW, pady=8)
        ttk.Label(frame, text='委托日期:').grid(row=2, column=0, sticky=W, pady=8)
        self.date_entry = ttk.DateEntry(frame, date_format='%Y-%m-%d', bootstyle=PRIMARY)
        self.date_entry.grid(row=2, column=1, sticky=EW, pady=8)
        ttk.Label(frame, text='可直接在框内修改日期，或点日历按钮选择；忘记标记时可补录之前的日期', font=('微软雅黑', 8), bootstyle=SECONDARY, wraplength=320).grid(row=3, column=0, columnspan=2, sticky=W, pady=(0, 8))
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=4, column=0, columnspan=2, pady=10)
        ttk.Button(btn_frame, text='确定', command=self._on_save, bootstyle=SUCCESS).pack(side=LEFT, padx=10)
        ttk.Button(btn_frame, text='取消', command=self._on_cancel, bootstyle=SECONDARY).pack(side=LEFT, padx=10)
        frame.columnconfigure(1, weight=1)

    def _clear_topmost(self):
        try:
            self.top.attributes('-topmost', False)
            return
        except Exception:
            return

    def _on_save(self):
        raw = self.date_entry.entry.get().strip()
        try:
            d = datetime.strptime(raw, '%Y-%m-%d').date()
        except Exception:
            messagebox.showwarning('提示', '委托日期格式应为 YYYY-MM-DD')
        else:
            t = self.type_var.get().strip()
            if t == '标养+同养':
                types = ['标养', '同养']
            elif t in ('标养', '同养'):
                types = [t]
            else:
                messagebox.showwarning('提示', '请选择委托类型')
                return
            self.result = {'types': types, 'date': d.strftime('%Y-%m-%d')}
            self.top.destroy()

    def _on_cancel(self):
        self.top.destroy()


class HCBTempDialog:
    '''温度记录对话框'''

    def __init__(self, parent, title):
        self.result = None
        self.top = ttk.Toplevel(title=title)
        self.top.transient(parent)
        self.top.grab_set()
        self.top.resizable(False, False)
        self.top.geometry('360x280')
        self.top.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - 360) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - 280) // 2
        self.top.geometry(f'+{x}+{y}')
        frame = ttk.Frame(self.top, padding=20)
        frame.pack(fill=BOTH, expand=YES)
        ttk.Label(frame, text=title, font=('微软雅黑', 13, 'bold'), bootstyle=INFO).grid(row=0, column=0, columnspan=2, sticky=W, pady=(0, 15))
        ttk.Label(frame, text='养护日期:').grid(row=1, column=0, sticky=W, pady=5)
        self.date_var = ttk.StringVar(value=date.today().strftime('%Y-%m-%d'))
        ttk.Entry(frame, textvariable=self.date_var, bootstyle=INFO).grid(row=1, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='平均温度(C):').grid(row=2, column=0, sticky=W, pady=5)
        self.tavg_var = ttk.StringVar(value='20.0')
        ttk.Entry(frame, textvariable=self.tavg_var, bootstyle=INFO).grid(row=2, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='最高温度(C):').grid(row=3, column=0, sticky=W, pady=5)
        self.tmax_var = ttk.StringVar(value='25.0')
        ttk.Entry(frame, textvariable=self.tmax_var, bootstyle=INFO).grid(row=3, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='最低温度(C):').grid(row=4, column=0, sticky=W, pady=5)
        self.tmin_var = ttk.StringVar(value='15.0')
        ttk.Entry(frame, textvariable=self.tmin_var, bootstyle=INFO).grid(row=4, column=1, sticky=EW, pady=5)
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=5, column=0, columnspan=2, pady=20)
        ttk.Button(btn_frame, text='保存', command=self._on_save, bootstyle=SUCCESS).pack(side=LEFT, padx=10)
        ttk.Button(btn_frame, text='取消', command=self.top.destroy, bootstyle=SECONDARY).pack(side=LEFT, padx=10)
        frame.columnconfigure(1, weight=1)

    def _on_save(self):
        try:
            self.result = {'date': self.date_var.get().strip(), 'tavg': float(self.tavg_var.get().strip()), 'tmax': float(self.tmax_var.get().strip()), 'tmin': float(self.tmin_var.get().strip())}
        except ValueError:
            messagebox.showwarning('提示', '温度必须为数字')
        else:
            self.top.destroy()


class HCBEmailDialog:
    '''邮件设置对话框'''

    def __init__(self, parent, title, config):
        self.result = None
        self.top = ttk.Toplevel(title=title)
        self.top.transient(parent)
        self.top.grab_set()
        self.top.resizable(False, False)
        self.top.geometry('420x400')
        self.top.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - 420) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - 400) // 2
        self.top.geometry(f'+{x}+{y}')
        frame = ttk.Frame(self.top, padding=20)
        frame.pack(fill=BOTH, expand=YES)
        ttk.Label(frame, text=title, font=('微软雅黑', 13, 'bold'), bootstyle=PRIMARY).grid(row=0, column=0, columnspan=2, sticky=W, pady=(0, 15))
        ttk.Label(frame, text='SMTP服务器:').grid(row=1, column=0, sticky=W, pady=5)
        self.smtp_var = ttk.StringVar(value=config.get('smtp_server', 'smtp.163.com'))
        ttk.Entry(frame, textvariable=self.smtp_var).grid(row=1, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='端口:').grid(row=2, column=0, sticky=W, pady=5)
        self.port_var = ttk.StringVar(value=str(config.get('port', 465)))
        ttk.Entry(frame, textvariable=self.port_var).grid(row=2, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='发件邮箱:').grid(row=3, column=0, sticky=W, pady=5)
        self.sender_var = ttk.StringVar(value=config.get('sender', ''))
        ttk.Entry(frame, textvariable=self.sender_var).grid(row=3, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='授权码:').grid(row=4, column=0, sticky=W, pady=5)
        self.password_var = ttk.StringVar(value=config.get('password', ''))
        ttk.Entry(frame, textvariable=self.password_var, show='*').grid(row=4, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='收件邮箱:').grid(row=5, column=0, sticky=W, pady=5)
        self.receiver_var = ttk.StringVar(value=config.get('receiver', ''))
        ttk.Entry(frame, textvariable=self.receiver_var).grid(row=5, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='(授权码非邮箱密码，需在邮箱设置中开启SMTP)', bootstyle=SECONDARY).grid(row=6, column=0, columnspan=2, sticky=W, pady=5)
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=7, column=0, columnspan=2, pady=20)
        ttk.Button(btn_frame, text='保存', command=self._on_save, bootstyle=SUCCESS).pack(side=LEFT, padx=10)
        ttk.Button(btn_frame, text='取消', command=self.top.destroy, bootstyle=SECONDARY).pack(side=LEFT, padx=10)
        frame.columnconfigure(1, weight=1)

    def _on_save(self):
        self.result = {'smtp_server': self.smtp_var.get().strip(), 'port': int(self.port_var.get().strip() or 465), 'sender': self.sender_var.get().strip(), 'password': self.password_var.get().strip(), 'receiver': self.receiver_var.get().strip(), 'use_ssl': True}
        self.top.destroy()


class HCBCityDialog:
    '''城市设置对话框 - 支持全国城市选择和自由输入'''

    def __init__(self, parent, title, current_city):
        self.result = None
        self.top = ttk.Toplevel(title=title)
        self.top.transient(parent)
        self.top.grab_set()
        self.top.resizable(False, False)
        self.top.geometry('420x280')
        self.top.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - 420) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - 280) // 2
        self.top.geometry(f'+{x}+{y}')
        frame = ttk.Frame(self.top, padding=20)
        frame.pack(fill=BOTH, expand=YES)
        ttk.Label(frame, text=title, font=('微软雅黑', 13, 'bold'), bootstyle=INFO).grid(row=0, column=0, columnspan=2, sticky=W, pady=(0, 15))
        ttk.Label(frame, text='城市名称:', font=('微软雅黑', 10)).grid(row=1, column=0, sticky=W, pady=5)
        self.city_var = ttk.StringVar(value=current_city)
        city_values = sorted(hcb_core.CITY_COORDS.keys())
        city_cb = ttk.Combobox(frame, textvariable=self.city_var, values=city_values, state='normal', bootstyle=INFO)
        city_cb.grid(row=1, column=1, sticky=EW, pady=5)
        ttk.Label(frame, text='(可直接输入任意城市名称，不限于列表)', font=('微软雅黑', 8), bootstyle=SECONDARY).grid(row=2, column=1, sticky=W, pady=(0, 5))
        ttk.Label(frame, text='快捷选择:', font=('微软雅黑', 10)).grid(row=3, column=0, sticky=NW, pady=5)
        sc_frame = ttk.Frame(frame)
        sc_frame.grid(row=3, column=1, sticky=W, pady=5)
        quick_cities = ['北京', '上海', '广州', '深圳', '杭州', '南京', '武汉', '成都', '西安', '郑州']
        for i, city in enumerate(quick_cities):
            ttk.Button(sc_frame, text=city, width=4, command=(lambda c=city: self.city_var.set(c)), bootstyle=SECONDARY).grid(row=i // 6, column=i % 6, padx=2, pady=2)
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=4, column=0, columnspan=2, pady=20)
        ttk.Button(btn_frame, text='保存', command=self._on_save, bootstyle=SUCCESS).pack(side=LEFT, padx=10)
        ttk.Button(btn_frame, text='取消', command=self.top.destroy, bootstyle=SECONDARY).pack(side=LEFT, padx=10)
        frame.columnconfigure(1, weight=1)

    def _on_save(self):
        city = self.city_var.get().strip()
        if not city:
            messagebox.showwarning('提示', '请输入城市名称')
            return
        self.result = city
        self.top.destroy()


class HCBSystemSettingsDialog:
    '''系统设置对话框：自动记录温度 / 邮件提醒 / 同养记录设置 / 开机启动 / 界面主题'''

    def __init__(self, parent, title, config, autostart=False):
        self.result = None
        self.top = ttk.Toplevel(title=title)
        self.top.transient(parent)
        self.top.grab_set()
        self.top.resizable(False, False)
        w, h = 470, 480
        self.top.update_idletasks()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - h) // 2
            self.top.geometry('%dx%d+%d+%d' % (w, h, max(x, 0), max(y, 0)))
        except Exception:
            self.top.geometry('%dx%d' % (w, h))
        frame = ttk.Frame(self.top, padding=16)
        frame.pack(fill=BOTH, expand=YES)
        box1 = std_ttk.LabelFrame(frame, text=' ', padding=10)
        box1.pack(fill=X, pady=(0, 12))
        self.auto_temp_var = ttk.BooleanVar(value=bool(config.get('自动记录温度', True)))
        ttk.Checkbutton(box1, text='自动记录温度', variable=self.auto_temp_var).grid(row=0, column=0, sticky=W, padx=(4, 40), pady=4)
        self.email_var = ttk.BooleanVar(value=bool(config.get('邮件提醒', False)))
        ttk.Checkbutton(box1, text='邮件提醒', variable=self.email_var).grid(row=0, column=1, sticky=W, pady=4)
        box2 = std_ttk.LabelFrame(frame, text='同养记录设置', padding=10)
        box2.pack(fill=X, pady=(0, 12))
        mode = config.get('同养开始', hcb_core.TONG_START_SAME_DAY)
        if mode != hcb_core.TONG_START_NEXT_DAY:
            mode = hcb_core.TONG_START_SAME_DAY
        self.tong_var = ttk.StringVar(value=mode)
        std_ttk.Radiobutton(box2, text='从当天开始计算温度', value=hcb_core.TONG_START_SAME_DAY, variable=self.tong_var).grid(row=0, column=0, sticky=W, padx=(4, 40))
        std_ttk.Radiobutton(box2, text='从次日开始计算温度', value=hcb_core.TONG_START_NEXT_DAY, variable=self.tong_var).grid(row=0, column=1, sticky=W)
        box3 = std_ttk.LabelFrame(frame, text=' ', padding=10)
        box3.pack(fill=X, pady=(0, 12))
        self.autostart_var = ttk.BooleanVar(value=bool(autostart))
        ttk.Checkbutton(box3, text='开机启动', variable=self.autostart_var).pack(anchor=W, padx=4)
        ttk.Label(box3, text='当前：已设置开机启动（取消勾选后保存即取消）' if autostart else '当前：未设置开机启动（勾选后保存即设置）', font=('微软雅黑', 8), bootstyle=SECONDARY).pack(anchor=W, padx=4, pady=(4, 0))
        box4 = std_ttk.LabelFrame(frame, text='界面主题', padding=10)
        box4.pack(fill=X, pady=(0, 12))
        theme = config.get('界面主题', hcb_core.THEME_DARK)
        if theme not in (hcb_core.THEME_DARK, hcb_core.THEME_LIGHT):
            theme = hcb_core.THEME_DARK
        self.theme_var = ttk.StringVar(value=theme)
        std_ttk.Radiobutton(box4, text='深色（黑色背景）', value=hcb_core.THEME_DARK, variable=self.theme_var).grid(row=0, column=0, sticky=W, padx=(4, 40))
        std_ttk.Radiobutton(box4, text='浅色（白色背景）', value=hcb_core.THEME_LIGHT, variable=self.theme_var).grid(row=0, column=1, sticky=W)
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=(8, 0))
        ttk.Button(btn_frame, text='保存', command=self._on_save, bootstyle=SUCCESS).pack(side=LEFT, padx=10)
        ttk.Button(btn_frame, text='取消', command=self.top.destroy, bootstyle=SECONDARY).pack(side=LEFT, padx=10)

    def _on_save(self):
        self.result = {'自动记录温度': bool(self.auto_temp_var.get()), '邮件提醒': bool(self.email_var.get()), '同养开始': self.tong_var.get(), '开机启动': bool(self.autostart_var.get()), '界面主题': self.theme_var.get()}
        self.top.destroy()


if __name__ == '__main__':
    app = HCBApp()
    app.run()
