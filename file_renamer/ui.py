# -*- coding: utf-8 -*-
"""
GUI 界面模块
包含主界面窗口和所有用户交互逻辑
"""

import os
from tkinter import (
    Tk, Frame, Button, Label, Entry, Checkbutton, Listbox,
    filedialog, ttk, IntVar, StringVar, BooleanVar,
    Scrollbar
)
from tkinter.messagebox import showinfo, showerror, askyesno

from .models import FileItem, RenameHistory
from .renamer import BatchRenamer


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
        
        # UI 变量
        self._init_ui_variables()
        
        # 创建界面
        self._create_widgets()
        self._layout_widgets()
    
    def _setup_window(self):
        """设置窗口属性"""
        self.root.title("批量文件重命名工具 v1.0")
        self.root.geometry("1000x700")
        self.root.resizable(True, True)
        self.root.minsize(900, 600)
        
        # 设置窗口图标（如果有）
        try:
            # self.root.iconbitmap('icon.ico')
            pass
        except:
            pass
    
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
            text="↩️ 撤销", 
            command=self._on_undo, 
            width=10, 
            state='disabled'
        )
        
        # ===== 中间区域：文件列表 =====
        self.frame_mid = Frame(self.root)
        
        # 左侧筛选条件
        self.frame_filter = LabelFrame(self.frame_mid, text="排序筛选", padx=10, pady=10)
        
        self.lbl_sort_by = Label(self.frame_filter, text="排序方式:")
        self.cmb_sort_by = ttk.Combobox(
            self.frame_filter, 
            textvariable=self.var_sort_by,
            values=["文件名", "修改时间", "文件大小"], 
            width=15, 
            state='readonly'
        )
        
        self.lbl_sort_order = Label(self.frame_filter, text="排序顺序:")
        self.cmb_sort_order = ttk.Combobox(
            self.frame_filter, 
            textvariable=self.var_sort_order,
            values=["升序", "降序"], 
            width=15, 
            state='readonly'
        )
        
        self.btn_apply_filter = Button(
            self.frame_filter, 
            text="应用排序", 
            command=self._on_apply_filter, 
            width=15
        )
        
        # 右侧文件列表
        self.frame_list = LabelFrame(self.frame_mid, text="文件列表 (操作前预览)", padx=5, pady=5)
        
        # 列表头部
        self.frame_headers = Frame(self.frame_list)
        self.lbl_col1 = Label(self.frame_headers, text="序号", width=6, relief='ridge')
        self.lbl_col2 = Label(self.frame_headers, text="原文件名", width=35, relief='ridge')
        self.lbl_col3 = Label(self.frame_headers, text="新文件名", width=35, relief='ridge')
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
            width=100, 
            height=15, 
            font=('Consolas', 9)
        )
        self.scrollbar_y.config(command=self.listbox_files.yview)
        self.scrollbar_x.config(command=self.listbox_files.xview)
        
        # ===== 底部：重命名规则和操作按钮 =====
        self.frame_bottom = Frame(self.root)
        
        # 规则设置区域
        self.frame_rules = LabelFrame(self.frame_bottom, text="重命名规则", padx=10, pady=10)
        
        # --- 前缀 + 序号 ---
        self.frame_prefix = LabelFrame(self.frame_rules, text="前缀 + 序号", padx=5, pady=5)
        
        self.lbl_prefix = Label(self.frame_prefix, text="前缀:")
        self.entry_prefix = Entry(self.frame_prefix, textvariable=self.var_prefix, width=15)
        
        self.lbl_start = Label(self.frame_prefix, text="起始序号:")
        self.entry_start = Entry(self.frame_prefix, textvariable=self.var_start_num, width=8)
        
        self.lbl_pad = Label(self.frame_prefix, text="位数:")
        self.entry_pad = Entry(self.frame_prefix, textvariable=self.var_padding, width=5)
        
        self.chk_keep_original = Checkbutton(
            self.frame_prefix, 
            text="保留原文件名", 
            variable=self.var_keep_original
        )
        
        # --- 去除括号 ---
        self.frame_brackets = LabelFrame(self.frame_rules, text="去除括号", padx=5, pady=5)
        self.chk_remove_brackets = Checkbutton(
            self.frame_brackets, 
            text="移除括号及其内部内容 (支持() [] {})",
            variable=self.var_remove_brackets
        )
        
        # --- 替换字符 ---
        self.frame_replace = LabelFrame(self.frame_rules, text="替换字符", padx=5, pady=5)
        
        self.lbl_old = Label(self.frame_replace, text="查找:")
        self.entry_old = Entry(self.frame_replace, textvariable=self.var_old_text, width=15)
        
        self.lbl_new = Label(self.frame_replace, text="替换为:")
        self.entry_new = Entry(self.frame_replace, textvariable=self.var_new_text, width=15)
        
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
            width=15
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
        
        # 左侧筛选
        self.frame_filter.pack(side='left', fill='y', padx=5)
        self.lbl_sort_by.pack(anchor='w', pady=2)
        self.cmb_sort_by.pack(pady=2)
        self.lbl_sort_order.pack(anchor='w', pady=2)
        self.cmb_sort_order.pack(pady=2)
        self.btn_apply_filter.pack(pady=10)
        
        # 右侧文件列表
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
        
        # ===== 底部区域 =====
        self.frame_bottom.pack(fill='x', padx=10, pady=10)
        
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
        """应用排序按钮事件"""
        if not self.file_items:
            showinfo("提示", "请先加载文件")
            return
        
        sort_by = self.SORT_MAPPING.get(self.var_sort_by.get(), "name")
        reverse = self.ORDER_MAPPING.get(self.var_sort_order.get(), False)
        
        # 使用 BatchRenamer 进行排序
        self.filtered_items = BatchRenamer.sort_files(
            self.file_items, 
            sort_by=sort_by, 
            reverse=reverse
        )
        
        self._refresh_file_list()
    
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
        
        # 应用规则（预览模式）
        _, changed_count = BatchRenamer.apply_rules(
            self.filtered_items,
            **rules,
            dry_run=True
        )
        
        self._refresh_file_list()
        
        showinfo(
            "预览完成", 
            f"共有 {changed_count} 个文件将被重命名\n"
            f"（蓝色高亮 + ▶ 符号标记的是将被修改的文件）"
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
        
        # 确认对话框
        msg = self._build_confirm_message(changed_items)
        
        if not askyesno("确认重命名", msg):
            return
        
        # 执行重命名
        old_names, new_names, success_count, error_count, errors = \
            BatchRenamer.execute_rename(self.filtered_items, only_changed=True)
        
        # 保存历史记录（只保存成功的）
        if success_count > 0:
            self.history.add_record(old_names, new_names, self.folder_path)
            self.btn_undo.config(state='normal')
        
        # 刷新列表
        self._refresh_file_list()
        
        # 显示结果
        self._show_result_message(success_count, error_count, errors)
    
    def _on_undo(self):
        """撤销按钮事件"""
        if not self.history.has_history():
            showinfo("提示", "没有可撤销的操作")
            return
        
        record = self.history.get_last_record()
        if not record:
            return
        
        # 确认对话框
        msg = (
            f"将撤销上一次重命名操作\n\n"
            f"涉及文件数: {len(record['old_names'])} 个\n"
            f"文件夹: {record['folder_path']}\n\n"
            f"确认撤销吗？"
        )
        
        if not askyesno("确认撤销", msg):
            return
        
        # 执行撤销
        success_count, error_count, errors = BatchRenamer.execute_undo(
            old_names=record['old_names'],
            new_names=record['new_names'],
            folder_path=record['folder_path']
        )
        
        # 移除历史记录
        if success_count > 0:
            self.history.pop_last_record()
            if not self.history.has_history():
                self.btn_undo.config(state='disabled')
        
        # 刷新
        if self.folder_path == record['folder_path']:
            self._load_files()
        
        # 显示结果
        self._show_undo_result(success_count, error_count, errors)
    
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
            
            self.filtered_items = self.file_items.copy()
            self._refresh_file_list()
            
            showinfo("提示", f"已加载 {len(self.file_items)} 个文件")
            
        except Exception as e:
            showerror("错误", f"加载文件失败: {str(e)}")
    
    def _refresh_file_list(self):
        """刷新列表框显示"""
        self.listbox_files.delete(0, 'end')
        
        format_str = "{:<6} {:<35} {:<35} {:<10} {:<18}"
        
        for idx, item in enumerate(self.filtered_items, 1):
            new_name = item.get_new_name()
            is_changed = item.is_changed()
            
            # 标记变化的文件
            prefix = "▶ " if is_changed else "  "
            
            # 处理长文件名显示
            orig_display = (item.original_name[:33] + "..") \
                if len(item.original_name) > 35 else item.original_name
            new_display = (new_name[:33] + "..") \
                if len(new_name) > 35 else new_name
            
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
    
    def _get_rules_from_ui(self) -> dict:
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
    
    def _build_confirm_message(self, changed_items: list) -> str:
        """构建确认对话框消息"""
        msg = f"即将重命名 {len(changed_items)} 个文件：\n\n"
        
        for item in changed_items[:10]:
            msg += f"  {item.original_name} → {item.get_new_name()}\n"
        
        if len(changed_items) > 10:
            msg += f"  ... 还有 {len(changed_items) - 10} 个文件\n"
        
        msg += "\n确认执行吗？"
        return msg
    
    def _show_result_message(self, success_count: int, error_count: int, errors: list):
        """显示执行结果消息"""
        result_msg = f"重命名完成！\n成功: {success_count} 个文件"
        
        if error_count > 0:
            result_msg += f"\n失败: {error_count} 个文件\n\n错误详情:\n"
            result_msg += "\n".join(errors[:10])
            if len(errors) > 10:
                result_msg += f"\n... 还有 {len(errors) - 10} 个错误"
            
            showerror("执行结果", result_msg)
        else:
            showinfo("执行结果", result_msg)
    
    def _show_undo_result(self, success_count: int, error_count: int, errors: list):
        """显示撤销结果消息"""
        result_msg = f"撤销完成！\n成功: {success_count} 个文件"
        
        if error_count > 0:
            result_msg += f"\n失败: {error_count} 个文件\n\n错误详情:\n"
            result_msg += "\n".join(errors[:10])
            showerror("撤销结果", result_msg)
        else:
            showinfo("撤销结果", result_msg)
