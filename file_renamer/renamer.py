# -*- coding: utf-8 -*-
"""
核心重命名逻辑模块
包含批量重命名的各种规则实现
"""

import re
import os
from typing import List, Tuple, Optional
from .models import FileItem


class BatchRenamer:
    """
    批量重命名核心类
    提供多种文件名处理的静态方法，支持预览模式
    """
    
    BRACKET_PATTERNS = [
        r'\([^)]*\)',    # 圆括号 (xxx)
        r'\[[^\]]*\]',   # 方括号 [xxx]
        r'\{[^}]*\}',    # 花括号 {xxx}
    ]
    
    @staticmethod
    def remove_brackets(name: str) -> str:
        """
        移除括号及其内部内容
        支持圆括号 ()、方括号 []、花括号 {}
        
        Args:
            name: 原始文件名（不含扩展名）
            
        Returns:
            str: 移除括号后的文件名
        """
        result = name
        for pattern in BatchRenamer.BRACKET_PATTERNS:
            result = re.sub(pattern, '', result)
        
        # 清理多余的空格（连续空格合并为一个，首尾空格去除）
        result = re.sub(r'\s+', ' ', result).strip()
        return result
    
    @staticmethod
    def replace_text(
        name: str, 
        old_text: str, 
        new_text: str, 
        case_sensitive: bool = True
    ) -> str:
        """
        替换文件名中的文本
        
        Args:
            name: 原始文件名（不含扩展名）
            old_text: 要查找的文本
            new_text: 替换为的文本
            case_sensitive: 是否区分大小写，默认为True
            
        Returns:
            str: 替换后的文件名
        """
        if not old_text:
            return name
        
        if case_sensitive:
            return name.replace(old_text, new_text)
        else:
            # 大小写不敏感替换
            pattern = re.compile(re.escape(old_text), re.IGNORECASE)
            return pattern.sub(new_text, name)
    
    @staticmethod
    def add_prefix_sequence(
        name: str, 
        prefix: str, 
        start_num: int, 
        padding: int = 3, 
        keep_original: bool = True
    ) -> str:
        """
        添加前缀 + 序号
        
        Args:
            name: 原始文件名（不含扩展名）
            prefix: 前缀文本
            start_num: 起始序号
            padding: 序号填充位数（如3表示001, 002...）
            keep_original: 是否保留原文件名，默认为True
                - True: 格式为 {前缀}{序号}_{原文件名}
                - False: 格式为 {前缀}{序号}
                
        Returns:
            str: 添加前缀序号后的文件名
        """
        sequence = str(start_num).zfill(padding)
        
        if keep_original:
            return f"{prefix}{sequence}_{name}"
        else:
            return f"{prefix}{sequence}"
    
    @classmethod
    def apply_rules(
        cls,
        file_items: List[FileItem],
        prefix: str = "",
        start_num: int = 1,
        padding: int = 3,
        keep_original: bool = True,
        remove_brackets: bool = False,
        old_text: str = "",
        new_text: str = "",
        case_sensitive: bool = True,
        dry_run: bool = True
    ) -> Tuple[List[FileItem], int]:
        """
        对文件列表应用重命名规则
        
        规则应用顺序：
        1. 替换字符
        2. 移除括号
        3. 添加前缀序号
        
        Args:
            file_items: FileItem 对象列表
            prefix: 前缀文本
            start_num: 起始序号
            padding: 序号填充位数
            keep_original: 是否保留原文件名
            remove_brackets: 是否移除括号
            old_text: 要替换的旧文本
            new_text: 替换为的新文本
            case_sensitive: 替换时是否区分大小写
            dry_run: 是否为预览模式，True表示仅预览不实际修改
            
        Returns:
            Tuple[List[FileItem], int]: (处理后的文件列表, 发生变化的文件数量)
        """
        changed_count = 0
        current_num = start_num
        
        # 检查是否有任何规则需要应用
        has_rules = any([
            prefix.strip(),
            remove_brackets,
            old_text
        ])
        
        if not has_rules:
            return file_items, 0
        
        for item in file_items:
            original_full = item.original_name
            new_name_base = item.name
            
            # 1. 先替换字符
            if old_text:
                new_name_base = cls.replace_text(
                    new_name_base, old_text, new_text, case_sensitive
                )
            
            # 2. 移除括号
            if remove_brackets:
                new_name_base = cls.remove_brackets(new_name_base)
            
            # 3. 添加前缀序号
            if prefix.strip():
                new_name_base = cls.add_prefix_sequence(
                    new_name_base, prefix, current_num, padding, keep_original
                )
                current_num += 1
            
            # 检查是否有变化
            new_full = new_name_base + item.ext
            if new_full != original_full:
                changed_count += 1
                if dry_run:
                    item.new_name = new_name_base
                else:
                    # 实际重命名（dry_run=False 时由调用方处理）
                    pass
            else:
                item.new_name = None
        
        return file_items, changed_count
    
    @staticmethod
    def execute_rename(
        file_items: List[FileItem],
        only_changed: bool = True
    ) -> Tuple[List[str], List[str], int, int, List[str]]:
        """
        实际执行文件重命名操作
        
        Args:
            file_items: FileItem 对象列表（new_name 已设置）
            only_changed: 只处理文件名有变化的项，默认为True
            
        Returns:
            Tuple: (old_names, new_names, success_count, error_count, error_messages)
            - old_names: 原始文件名列表
            - new_names: 新文件名列表
            - success_count: 成功数量
            - error_count: 失败数量
            - error_messages: 错误信息列表
        """
        old_names = []
        new_names = []
        success_count = 0
        error_count = 0
        errors = []
        
        for item in file_items:
            # 跳过没有变化的文件
            if only_changed and not item.is_changed():
                continue
            
            old_path = item.full_path
            new_filename = item.get_new_name()
            new_path = os.path.join(item.folder_path, new_filename)
            
            old_names.append(item.original_name)
            new_names.append(new_filename)
            
            try:
                # 检查目标文件是否已存在（避免覆盖）
                if os.path.exists(new_path):
                    raise FileExistsError(f"目标文件已存在")
                
                # 执行重命名
                os.rename(old_path, new_path)
                
                # 更新 FileItem 中的路径信息
                item.update_path(new_path)
                
                success_count += 1
                
            except Exception as e:
                error_count += 1
                errors.append(f"{item.original_name}: {str(e)}")
        
        return old_names, new_names, success_count, error_count, errors
    
    @staticmethod
    def execute_undo(
        old_names: List[str],
        new_names: List[str],
        folder_path: str
    ) -> Tuple[int, int, List[str]]:
        """
        执行撤销操作
        将 new_names（当前文件名）改回 old_names（原始文件名）
        
        Args:
            old_names: 原始文件名列表（要改回的名字）
            new_names: 当前文件名列表（现在的名字）
            folder_path: 文件夹路径
            
        Returns:
            Tuple: (success_count, error_count, error_messages)
        """
        # 先构建当前文件的映射
        current_files = {}
        try:
            for filename in os.listdir(folder_path):
                current_files[filename] = os.path.join(folder_path, filename)
        except Exception as e:
            return 0, len(new_names), [f"无法读取文件夹: {str(e)}"]
        
        success_count = 0
        error_count = 0
        errors = []
        
        # 反向遍历（防止重命名冲突）
        for i in range(len(new_names)):
            current_name = new_names[i]
            target_name = old_names[i]
            
            # 如果当前名和目标名相同，跳过
            if current_name == target_name:
                continue
            
            if current_name not in current_files:
                error_count += 1
                errors.append(f"{current_name}: 文件不存在")
                continue
            
            old_path = current_files[current_name]
            new_path = os.path.join(folder_path, target_name)
            
            try:
                # 检查目标文件是否已存在（除非就是同一个文件）
                if os.path.exists(new_path) and new_path != old_path:
                    raise FileExistsError(f"目标文件已存在: {target_name}")
                
                # 执行重命名
                os.rename(old_path, new_path)
                
                # 更新映射
                del current_files[current_name]
                current_files[target_name] = new_path
                
                success_count += 1
                
            except Exception as e:
                error_count += 1
                errors.append(f"{current_name}: {str(e)}")
        
        return success_count, error_count, errors
    
    @staticmethod
    def sort_files(
        file_items: List[FileItem],
        sort_by: str = "name",
        reverse: bool = False
    ) -> List[FileItem]:
        """
        对文件列表进行排序
        
        Args:
            file_items: FileItem 对象列表
            sort_by: 排序方式，可选值：
                - "name": 按文件名（不区分大小写）
                - "mod_time": 按修改时间
                - "size": 按文件大小
            reverse: 是否降序排列，默认为False（升序）
            
        Returns:
            List[FileItem]: 排序后的文件列表
        """
        if sort_by == "name":
            return sorted(
                file_items, 
                key=lambda x: x.original_name.lower(),
                reverse=reverse
            )
        elif sort_by == "mod_time":
            return sorted(
                file_items,
                key=lambda x: x.mod_time,
                reverse=reverse
            )
        elif sort_by == "size":
            return sorted(
                file_items,
                key=lambda x: x.size,
                reverse=reverse
            )
        else:
            # 默认按文件名
            return sorted(
                file_items,
                key=lambda x: x.original_name.lower(),
                reverse=reverse
            )
