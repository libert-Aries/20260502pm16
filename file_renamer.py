#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量文件重命名工具
支持多种重命名规则、预览功能、排序筛选和撤销操作
"""

import os
import re
import shutil
import threading
from datetime import datetime
from tkinter import (
    Tk, Frame, Button, Label, Entry, Checkbutton, Listbox,
    filedialog, messagebox, ttk, IntVar, StringVar, BooleanVar,
    Scrollbar, PhotoImage
)
from tkinter.messagebox import showinfo, showerror, askyesno


class RenameHistory:
    """重命名历史记录，用于撤销操作"""
    
    def __init__(self):
        self.history = []
        self.max_size = 10  # 最多保存10次操作历史
    
    def add_record(self, old_names, new_names, folder_path):
        """添加重命名记录"""
        if len(self.history) >= self.max_size:
            self.history.pop(0)
        self.history.append({
            'old_names': old_names.copy(),
            'new_names': new_names.copy(),
            'folder_path': folder_path
        })
    
    def has_history(self):
        """检查是否有可撤销的记录"""
        return len(self.history) > 0
    
    def get_last_record(self):
        """获取最后一条记录"""
        if self.has_history():
            return self.history[-1]
        return None
    
    def pop_last_record(self):
        """弹出最后一条记录（撤销后移除）"""
        if self.has_history():
            return self.history.pop()
        return None


class FileItem:
    """文件项类，存储文件信息"""
    
    def __init__(self, file_path):
        self.full_path = file_path
        self.folder_path, self.original_name = os.path.split(file_path)
        self.name, self.ext = os.path.splitext(self.original_name)
        self.new_name = None
        
        # 文件属性
        stat = os.stat(file_path)
        self.size = stat.st_size
        self.mod_time = stat.st_mtime
        self.is_file = os.path.isfile(file_path)
    
    def get_size_str(self):
        """获取格式化的文件大小"""
        size = self.size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"
    
    def get_mod_time_str(self):
        """获取格式化的修改时间"""
        return datetime.fromtimestamp(self.mod_time).strftime('%Y-%m-%d %H:%M:%S')
    
    def get_new_name(self):
        """获取新文件名（如果有）"""
        if self.new_name:
            return self.new_name + self.ext
        return self.original_name


class BatchRenamer:
    """批量重命名核心逻辑"""
    
    @staticmethod
    def remove_brackets(name):
        """移除括号及其内容"""
        # 移除圆括号、方括号、花括号及其内容
        patterns = [
            r'\([^)]*\)',   # 圆括号 (xxx)
            r'\[[^\]]*\]',  # 方括号 [xxx]
            r'\{[^}]*\}',   # 花括号 {xxx}
        ]
        result = name
        for pattern in patterns:
            result = re.sub(pattern, '', result)
        # 清理多余的空格
        result = re.sub(r'\s+', ' ', result).strip()
        return result
    
    @staticmethod
    def replace_text(name, old_text, new_text, case_sensitive=True):
        """替换文本"""
        if case_sensitive:
            return name.replace(old_text, new_text)
        else:
            # 大小写不敏感替换
            pattern = re.compile(re.escape(old_text), re.IGNORECASE)
            return pattern.sub(new_text, name)
    
    @staticmethod
    def add_prefix_sequence(name, prefix, start_num, padding=3, keep_original=True):
        """添加前缀 + 序号
        keep_original: True=保留原名，False=仅用前缀序号
        """
        sequence = str(start_num).zfill(padding)
        if keep_original:
            return f"{prefix}{sequence}_{name}"
        else:
            return f"{prefix}{sequence}"


class FileRenamerUI:
    """主界面类"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("批量文件重命名工具")
        self.root.geometry("1000x700")
        self.root.resizable(True, True)
        
        # 数据
        self.folder_path = ""
        self.file_items = []
        self.filtered_items = []
        self.history = RenameHistory()
        
        # UI变量
        self.var_prefix = StringVar()
        self.var_start_num = IntVar(value=1)
        self.var_padding = IntVar(value=3)
        self.var_keep_original = BooleanVar(value=True)
        self.var_remove_brackets = BooleanVar(value=False)
        self.var_old_text = StringVar()
        self.var_new_text = StringVar()
        self.var_case_sensitive = BooleanVar(value=True)
        self.var_sort_by = StringVar(value="name")
        self.var_sort_order = StringVar(value="asc")
        
        # 创建界面
        self._create_menu()
        self._create_widgets()
        self._pack_widgets()
        
        # 绑定事件
        self._bind_events()
    
    def _create_menu(self):
        """创建菜单栏"""
        pass  # 暂不使用菜单栏
    
    def _create_widgets(self):
        """创建所有UI组件"""
        # 顶部工具栏
        self.frame_top = Frame(self.root)
        
        self.btn_select_folder = Button(
            self.frame_top, text="📁 选择文件夹", 
            command=self._select_folder, width=15, font=('Arial', 10, 'bold')
        )
        self.lbl_folder = Label(
            self.frame_top, text="当前文件夹: 未选择", 
            anchor='w', font=('Arial', 9)
        )
        self.btn_refresh = Button(
            self.frame_top, text="🔄 刷新", 
            command=self._refresh_files, width=10
        )
        self.btn_undo = Button(
            self.frame_top, text="↩️ 撤销", 
            command=self._undo_rename, width=10, state='disabled'
        )
        
        # 中间区域：文件列表
        self.frame_mid = Frame(self.root)
        
        # 左侧筛选条件
        self.frame_filter = LabelFrame(self.frame_mid, text="排序筛选", padx=10, pady=10)
        
        self.lbl_sort_by = Label(self.frame_filter, text="排序方式:")
        self.cmb_sort_by = ttk.Combobox(
            self.frame_filter, textvariable=self.var_sort_by,
            values=["文件名", "修改时间", "文件大小"], width=15, state='readonly'
        )
        self.cmb_sort_by.current(0)
        
        self.lbl_sort_order = Label(self.frame_filter, text="排序顺序:")
        self.cmb_sort_order = ttk.Combobox(
            self.frame_filter, textvariable=self.var_sort_order,
            values=["升序", "降序"], width=15, state='readonly'
        )
        self.cmb_sort_order.current(0)
        
        self.btn_apply_filter = Button(
            self.frame_filter, text="应用排序", 
            command=self._apply_filter, width=15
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
            width=100, height=15, font=('Consolas', 9)
        )
        self.scrollbar_y.config(command=self.listbox_files.yview)
        self.scrollbar_x.config(command=self.listbox_files.xview)
        
        # 底部：重命名规则和操作按钮
        self.frame_bottom = Frame(self.root)
        
        # 规则设置区域
        self.frame_rules = LabelFrame(self.frame_bottom, text="重命名规则", padx=10, pady=10)
        
        # 前缀+序号
        self.frame_prefix = LabelFrame(self.frame_rules, text="前缀 + 序号", padx=5, pady=5)
        
        self.lbl_prefix = Label(self.frame_prefix, text="前缀:")
        self.entry_prefix = Entry(self.frame_prefix, textvariable=self.var_prefix, width=15)
        
        self.lbl_start = Label(self.frame_prefix, text="起始序号:")
        self.entry_start = Entry(self.frame_prefix, textvariable=self.var_start_num, width=8)
        
        self.lbl_pad = Label(self.frame_prefix, text="位数:")
        self.entry_pad = Entry(self.frame_prefix, textvariable=self.var_padding, width=5)
        
        self.chk_keep_original = Checkbutton(
            self.frame_prefix, text="保留原文件名", 
            variable=self.var_keep_original
        )
        
        # 移除括号
        self.frame_brackets = LabelFrame(self.frame_rules, text="去除括号", padx=5, pady=5)
        self.chk_remove_brackets = Checkbutton(
            self.frame_brackets, text="移除括号及其内部内容 (支持() [] {})",
            variable=self.var_remove_brackets
        )
        
        # 替换字符
        self.frame_replace = LabelFrame(self.frame_rules, text="替换字符", padx=5, pady=5)
        
        self.lbl_old = Label(self.frame_replace, text="查找:")
        self.entry_old = Entry(self.frame_replace, textvariable=self.var_old_text, width=15)
        
        self.lbl_new = Label(self.frame_replace, text="替换为:")
        self.entry_new = Entry(self.frame_replace, textvariable=self.var_new_text, width=15)
        
        self.chk_case = Checkbutton(
            self.frame_replace, text="区分大小写",
            variable=self.var_case_sensitive
        )
        
        # 操作按钮区域
        self.frame_actions = Frame(self.frame_bottom)
        
        self.btn_preview = Button(
            self.frame_actions, text="👁️ 预览效果", 
            command=self._preview_rename, width=15, font=('Arial', 10, 'bold')
        )
        self.btn_execute = Button(
            self.frame_actions, text="✅ 执行重命名", 
            command=self._execute_rename, width=15, font=('Arial', 10, 'bold'),
            bg='#4CAF50', fg='white'
        )
        self.btn_clear = Button(
            self.frame_actions, text="🗑️ 清空预览", 
            command=self._clear_preview, width=15
        )
    
    def _pack_widgets(self):
        """布局所有组件"""
        # 顶部工具栏
        self.frame_top.pack(fill='x', padx=10, pady=10)
        self.btn_select_folder.pack(side='left', padx=5)
        self.lbl_folder.pack(side='left', padx=10, fill='x', expand=True)
        self.btn_refresh.pack(side='right', padx=5)
        self.btn_undo.pack(side='right', padx=5)
        
        # 中间区域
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
        
        # 底部区域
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
    
    def _bind_events(self):
        """绑定事件"""
        pass
    
    def _select_folder(self):
        """选择文件夹"""
        folder = filedialog.askdirectory(title="选择包含需要重命名文件的文件夹")
        if folder:
            self.folder_path = folder
            self.lbl_folder.config(text=f"当前文件夹: {folder}")
            self._load_files()
    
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
    
    def _refresh_files(self):
        """刷新文件列表"""
        if self.folder_path:
            self._load_files()
        else:
            showinfo("提示", "请先选择文件夹")
    
    def _refresh_file_list(self):
        """刷新列表框显示"""
        self.listbox_files.delete(0, 'end')
        
        format_str = "{:<6} {:<35} {:<35} {:<10} {:<18}"
        
        for idx, item in enumerate(self.filtered_items, 1):
            new_name = item.get_new_name()
            is_changed = new_name != item.original_name
            
            # 标记变化的文件
            prefix = "▶ " if is_changed else "  "
            
            row = format_str.format(
                prefix + str(idx),
                item.original_name[:33] + ".." if len(item.original_name) > 35 else item.original_name,
                new_name[:33] + ".." if len(new_name) > 35 else new_name,
                item.get_size_str(),
                item.get_mod_time_str()
            )
            self.listbox_files.insert('end', row)
            
            # 如果文件名有变化，用不同颜色标记
            if is_changed:
                self.listbox_files.itemconfig('end', {'fg': 'blue', 'bg': '#e8f4e8'})
    
    def _apply_filter(self):
        """应用排序筛选"""
        if not self.file_items:
            showinfo("提示", "请先加载文件")
            return
        
        sort_mapping = {
            "文件名": "name",
            "修改时间": "mod_time",
            "文件大小": "size"
        }
        order_mapping = {
            "升序": False,
            "降序": True
        }
        
        sort_by = sort_mapping.get(self.var_sort_by.get(), "name")
        reverse = order_mapping.get(self.var_sort_order.get(), False)
        
        # 排序
        if sort_by == "name":
            self.filtered_items = sorted(self.file_items, key=lambda x: x.original_name.lower(), reverse=reverse)
        elif sort_by == "mod_time":
            self.filtered_items = sorted(self.file_items, key=lambda x: x.mod_time, reverse=reverse)
        elif sort_by == "size":
            self.filtered_items = sorted(self.file_items, key=lambda x: x.size, reverse=reverse)
        
        self._refresh_file_list()
    
    def _preview_rename(self):
        """预览重命名效果"""
        if not self.filtered_items:
            showinfo("提示", "请先加载文件")
            return
        
        # 检查是否设置了至少一个规则
        has_rules = False
        
        prefix = self.var_prefix.get().strip()
        start_num = self.var_start_num.get()
        padding = self.var_padding.get()
        keep_original = self.var_keep_original.get()
        
        remove_brackets = self.var_remove_brackets.get()
        
        old_text = self.var_old_text.get()
        new_text = self.var_new_text.get()
        case_sensitive = self.var_case_sensitive.get()
        
        if prefix or remove_brackets or old_text:
            has_rules = True
        
        if not has_rules:
            showerror("错误", "请至少设置一个重命名规则")
            return
        
        # 应用重命名规则（仅预览，不实际执行）
        current_num = start_num
        old_names = []
        new_names = []
        
        for item in self.filtered_items:
            old_names.append(item.original_name)
            
            # 从原名开始
            new_name_base = item.name
            
            # 1. 先替换字符
            if old_text:
                new_name_base = BatchRenamer.replace_text(
                    new_name_base, old_text, new_text, case_sensitive
                )
            
            # 2. 移除括号
            if remove_brackets:
                new_name_base = BatchRenamer.remove_brackets(new_name_base)
            
            # 3. 添加前缀序号
            if prefix:
                new_name_base = BatchRenamer.add_prefix_sequence(
                    new_name_base, prefix, current_num, padding, keep_original
                )
                current_num += 1
            
            # 保存新名称（仅预览）
            item.new_name = new_name_base
            new_names.append(new_name_base + item.ext)
        
        self._refresh_file_list()
        
        changed_count = sum(1 for item in self.filtered_items 
                           if item.get_new_name() != item.original_name)
        
        showinfo("预览完成", f"共有 {changed_count} 个文件将被重命名\n"
                            f"（蓝色高亮显示的是将被修改的文件）")
    
    def _clear_preview(self):
        """清空预览效果"""
        for item in self.filtered_items:
            item.new_name = None
        self._refresh_file_list()
    
    def _execute_rename(self):
        """执行重命名"""
        if not self.filtered_items:
            showinfo("提示", "请先加载文件")
            return
        
        # 检查是否有预览
        has_changes = any(item.get_new_name() != item.original_name for item in self.filtered_items)
        
        if not has_changes:
            showinfo("提示", "没有需要重命名的文件，请先点击\"预览效果\"")
            return
        
        # 确认对话框
        changed_items = [item for item in self.filtered_items 
                        if item.get_new_name() != item.original_name]
        
        msg = f"即将重命名 {len(changed_items)} 个文件：\n\n"
        for item in changed_items[:10]:
            msg += f"  {item.original_name} → {item.get_new_name()}\n"
        if len(changed_items) > 10:
            msg += f"  ... 还有 {len(changed_items) - 10} 个文件\n"
        msg += "\n确认执行吗？"
        
        if not askyesno("确认重命名", msg):
            return
        
        # 执行重命名
        old_names = []
        new_names = []
        success_count = 0
        error_count = 0
        errors = []
        
        for item in changed_items:
            old_path = item.full_path
            new_filename = item.get_new_name()
            new_path = os.path.join(item.folder_path, new_filename)
            
            old_names.append(item.original_name)
            new_names.append(new_filename)
            
            try:
                # 检查目标文件是否已存在
                if os.path.exists(new_path):
                    raise FileExistsError(f"目标文件已存在: {new_filename}")
                
                # 执行重命名
                os.rename(old_path, new_path)
                
                # 更新文件项信息
                item.full_path = new_path
                item.original_name = new_filename
                item.name, item.ext = os.path.splitext(new_filename)
                item.new_name = None
                
                success_count += 1
            except Exception as e:
                error_count += 1
                errors.append(f"{item.original_name}: {str(e)}")
        
        # 保存历史记录（只保存成功的）
        if success_count > 0:
            self.history.add_record(old_names, new_names, self.folder_path)
            self.btn_undo.config(state='normal')
        
        # 刷新列表
        self._refresh_file_list()
        
        # 显示结果
        result_msg = f"重命名完成！\n成功: {success_count} 个文件"
        if error_count > 0:
            result_msg += f"\n失败: {error_count} 个文件\n\n错误详情:\n"
            result_msg += "\n".join(errors[:10])
            if len(errors) > 10:
                result_msg += f"\n... 还有 {len(errors) - 10} 个错误"
            
            showerror("执行结果", result_msg)
        else:
            showinfo("执行结果", result_msg)
    
    def _undo_rename(self):
        """撤销上一次重命名"""
        if not self.history.has_history():
            showinfo("提示", "没有可撤销的操作")
            return
        
        record = self.history.get_last_record()
        if not record:
            return
        
        old_names = record['new_names']  # 注意：撤销时是反过来的
        new_names = record['old_names']
        folder = record['folder_path']
        
        # 确认
        msg = f"将撤销上一次重命名操作\n\n"
        msg += f"涉及文件数: {len(old_names)} 个\n"
        msg += f"文件夹: {folder}\n\n"
        msg += "确认撤销吗？"
        
        if not askyesno("确认撤销", msg):
            return
        
        # 执行撤销
        success_count = 0
        error_count = 0
        errors = []
        
        # 反向操作：把 new_names 改回 old_names
        # 注意：在历史记录中，old_names 是原来的名字，new_names 是重命名后的名字
        # 撤销时，需要把 new_names（现在的文件名）改回 old_names（原来的名字）
        
        # 重新读取文件夹以获取正确的顺序
        current_files = {}
        for filename in os.listdir(folder):
            current_files[filename] = os.path.join(folder, filename)
        
        for i in range(len(old_names)):
            # old_names = record['new_names']（重命名后的名字，即现在的名字）
            # new_names = record['old_names']（原来的名字，要改回的名字）
            current_name = record['new_names'][i]
            target_name = record['old_names'][i]
            
            if current_name in current_files:
                old_path = current_files[current_name]
                new_path = os.path.join(folder, target_name)
                
                try:
                    if os.path.exists(new_path) and new_path != old_path:
                        raise FileExistsError(f"目标文件已存在: {target_name}")
                    
                    os.rename(old_path, new_path)
                    success_count += 1
                except Exception as e:
                    error_count += 1
                    errors.append(f"{current_name}: {str(e)}")
            else:
                error_count += 1
                errors.append(f"{current_name}: 文件不存在")
        
        # 移除历史记录
        if success_count > 0:
            self.history.pop_last_record()
            if not self.history.has_history():
                self.btn_undo.config(state='disabled')
        
        # 刷新
        if self.folder_path == folder:
            self._load_files()
        
        # 显示结果
        result_msg = f"撤销完成！\n成功: {success_count} 个文件"
        if error_count > 0:
            result_msg += f"\n失败: {error_count} 个文件\n\n错误详情:\n"
            result_msg += "\n".join(errors[:10])
            showerror("撤销结果", result_msg)
        else:
            showinfo("撤销结果", result_msg)


def main():
    """主函数"""
    root = Tk()
    
    # 设置图标（如果有）
    try:
        # root.iconbitmap('icon.ico')
        pass
    except:
        pass
    
    app = FileRenamerUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
