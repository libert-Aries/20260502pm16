# -*- coding: utf-8 -*-
"""
GUI 界面模块
包含主界面窗口和所有用户交互逻辑
"""

import os
import re
from tkinter import (
    Tk, Frame, Button, Label, Entry, Checkbutton, Listbox,
    filedialog, ttk, IntVar, StringVar, BooleanVar,
    Scrollbar, Toplevel, Canvas, Message, LabelFrame
)
from tkinter.messagebox import showinfo, showerror, askyesno, showwarning
from typing import List, Dict, Any, Optional, Tuple

from .models import FileItem, RenameHistory
from .renamer import BatchRenamer, RenameResult


class HistoryDialog(Toplevel):
    """
    历史记录对话框
    用于显示和选择撤销操作
    """
    
    def __init__(self, parent, history: RenameHistory, callback):
        """
        初始化历史记录对话框
        
        Args:
            parent: 父窗口
            history: RenameHistory 实例
            callback: 撤销回调函数，参数为 (index_from_end, record)
        """
        super().__init__(parent)
        self.title("历史记录 - 选择要撤销的操作")
        self.geometry("600x400")
        self.resizable(True, True)
        self.transient(parent)
        self.grab_set()
        
        self.history = history
        self.callback = callback
        self.selected_index = -1
        
        self._create_widgets()
        self._load_history()
    
    def _create_widgets(self):
        """创建对话框组件"""
        # 说明标签
        lbl_info = Label(
            self, 
            text="选择要撤销的操作（从最新的开始）：",
            font=('Arial', 10)
        )
        lbl_info.pack(pady=10, padx=10, anchor='w')
        
        # 历史列表
        frame_list = Frame(self)
        frame_list.pack(fill='both', expand=True, padx=10, pady=5)
        
        scrollbar = Scrollbar(frame_list)
        scrollbar.pack(side='right', fill='y')
        
        self.listbox_history = Listbox(
            frame_list,
            yscrollcommand=scrollbar.set,
            font=('Consolas', 10),
            height=12
        )
        self.listbox_history.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.listbox_history.yview)
        
        # 绑定选择事件
        self.listbox_history.bind('<<ListboxSelect>>', self._on_select)
        
        # 详情显示
        self.lbl_detail = Label(
            self,
            text="选择一个操作查看详情",
            anchor='w',
            justify='left'
        )
        self.lbl_detail.pack(fill='x', padx=10, pady=5)
        
        # 按钮区域
        frame_buttons = Frame(self)
        frame_buttons.pack(fill='x', pady=10)
        
        self.btn_undo = Button(
            frame_buttons,
            text="撤销选中的操作",
            command=self._on_undo,
            state='disabled',
            width=20
        )
        self.btn_undo.pack(side='left', padx=20)
        
        btn_cancel = Button(
            frame_buttons,
            text="取消",
            command=self.destroy,
            width=15
        )
        btn_cancel.pack(side='right', padx=20)
    
    def _load_history(self):
        """加载历史记录到列表"""
        self.listbox_history.delete(0, 'end')
        self.records = self.history.get_all_records()
        
        if not self.records:
            self.listbox_history.insert('end', "（没有历史记录）")
            self.listbox_history.config(state='disabled')
            return
        
        for idx, record in enumerate(self.records):
            display = self.history.format_record_display(record)
            self.listbox_history.insert('end', f"{idx + 1}. {display}")
    
    def _on_select(self, event):
        """选择历史记录事件"""
        selection = self.listbox_history.curselection()
        if not selection:
            return
        
        idx = selection[0]
        if idx >= len(self.records):
            return
        
        self.selected_index = idx
        record = self.records[idx]
        
        # 显示详情
        files_info = "\n".join([
            f"  {old} → {new}" 
            for old, new in zip(record['old_names'][:5], record['new_names'][:5])
        ])
        if len(record['old_names']) > 5:
            files_info += f"\n  ... 还有 {len(record['old_names']) - 5} 个文件"
        
        detail = (
            f"操作时间: {record['timestamp'].strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"操作描述: {record['description']}\n"
            f"文件夹: {record['folder_path']}\n"
            f"文件数: {record['file_count']} 个\n"
            f"\n文件变更:\n{files_info}"
        )
        self.lbl_detail.config(text=detail)
        
        # 启用撤销按钮
        self.btn_undo.config(state='normal')
    
    def _on_undo(self):
        """撤销按钮事件"""
        if self.selected_index < 0 or self.selected_index >= len(self.records):
            return
        
        # 检查是否是最新的操作
        if self.selected_index != 0:
            showwarning(
                "警告",
                "建议从最新的操作开始撤销。\n"
                "撤销中间的操作可能会导致文件名将无法正确恢复。"
            )
        
        record = self.records[self.selected_index]
        
        # 确认
        msg = (
            f"确定要撤销此操作吗？\n\n"
            f"操作: {record['description']}\n"
            f"文件数: {record['file_count']} 个\n\n"
            f"注意：撤销后此记录将从历史中移除。"
        )
        
        if askyesno("确认撤销", msg):
            # 调用回调
            self.callback(self.selected_index, record)
            self.destroy()


class FileRenamerUI:
    """
    文件重命名工具主界面类
    提供可视化操作界面，整合所有功能模块
    """
    
    # 排序映射
    SORT_MAPPING = {
        "文件名": "name",
        "修改时间": "mod_time",
        "文件大小": "size"
    }
    
    ORDER_MAPPING = {
        "升序": False,
        "降序": True
    }
    
    # 规则顺序选项
    RULE_ORDER_OPTIONS = [
        "替换字符 → 去除括号 → 前缀序号",
        "替换字符 → 前缀序号 → 去除括号",
        "去除括号 → 替换字符 → 前缀序号",
        "去除括号 → 前缀序号 → 替换字符",
        "前缀序号 → 替换字符 → 去除括号",
        "前缀序号 → 去除括号 → 替换字符",
    ]
    
    # 规则顺序映射
    RULE_ORDER_MAPPING = {
        0: [BatchRenamer.RULE_REPLACE, BatchRenamer.RULE_BRACKETS, BatchRenamer.RULE_PREFIX],
        1: [BatchRenamer.RULE_REPLACE, BatchRenamer.RULE_PREFIX, BatchRenamer.RULE_BRACKETS],
        2: [BatchRenamer.RULE_BRACKETS, BatchRenamer.RULE_REPLACE, BatchRenamer.RULE_PREFIX],
        3: [BatchRenamer.RULE_BRACKETS, BatchRenamer.RULE_PREFIX, BatchRenamer.RULE_REPLACE],
        4: [BatchRenamer.RULE_PREFIX, BatchRenamer.RULE_REPLACE, BatchRenamer.RULE_BRACKETS],
        5: [BatchRenamer.RULE_PREFIX, BatchRenamer.RULE_BRACKETS, BatchRenamer.RULE_REPLACE],
    }
    
    def __init__(self, root: Tk):
        """
        初始化主界面
        
        Args:
            root: Tk 根窗口对象
        """
        self.root = root
        self._setup_window()
        
        # 数据
        self.folder_path = ""
        self.file_items = []
        self.filtered_items = []
        self.history = RenameHistory(max_size=10)
        
        # 可用的扩展名（用于筛选）
        self.available_extensions = []
        self.selected_extensions = []
        
        # UI 变量
        self._init_ui_variables()
        
        # 创建界面
        self._create_widgets()
        self._layout_widgets()
    
    def _setup_window(self):
        """设置窗口属性"""
        self.root.title("批量文件重命名工具 v2.0")
        self.root.geometry("1100x750")
        self.root.resizable(True, True)
        self.root.minsize(1000, 650)
    
    def _init_ui_variables(self):
        """初始化 UI 绑定变量"""
        # 前缀 + 序号
        self.var_prefix = StringVar()
        self.var_start_num = IntVar(value=1)
        self.var_padding = IntVar(value=3)
        self.var_keep_original = BooleanVar(value=True)
        
        # 去除括号
        self.var_remove_brackets = BooleanVar(value=False)
        
        # 替换字符
        self.var_old_text = StringVar()
        self.var_new_text = StringVar()
        self.var_case_sensitive = BooleanVar(value=True)
        
        # 排序筛选
        self.var_sort_by = StringVar(value="文件名")
        self.var_sort_order = StringVar(value="升序")
        
        # 规则顺序
        self.var_rule_order = IntVar(value=0)
        
        # 筛选选项
        self.var_filter_ext = StringVar(value="所有文件")
        self.var_min_size = StringVar()  # 最小大小（如 "1MB"）
        self.var_max_size = StringVar()  # 最大大小
        self.var_name_pattern = StringVar()  # 文件名模式
    
    def _create_widgets(self):
        """创建所有 UI 组件"""
        # ===== 顶部工具栏 =====
        self.frame_top = Frame(self.root)
        
        self.btn_select_folder = Button(
            self.frame_top, 
            text="📁 选择文件夹", 
            command=self._on_select_folder, 
            width=15, 
            font=('Arial', 10, 'bold')
        )
        
        self.lbl_folder = Label(
            self.frame_top, 
            text="当前文件夹: 未选择", 
            anchor='w', 
            font=('Arial', 9)
        )
        
        self.btn_refresh = Button(
            self.frame_top, 
            text="🔄 刷新", 
            command=self._on_refresh, 
            width=10
        )
        
        self.btn_undo = Button(
            self.frame_top, 
            text="↩️ 撤销 (历史)", 
            command=self._on_show_history, 
            width=15, 
            state='disabled'
        )
        
        # ===== 中间区域 =====
        self.frame_mid = Frame(self.root)
        
        # 左侧：排序 + 筛选
        self.frame_left = Frame(self.frame_mid)
        
        # --- 排序区域 ---
        self.frame_sort = LabelFrame(self.frame_left, text="排序", padx=10, pady=10)
        
        self.lbl_sort_by = Label(self.frame_sort, text="排序方式:")
        self.cmb_sort_by = ttk.Combobox(
            self.frame_sort, 
            textvariable=self.var_sort_by,
            values=["文件名", "修改时间", "文件大小"], 
            width=15, 
            state='readonly'
        )
        
        self.lbl_sort_order = Label(self.frame_sort, text="排序顺序:")
        self.cmb_sort_order = ttk.Combobox(
            self.frame_sort, 
            textvariable=self.var_sort_order,
            values=["升序", "降序"], 
            width=15, 
            state='readonly'
        )
        
        # --- 筛选区域 ---
        self.frame_filter = LabelFrame(self.frame_left, text="筛选", padx=10, pady=10)
        
        # 扩展名筛选
        self.lbl_filter_ext = Label(self.frame_filter, text="文件类型:")
        self.cmb_filter_ext = ttk.Combobox(
            self.frame_filter,
            textvariable=self.var_filter_ext,
            values=["所有文件"],
            width=15,
            state='readonly'
        )
        self.cmb_filter_ext.current(0)
        
        # 大小筛选
        self.lbl_size = Label(self.frame_filter, text="文件大小:")
        
        self.frame_size = Frame(self.frame_filter)
        self.lbl_min_size = Label(self.frame_size, text="最小:")
        self.entry_min_size = Entry(self.frame_size, textvariable=self.var_min_size, width=8)
        self.lbl_size_unit1 = Label(self.frame_size, text="KB")
        self.lbl_max_size = Label(self.frame_size, text="  最大:")
        self.entry_max_size = Entry(self.frame_size, textvariable=self.var_max_size, width=8)
        self.lbl_size_unit2 = Label(self.frame_size, text="KB")
        
        # 文件名模式
        self.lbl_name_pattern = Label(self.frame_filter, text="文件名模式:")
        self.entry_name_pattern = Entry(self.frame_filter, textvariable=self.var_name_pattern, width=18)
        self.lbl_pattern_hint = Label(
            self.frame_filter, 
            text="（支持正则表达式，如 ^IMG）",
            font=('Arial', 8),
            fg='gray'
        )
        
        # 应用筛选按钮
        self.btn_apply_filter = Button(
            self.frame_filter, 
            text="应用排序和筛选", 
            command=self._on_apply_filter, 
            width=18
        )
        
        # 右侧：文件列表
        self.frame_list = LabelFrame(self.frame_mid, text="文件列表 (蓝色=将被修改)", padx=5, pady=5)
        
        # 列表头部
        self.frame_headers = Frame(self.frame_list)
        self.lbl_col1 = Label(self.frame_headers, text="序号", width=6, relief='ridge')
        self.lbl_col2 = Label(self.frame_headers, text="原文件名", width=38, relief='ridge')
        self.lbl_col3 = Label(self.frame_headers, text="新文件名", width=38, relief='ridge')
        self.lbl_col4 = Label(self.frame_headers, text="大小", width=10, relief='ridge')
        self.lbl_col5 = Label(self.frame_headers, text="修改时间", width=18, relief='ridge')
        
        # 列表框和滚动条
        self.frame_listbox = Frame(self.frame_list)
        self.scrollbar_y = Scrollbar(self.frame_listbox, orient='vertical')
        self.scrollbar_x = Scrollbar(self.frame_listbox, orient='horizontal')
        
        self.listbox_files = Listbox(
            self.frame_listbox, 
            yscrollcommand=self.scrollbar_y.set,
            xscrollcommand=self.scrollbar_x.set,
            width=110, 
            height=14, 
            font=('Consolas', 9)
        )
        self.scrollbar_y.config(command=self.listbox_files.yview)
        self.scrollbar_x.config(command=self.listbox_files.xview)
        
        # 统计信息
        self.lbl_stats = Label(
            self.frame_list,
            text="总计: 0 个文件",
            anchor='w',
            font=('Arial', 9)
        )
        
        # ===== 底部区域 =====
        self.frame_bottom = Frame(self.root)
        
        # 规则顺序设置
        self.frame_rule_order = LabelFrame(self.frame_bottom, text="规则应用顺序", padx=10, pady=5)
        
        self.lbl_rule_order = Label(self.frame_rule_order, text="执行顺序:")
        self.cmb_rule_order = ttk.Combobox(
            self.frame_rule_order,
            textvariable=self.var_rule_order,
            values=self.RULE_ORDER_OPTIONS,
            width=45,
            state='readonly'
        )
        self.cmb_rule_order.current(0)
        
        # 规则设置区域
        self.frame_rules = Frame(self.frame_bottom)
        
        # --- 前缀 + 序号 ---
        self.frame_prefix = LabelFrame(self.frame_rules, text="前缀 + 序号", padx=5, pady=5)
        
        self.lbl_prefix = Label(self.frame_prefix, text="前缀:")
        self.entry_prefix = Entry(self.frame_prefix, textvariable=self.var_prefix, width=15)
        
        self.lbl_start = Label(self.frame_prefix, text="起始:")
        self.entry_start = Entry(self.frame_prefix, textvariable=self.var_start_num, width=6)
        
        self.lbl_pad = Label(self.frame_prefix, text="位数:")
        self.entry_pad = Entry(self.frame_prefix, textvariable=self.var_padding, width=4)
        
        self.chk_keep_original = Checkbutton(
            self.frame_prefix, 
            text="保留原名", 
            variable=self.var_keep_original
        )
        
        # --- 去除括号 ---
        self.frame_brackets = LabelFrame(self.frame_rules, text="去除括号", padx=5, pady=5)
        self.chk_remove_brackets = Checkbutton(
            self.frame_brackets, 
            text="移除括号()[]{}及内容",
            variable=self.var_remove_brackets
        )
        
        # --- 替换字符 ---
        self.frame_replace = LabelFrame(self.frame_rules, text="替换字符", padx=5, pady=5)
        
        self.lbl_old = Label(self.frame_replace, text="查找:")
        self.entry_old = Entry(self.frame_replace, textvariable=self.var_old_text, width=12)
        
        self.lbl_new = Label(self.frame_replace, text="→")
        self.entry_new = Entry(self.frame_replace, textvariable=self.var_new_text, width=12)
        
        self.chk_case = Checkbutton(
            self.frame_replace, 
            text="区分大小写",
            variable=self.var_case_sensitive
        )
        
        # 操作按钮区域
        self.frame_actions = Frame(self.frame_bottom)
        
        self.btn_preview = Button(
            self.frame_actions, 
            text="👁️ 预览效果", 
            command=self._on_preview, 
            width=15, 
            font=('Arial', 10, 'bold')
        )
        
        self.btn_execute = Button(
            self.frame_actions, 
            text="✅ 执行重命名", 
            command=self._on_execute, 
            width=15, 
            font=('Arial', 10, 'bold'),
            bg='#4CAF50', 
            fg='white'
        )
        
        self.btn_clear = Button(
            self.frame_actions, 
            text="🗑️ 清空预览", 
            command=self._on_clear_preview, 
            width=12
        )
    
    def _layout_widgets(self):
        """布局所有 UI 组件"""
        # ===== 顶部工具栏 =====
        self.frame_top.pack(fill='x', padx=10, pady=10)
        self.btn_select_folder.pack(side='left', padx=5)
        self.lbl_folder.pack(side='left', padx=10, fill='x', expand=True)
        self.btn_refresh.pack(side='right', padx=5)
        self.btn_undo.pack(side='right', padx=5)
        
        # ===== 中间区域 =====
        self.frame_mid.pack(fill='both', expand=True, padx=10, pady=5)
        
        # 左侧：排序+筛选
        self.frame_left.pack(side='left', fill='y', padx=5)
        
        # 排序
        self.frame_sort.pack(fill='x', pady=5)
        self.lbl_sort_by.pack(anchor='w', pady=2)
        self.cmb_sort_by.pack(pady=2)
        self.lbl_sort_order.pack(anchor='w', pady=2)
        self.cmb_sort_order.pack(pady=2)
        
        # 筛选
        self.frame_filter.pack(fill='x', pady=5)
        self.lbl_filter_ext.pack(anchor='w', pady=2)
        self.cmb_filter_ext.pack(pady=2)
        self.lbl_size.pack(anchor='w', pady=2)
        
        self.frame_size.pack(fill='x', pady=2)
        self.lbl_min_size.pack(side='left')
        self.entry_min_size.pack(side='left', padx=2)
        self.lbl_size_unit1.pack(side='left')
        self.lbl_max_size.pack(side='left')
        self.entry_max_size.pack(side='left', padx=2)
        self.lbl_size_unit2.pack(side='left')
        
        self.lbl_name_pattern.pack(anchor='w', pady=2)
        self.entry_name_pattern.pack(fill='x', pady=2)
        self.lbl_pattern_hint.pack(anchor='w')
        
        self.btn_apply_filter.pack(pady=10)
        
        # 右侧：文件列表
        self.frame_list.pack(side='right', fill='both', expand=True, padx=5)
        
        # 列表头部
        self.frame_headers.pack(fill='x')
        self.lbl_col1.pack(side='left')
        self.lbl_col2.pack(side='left', fill='x', expand=True)
        self.lbl_col3.pack(side='left', fill='x', expand=True)
        self.lbl_col4.pack(side='left')
        self.lbl_col5.pack(side='left')
        
        # 列表框
        self.frame_listbox.pack(fill='both', expand=True)
        self.scrollbar_y.pack(side='right', fill='y')
        self.scrollbar_x.pack(side='bottom', fill='x')
        self.listbox_files.pack(side='left', fill='both', expand=True)
        
        # 统计信息
        self.lbl_stats.pack(fill='x', pady=2)
        
        # ===== 底部区域 =====
        self.frame_bottom.pack(fill='x', padx=10, pady=10)
        
        # 规则顺序
        self.frame_rule_order.pack(fill='x', pady=5)
        self.lbl_rule_order.pack(side='left', padx=5)
        self.cmb_rule_order.pack(side='left', padx=5)
        
        # 规则区域
        self.frame_rules.pack(fill='x', pady=5)
        
        # 前缀规则
        self.frame_prefix.pack(side='left', fill='y', padx=5)
        self.lbl_prefix.pack(side='left', padx=2)
        self.entry_prefix.pack(side='left', padx=2)
        self.lbl_start.pack(side='left', padx=2)
        self.entry_start.pack(side='left', padx=2)
        self.lbl_pad.pack(side='left', padx=2)
        self.entry_pad.pack(side='left', padx=2)
        self.chk_keep_original.pack(side='left', padx=10)
        
        # 移除括号
        self.frame_brackets.pack(side='left', fill='y', padx=5)
        self.chk_remove_brackets.pack(anchor='w')
        
        # 替换字符
        self.frame_replace.pack(side='left', fill='y', padx=5)
        self.lbl_old.pack(side='left', padx=2)
        self.entry_old.pack(side='left', padx=2)
        self.lbl_new.pack(side='left', padx=2)
        self.entry_new.pack(side='left', padx=2)
        self.chk_case.pack(side='left', padx=10)
        
        # 操作按钮
        self.frame_actions.pack(fill='x', pady=10)
        self.btn_preview.pack(side='left', padx=10)
        self.btn_execute.pack(side='left', padx=10)
        self.btn_clear.pack(side='left', padx=10)
    
    # ===== 事件处理方法 =====
    
    def _on_select_folder(self):
        """选择文件夹按钮事件"""
        folder = filedialog.askdirectory(title="选择包含需要重命名文件的文件夹")
        if folder:
            self.folder_path = folder
            self.lbl_folder.config(text=f"当前文件夹: {folder}")
            self._load_files()
    
    def _on_refresh(self):
        """刷新按钮事件"""
        if self.folder_path:
            self._load_files()
        else:
            showinfo("提示", "请先选择文件夹")
    
    def _on_apply_filter(self):
        """应用排序和筛选按钮事件"""
        if not self.file_items:
            showinfo("提示", "请先加载文件")
            return
        
        # 获取筛选条件
        extensions = None
        if self.var_filter_ext.get() != "所有文件":
            ext = self.var_filter_ext.get()
            extensions = [ext] if ext.startswith('.') else ['.' + ext]
        
        # 解析大小（KB 转字节）
        min_size = None
        max_size = None
        
        min_size_text = self.var_min_size.get().strip()
        if min_size_text:
            try:
                min_size = int(float(min_size_text) * 1024)  # KB → 字节
            except ValueError:
                pass
        
        max_size_text = self.var_max_size.get().strip()
        if max_size_text:
            try:
                max_size = int(float(max_size_text) * 1024)
            except ValueError:
                pass
        
        # 文件名模式
        name_pattern = self.var_name_pattern.get().strip() or None
        
        # 先筛选
        filtered = BatchRenamer.filter_files(
            self.file_items,
            extensions=extensions,
            min_size=min_size,
            max_size=max_size,
            name_pattern=name_pattern,
            case_sensitive=False
        )
        
        # 再排序
        sort_by = self.SORT_MAPPING.get(self.var_sort_by.get(), "name")
        reverse = self.ORDER_MAPPING.get(self.var_sort_order.get(), False)
        
        self.filtered_items = BatchRenamer.sort_files(
            filtered,
            sort_by=sort_by,
            reverse=reverse
        )
        
        self._refresh_file_list()
        showinfo("提示", f"筛选后共 {len(self.filtered_items)} 个文件")
    
    def _on_preview(self):
        """预览效果按钮事件"""
        if not self.filtered_items:
            showinfo("提示", "请先加载文件")
            return
        
        # 获取规则参数
        rules = self._get_rules_from_ui()
        
        # 检查是否有任何规则
        has_rules = any([
            rules['prefix'].strip(),
            rules['remove_brackets'],
            rules['old_text']
        ])
        
        if not has_rules:
            showerror("错误", "请至少设置一个重命名规则")
            return
        
        # 获取规则顺序
        rule_order_idx = self.var_rule_order.get()
        rule_order = self.RULE_ORDER_MAPPING.get(rule_order_idx, None)
        
        # 应用规则（预览模式）
        _, result = BatchRenamer.apply_rules(
            self.filtered_items,
            **rules,
            rule_order=rule_order,
            dry_run=True
        )
        
        self._refresh_file_list()
        
        # 检查是否有问题
        if result.has_issues():
            msg = f"预览完成，但发现以下问题：\n\n"
            
            if result.conflicts:
                msg += f"⚠️ 冲突 ({len(result.conflicts)} 个):\n"
                for c in result.conflicts[:5]:
                    msg += f"   {c}\n"
                if len(result.conflicts) > 5:
                    msg += f"   ... 还有 {len(result.conflicts) - 5} 个冲突\n"
                msg += "\n"
            
            if result.empty_names:
                msg += f"⚠️ 空文件名警告 ({len(result.empty_names)} 个):\n"
                for e in result.empty_names[:5]:
                    msg += f"   {e}\n"
                if len(result.empty_names) > 5:
                    msg += f"   ... 还有 {len(result.empty_names) - 5} 个\n"
            
            msg += f"\n将被修改的文件数: {result.success_count}"
            msg += "\n\n请确认后再执行，或者修改规则。"
            
            showwarning("预览完成（有警告）", msg)
        else:
            showinfo(
                "预览完成", 
                f"共有 {result.success_count} 个文件将被重命名\n"
                f"（蓝色高亮 + ▶ 符号标记）\n\n"
                f"未发现冲突或问题。"
            )
    
    def _on_clear_preview(self):
        """清空预览按钮事件"""
        for item in self.filtered_items:
            item.new_name = None
        self._refresh_file_list()
    
    def _on_execute(self):
        """执行重命名按钮事件"""
        if not self.filtered_items:
            showinfo("提示", "请先加载文件")
            return
        
        # 检查是否有预览
        changed_items = [item for item in self.filtered_items if item.is_changed()]
        
        if not changed_items:
            showinfo("提示", "没有需要重命名的文件，请先点击\"预览效果\"")
            return
        
        # 再次检测冲突
        conflicts, _ = BatchRenamer._detect_conflicts(self.filtered_items)
        if conflicts:
            msg = "发现重命名冲突！以下文件名重复：\n\n"
            for new_name, old_names in conflicts.items():
                msg += f"'{new_name}' 由 {len(old_names)} 个文件使用：\n"
                msg += f"   {', '.join(old_names[:3])}\n"
            msg += "\n请修改规则后再执行。"
            showerror("冲突检测失败", msg)
            return
        
        # 确认对话框
        msg = self._build_confirm_message(changed_items)
        
        if not askyesno("确认重命名", msg):
            return
        
        # 执行重命名（使用安全版本）
        _, result = BatchRenamer.execute_rename_safe(
            self.filtered_items,
            only_changed=True
        )
        
        # 保存历史记录（只保存成功的）
        if result.success_count > 0:
            # 生成描述
            desc_parts = []
            if self.var_prefix.get().strip():
                desc_parts.append(f"前缀'{self.var_prefix.get().strip()}'")
            if self.var_remove_brackets.get():
                desc_parts.append("去括号")
            if self.var_old_text.get():
                desc_parts.append(f"替换'{self.var_old_text.get()}'")
            
            description = "、".join(desc_parts) if desc_parts else f"重命名 {result.success_count} 个文件"
            
            self.history.add_record(
                result.old_names,
                result.new_names,
                self.folder_path,
                description
            )
            self.btn_undo.config(state='normal')
        
        # 刷新列表
        self._refresh_file_list()
        
        # 显示结果
        self._show_result_message(result)
    
    def _on_show_history(self):
        """显示历史记录对话框"""
        if not self.history.has_history():
            showinfo("提示", "没有可撤销的操作")
            return
        
        # 打开历史记录对话框
        dialog = HistoryDialog(
            self.root,
            self.history,
            self._do_undo
        )
    
    def _do_undo(self, index_from_end: int, record: Dict[str, Any]):
        """
        执行撤销操作
        
        重要：如果选择撤销不是最新的操作，需要同时撤销该操作之后的所有操作。
        因为后续操作可能已经修改了文件名，导致之前的操作无法直接撤销。
        
        例如：
        - 操作1: A→1, B→2
        - 操作2: 1→X, 2→Y
        要撤销操作1，必须先撤销操作2，否则文件 1, 2 不存在。
        
        Args:
            index_from_end: 从末尾开始的索引（0=最新，1=倒数第二，...）
            record: 选中的历史记录
        """
        total_steps = index_from_end + 1
        
        # 如果不是最新的操作，需要确认多步撤销
        if index_from_end > 0:
            msg = (
                f"您选择撤销第 {index_from_end + 1} 步操作。\n\n"
                f"⚠️ 重要提示：\n"
                f"由于之后的 {index_from_end} 步操作可能已修改了文件名，\n"
                f"必须同时撤销之后的所有操作才能正确恢复。\n\n"
                f"📋 撤销计划：\n"
                f"  总共撤销 {total_steps} 步操作\n"
                f"  从最新的操作开始，依次撤销到您选择的操作\n\n"
                f"确定继续吗？"
            )
            if not askyesno("确认多步撤销", msg):
                return
        
        # 依次撤销每一步，从最新的开始
        total_success = 0
        total_error = 0
        all_errors = []
        steps_actual = 0
        
        for step in range(total_steps):
            # 获取最新的记录
            last_record = self.history.get_last_record()
            if not last_record:
                break
            
            steps_actual += 1
            
            # 执行撤销
            success_count, error_count, errors = BatchRenamer.execute_undo(
                old_names=last_record['old_names'],
                new_names=last_record['new_names'],
                folder_path=last_record['folder_path']
            )
            
            total_success += success_count
            total_error += error_count
            all_errors.extend(errors)
            
            # 无论成功失败，都移除这条记录
            # （如果失败了，记录可能已不一致，继续使用会有问题）
            self.history.pop_last_record()
        
        # 更新按钮状态
        if not self.history.has_history():
            self.btn_undo.config(state='disabled')
        
        # 刷新文件列表
        if self.folder_path == record['folder_path']:
            self._load_files()
        
        # 显示结果
        if total_steps > 1:
            result_msg = (
                f"多步撤销完成！\n"
                f"已撤销 {steps_actual} 步操作\n"
                f"成功: {total_success} 个文件"
            )
            if total_error > 0:
                result_msg += f"\n失败: {total_error} 个文件"
            
            if total_error > 0:
                showerror("多步撤销结果", result_msg)
            else:
                showinfo("多步撤销结果", result_msg)
        else:
            # 单步撤销，使用原有显示逻辑
            self._show_undo_result(total_success, total_error, all_errors)
    
    # ===== 辅助方法 =====
    
    def _load_files(self):
        """加载文件夹中的文件"""
        if not self.folder_path:
            return
        
        try:
            self.file_items = []
            for filename in os.listdir(self.folder_path):
                full_path = os.path.join(self.folder_path, filename)
                if os.path.isfile(full_path):
                    self.file_items.append(FileItem(full_path))
            
            # 获取可用的扩展名
            self.available_extensions = BatchRenamer.get_available_extensions(self.file_items)
            
            # 更新扩展名下拉框
            ext_values = ["所有文件"] + self.available_extensions
            self.cmb_filter_ext.config(values=ext_values)
            
            self.filtered_items = self.file_items.copy()
            self._refresh_file_list()
            
            showinfo("提示", f"已加载 {len(self.file_items)} 个文件")
            
        except Exception as e:
            showerror("错误", f"加载文件失败: {str(e)}")
    
    def _refresh_file_list(self):
        """刷新列表框显示"""
        self.listbox_files.delete(0, 'end')
        
        format_str = "{:<6} {:<38} {:<38} {:<10} {:<18}"
        
        for idx, item in enumerate(self.filtered_items, 1):
            new_name = item.get_new_name()
            is_changed = item.is_changed()
            
            # 标记变化的文件
            prefix = "▶ " if is_changed else "  "
            
            # 处理长文件名显示
            orig_display = (item.original_name[:36] + "..") \
                if len(item.original_name) > 38 else item.original_name
            new_display = (new_name[:36] + "..") \
                if len(new_name) > 38 else new_name
            
            row = format_str.format(
                prefix + str(idx),
                orig_display,
                new_display,
                item.get_size_str(),
                item.get_mod_time_str()
            )
            self.listbox_files.insert('end', row)
            
            # 如果文件名有变化，用不同颜色标记
            if is_changed:
                self.listbox_files.itemconfig('end', {'fg': 'blue', 'bg': '#e8f4e8'})
        
        # 更新统计
        changed_count = sum(1 for item in self.filtered_items if item.is_changed())
        total_count = len(self.filtered_items)
        if total_count > 0:
            self.lbl_stats.config(
                text=f"总计: {total_count} 个文件 | 已选择: {changed_count} 个将被重命名"
            )
        else:
            self.lbl_stats.config(text="总计: 0 个文件")
    
    def _get_rules_from_ui(self) -> Dict[str, Any]:
        """从 UI 获取规则参数"""
        return {
            'prefix': self.var_prefix.get(),
            'start_num': self.var_start_num.get(),
            'padding': self.var_padding.get(),
            'keep_original': self.var_keep_original.get(),
            'remove_brackets': self.var_remove_brackets.get(),
            'old_text': self.var_old_text.get(),
            'new_text': self.var_new_text.get(),
            'case_sensitive': self.var_case_sensitive.get(),
        }
    
    def _build_confirm_message(self, changed_items: List[FileItem]) -> str:
        """构建确认对话框消息"""
        msg = f"即将重命名 {len(changed_items)} 个文件：\n\n"
        
        for item in changed_items[:10]:
            msg += f"  {item.original_name} → {item.get_new_name()}\n"
        
        if len(changed_items) > 10:
            msg += f"  ... 还有 {len(changed_items) - 10} 个文件\n"
        
        msg += "\n确认执行吗？"
        return msg
    
    def _show_result_message(self, result: RenameResult):
        """显示执行结果消息"""
        result_msg = f"重命名完成！\n成功: {result.success_count} 个文件"
        
        if result.error_count > 0:
            result_msg += f"\n失败: {result.error_count} 个文件\n\n错误详情:\n"
            result_msg += "\n".join(result.errors[:10])
            if len(result.errors) > 10:
                result_msg += f"\n... 还有 {len(result.errors) - 10} 个错误"
            
            showerror("执行结果", result_msg)
        else:
            showinfo("执行结果", result_msg)
    
    def _show_undo_result(self, success_count: int, error_count: int, errors: List[str]):
        """显示撤销结果消息"""
        result_msg = f"撤销完成！\n成功: {success_count} 个文件"
        
        if error_count > 0:
            result_msg += f"\n失败: {error_count} 个文件\n\n错误详情:\n"
            result_msg += "\n".join(errors[:10])
            showerror("撤销结果", result_msg)
        else:
            showinfo("撤销结果", result_msg)
