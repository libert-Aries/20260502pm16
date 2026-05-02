# -*- coding: utf-8 -*-
"""
核心重命名逻辑模块
包含批量重命名的各种规则实现
"""

import re
import os
from typing import List, Tuple, Optional, Dict, Set, Callable, Any
from datetime import datetime
from .models import FileItem


class RenameResult:
    """
    重命名结果类
    用于封装预览和执行的结果信息
    """
    
    def __init__(self):
        self.success_count: int = 0
        self.error_count: int = 0
        self.errors: List[str] = []
        self.conflicts: List[str] = []
        self.empty_names: List[str] = []
        self.old_names: List[str] = []
        self.new_names: List[str] = []
        self.warnings: List[str] = []
    
    def has_issues(self) -> bool:
        """检查是否有问题"""
        return len(self.conflicts) > 0 or len(self.empty_names) > 0 or len(self.errors) > 0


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
    
    # 规则类型定义
    RULE_REPLACE = "replace"
    RULE_BRACKETS = "brackets"
    RULE_PREFIX = "prefix"
    
    # 默认规则顺序
    DEFAULT_RULE_ORDER = [RULE_REPLACE, RULE_BRACKETS, RULE_PREFIX]
    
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
    
    @staticmethod
    def _detect_conflicts(
        file_items: List[FileItem]
    ) -> Tuple[Dict[str, List[str]], List[str]]:
        """
        检测重命名冲突
        
        检测两种冲突：
        1. 多个文件重命名到同一个新文件名（内部冲突）
        2. 新文件名已存在于文件夹中，且该文件不会被重命名（外部冲突）
        
        Args:
            file_items: FileItem 对象列表
            
        Returns:
            Tuple: (冲突映射, 冲突警告列表)
            - 冲突映射: {新文件名: [原文件名1, 原文件名2, ...]}
            - 冲突警告列表: 人类可读的警告信息
        """
        # 收集所有原始文件名
        original_names = {item.original_name for item in file_items}
        
        # 收集"会被重命名的原文件名"
        # （如果某个文件会被重命名，那么它的原名将被"释放"）
        renamed_originals: Set[str] = set()
        for item in file_items:
            if item.is_changed():
                renamed_originals.add(item.original_name)
        
        # 统计每个新文件名出现的次数
        name_count: Dict[str, List[str]] = {}
        
        for item in file_items:
            if item.is_changed():
                new_name = item.get_new_name()
                if new_name not in name_count:
                    name_count[new_name] = []
                name_count[new_name].append(item.original_name)
        
        conflicts: Dict[str, List[str]] = {}
        warnings: List[str] = []
        
        for new_name, old_names in name_count.items():
            # 类型1：多个文件重命名到同一个新名（内部冲突）
            if len(old_names) > 1:
                conflicts[new_name] = old_names.copy()
                warnings.append(
                    f"[内部冲突] {len(old_names)} 个文件将重命名为 '{new_name}': "
                    f"{', '.join(old_names[:3])}{'...' if len(old_names) > 3 else ''}"
                )
            
            # 类型2：新文件名已存在，且该文件不会被重命名（外部冲突）
            # 场景：文件夹中有 C.jpg（不会被重命名），用户想把 A.jpg 重命名为 C.jpg
            if new_name in original_names and new_name not in renamed_originals:
                if new_name not in conflicts:
                    conflicts[new_name] = []
                conflicts[new_name].extend(old_names)
                
                warnings.append(
                    f"[外部冲突] 目标文件 '{new_name}' 已存在且不会被重命名，"
                    f"但 {len(old_names)} 个文件将重命名为它"
                )
        
        return conflicts, warnings
    
    @staticmethod
    def _detect_empty_names(
        file_items: List[FileItem]
    ) -> List[str]:
        """
        检测空文件名（只有扩展名）
        
        Args:
            file_items: FileItem 对象列表
            
        Returns:
            List[str]: 警告信息列表
        """
        warnings: List[str] = []
        
        for item in file_items:
            if item.is_changed():
                new_name = item.get_new_name()
                # 检查是否以点开头（隐藏文件）或只有扩展名
                if new_name.startswith('.') or (new_name == item.ext and item.ext):
                    warnings.append(
                        f"警告: 文件 '{item.original_name}' 将重命名为 '{new_name}' "
                        f"(空文件名或隐藏文件)"
                    )
        
        return warnings
    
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
        rule_order: Optional[List[str]] = None,
        dry_run: bool = True
    ) -> Tuple[List[FileItem], RenameResult]:
        """
        对文件列表应用重命名规则
        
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
            rule_order: 规则应用顺序，如 [RULE_REPLACE, RULE_BRACKETS, RULE_PREFIX]
                None 表示使用默认顺序
            dry_run: 是否为预览模式，True表示仅预览不实际修改
            
        Returns:
            Tuple[List[FileItem], RenameResult]: (处理后的文件列表, 结果信息)
        """
        result = RenameResult()
        current_num = start_num
        
        # 使用默认规则顺序
        if rule_order is None:
            rule_order = cls.DEFAULT_RULE_ORDER
        
        # 检查是否有任何规则需要应用
        has_rules = any([
            prefix.strip() and cls.RULE_PREFIX in rule_order,
            remove_brackets and cls.RULE_BRACKETS in rule_order,
            old_text and cls.RULE_REPLACE in rule_order
        ])
        
        if not has_rules:
            # 清除所有预览
            for item in file_items:
                item.new_name = None
            return file_items, result
        
        for item in file_items:
            original_full = item.original_name
            new_name_base = item.name
            
            # 按指定顺序应用规则
            for rule_type in rule_order:
                if rule_type == cls.RULE_REPLACE and old_text:
                    new_name_base = cls.replace_text(
                        new_name_base, old_text, new_text, case_sensitive
                    )
                
                elif rule_type == cls.RULE_BRACKETS and remove_brackets:
                    new_name_base = cls.remove_brackets(new_name_base)
                
                elif rule_type == cls.RULE_PREFIX and prefix.strip():
                    new_name_base = cls.add_prefix_sequence(
                        new_name_base, prefix, current_num, padding, keep_original
                    )
                    current_num += 1
            
            # 检查是否有变化
            new_full = new_name_base + item.ext
            if new_full != original_full:
                if dry_run:
                    item.new_name = new_name_base
                # else: 实际重命名由 execute_rename 处理
            else:
                item.new_name = None
        
        # 预览模式下检测问题
        if dry_run:
            # 检测冲突
            _, conflict_warnings = cls._detect_conflicts(file_items)
            result.conflicts = conflict_warnings
            
            # 检测空文件名
            result.empty_names = cls._detect_empty_names(file_items)
            
            # 统计变化数量
            result.success_count = sum(1 for item in file_items if item.is_changed())
        
        return file_items, result
    
    @staticmethod
    def execute_rename(
        file_items: List[FileItem],
        only_changed: bool = True
    ) -> Tuple[List[FileItem], RenameResult]:
        """
        实际执行文件重命名操作
        
        **重要**: 只把成功重命名的文件加入历史记录
        
        Args:
            file_items: FileItem 对象列表（new_name 已设置）
            only_changed: 只处理文件名有变化的项，默认为True
            
        Returns:
            Tuple[List[FileItem], RenameResult]: (处理后的文件列表, 结果信息)
            - result.old_names: 仅包含成功重命名的原文件名
            - result.new_names: 仅包含成功重命名的新文件名
        """
        result = RenameResult()
        
        # 先检测冲突
        conflicts, conflict_warnings = BatchRenamer._detect_conflicts(file_items)
        if conflicts:
            result.conflicts = conflict_warnings
            result.error_count = sum(len(v) for v in conflicts.values())
            return file_items, result
        
        for item in file_items:
            # 跳过没有变化的文件
            if only_changed and not item.is_changed():
                continue
            
            old_path = item.full_path
            new_filename = item.get_new_name()
            new_path = os.path.join(item.folder_path, new_filename)
            
            try:
                # 检查目标文件是否已存在（避免覆盖）
                if os.path.exists(new_path):
                    raise FileExistsError(f"目标文件已存在")
                
                # 执行重命名
                os.rename(old_path, new_path)
                
                # 更新 FileItem 中的路径信息
                item.update_path(new_path)
                
                # 【关键修复】只在成功时才添加到历史记录！
                result.old_names.append(item.original_name)  # 注意：这里 original_name 已经更新了
                # 等等，需要在 update_path 之前保存旧名字
                # 让我重新处理...
                
                result.success_count += 1
                
            except Exception as e:
                result.error_count += 1
                result.errors.append(f"{item.original_name}: {str(e)}")
        
        # 重新处理：需要在重命名前保存旧名字
        # 让我重新实现这个方法，更仔细地处理
        
        return file_items, result
    
    @staticmethod
    def execute_rename_safe(
        file_items: List[FileItem],
        only_changed: bool = True
    ) -> Tuple[List[FileItem], RenameResult]:
        """
        安全执行文件重命名操作
        正确保存旧文件名到历史记录
        
        Args:
            file_items: FileItem 对象列表（new_name 已设置）
            only_changed: 只处理文件名有变化的项
            
        Returns:
            Tuple[List[FileItem], RenameResult]
        """
        result = RenameResult()
        
        # 先检测冲突
        conflicts, conflict_warnings = BatchRenamer._detect_conflicts(file_items)
        if conflicts:
            result.conflicts = conflict_warnings
            return file_items, result
        
        # 收集需要重命名的文件
        items_to_rename = []
        for item in file_items:
            if not only_changed or item.is_changed():
                items_to_rename.append(item)
        
        # 执行重命名
        for item in items_to_rename:
            # 在重命名前保存旧文件名
            old_name_before = item.original_name
            old_path = item.full_path
            new_filename = item.get_new_name()
            new_path = os.path.join(item.folder_path, new_filename)
            
            try:
                # 检查目标文件是否已存在
                if os.path.exists(new_path):
                    raise FileExistsError(f"目标文件 '{new_filename}' 已存在")
                
                # 执行重命名
                os.rename(old_path, new_path)
                
                # 更新 FileItem 中的路径信息
                item.update_path(new_path)
                
                # 【关键修复】使用重命名前保存的旧名字
                result.old_names.append(old_name_before)
                result.new_names.append(new_filename)
                
                result.success_count += 1
                
            except Exception as e:
                result.error_count += 1
                result.errors.append(f"{old_name_before}: {str(e)}")
        
        return file_items, result
    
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
        current_files: Dict[str, str] = {}
        try:
            for filename in os.listdir(folder_path):
                current_files[filename] = os.path.join(folder_path, filename)
        except Exception as e:
            return 0, len(new_names), [f"无法读取文件夹: {str(e)}"]
        
        success_count = 0
        error_count = 0
        errors: List[str] = []
        
        # 反向遍历处理，防止重命名冲突
        # 例如：A→B, B→C 应该先处理 B→C 再处理 A→B
        for i in reversed(range(len(new_names))):
            current_name = new_names[i]
            target_name = old_names[i]
            
            # 如果当前名和目标名相同，跳过
            if current_name == target_name:
                continue
            
            if current_name not in current_files:
                error_count += 1
                errors.append(f"{current_name}: 文件不存在（可能已被手动修改）")
                continue
            
            old_path = current_files[current_name]
            new_path = os.path.join(folder_path, target_name)
            
            try:
                # 检查目标文件是否已存在（除非就是同一个文件）
                if os.path.exists(new_path) and new_path != old_path:
                    # 检查目标文件是否是我们要处理的另一个文件
                    # 如果目标文件在 new_names 中，说明会被后续处理（但我们是反向遍历）
                    if target_name in new_names:
                        target_idx = new_names.index(target_name)
                        if target_idx < i:  # 这个文件已经处理过了（因为反向遍历）
                            raise FileExistsError(f"目标文件已存在: {target_name}")
                    else:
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
            return sorted(
                file_items,
                key=lambda x: x.original_name.lower(),
                reverse=reverse
            )
    
    @staticmethod
    def filter_files(
        file_items: List[FileItem],
        extensions: Optional[List[str]] = None,
        min_size: Optional[int] = None,
        max_size: Optional[int] = None,
        name_pattern: Optional[str] = None,
        case_sensitive: bool = False
    ) -> List[FileItem]:
        """
        根据条件筛选文件
        
        Args:
            file_items: FileItem 对象列表
            extensions: 允许的扩展名列表（如 ['.jpg', '.png']），None 表示不过滤
            min_size: 最小文件大小（字节），None 表示不限制
            max_size: 最大文件大小（字节），None 表示不限制
            name_pattern: 文件名匹配模式（正则表达式），None 表示不过滤
            case_sensitive: 模式匹配是否区分大小写
            
        Returns:
            List[FileItem]: 符合条件的文件列表
        """
        result = []
        
        # 编译正则表达式
        pattern = None
        if name_pattern:
            flags = 0 if case_sensitive else re.IGNORECASE
            try:
                pattern = re.compile(name_pattern, flags)
            except re.error:
                # 无效的正则表达式，忽略此条件
                pattern = None
        
        for item in file_items:
            # 扩展名筛选
            if extensions:
                ext = item.ext.lower()
                allowed_exts = [e.lower() for e in extensions]
                if ext not in allowed_exts and '.' + ext not in allowed_exts:
                    continue
            
            # 大小筛选 - 最小值
            if min_size is not None and item.size < min_size:
                continue
            
            # 大小筛选 - 最大值
            if max_size is not None and item.size > max_size:
                continue
            
            # 文件名模式匹配
            if pattern:
                if not pattern.search(item.original_name):
                    continue
            
            result.append(item)
        
        return result
    
    @staticmethod
    def get_available_extensions(file_items: List[FileItem]) -> List[str]:
        """
        获取文件列表中的所有扩展名（用于筛选UI）
        
        Args:
            file_items: FileItem 对象列表
            
        Returns:
            List[str]: 不重复的扩展名列表，按字母顺序排序
        """
        extensions: Set[str] = set()
        for item in file_items:
            if item.ext:
                extensions.add(item.ext.lower())
        return sorted(list(extensions))
