# -*- coding: utf-8 -*-
"""
数据模型模块
包含文件项和重命名历史记录的类定义
"""

import os
from datetime import datetime


class RenameHistory:
    """
    重命名历史记录类
    用于保存重命名操作历史，支持撤销功能
    """
    
    def __init__(self, max_size: int = 10):
        """
        初始化历史记录管理器
        
        Args:
            max_size: 最大保存历史记录数量，默认为10
        """
        self.history = []
        self.max_size = max_size
    
    def add_record(self, old_names: list, new_names: list, folder_path: str):
        """
        添加重命名记录
        
        Args:
            old_names: 原始文件名列表
            new_names: 新文件名列表
            folder_path: 文件夹路径
        """
        if len(self.history) >= self.max_size:
            self.history.pop(0)
        
        self.history.append({
            'old_names': old_names.copy(),
            'new_names': new_names.copy(),
            'folder_path': folder_path
        })
    
    def has_history(self) -> bool:
        """
        检查是否有可撤销的记录
        
        Returns:
            bool: 存在历史记录返回True，否则返回False
        """
        return len(self.history) > 0
    
    def get_last_record(self) -> dict or None:
        """
        获取最后一条记录（不弹出）
        
        Returns:
            dict or None: 最后一条历史记录，没有则返回None
        """
        if self.has_history():
            return self.history[-1]
        return None
    
    def pop_last_record(self) -> dict or None:
        """
        弹出最后一条记录（撤销后从历史中移除）
        
        Returns:
            dict or None: 最后一条历史记录，没有则返回None
        """
        if self.has_history():
            return self.history.pop()
        return None
    
    def clear(self):
        """清空所有历史记录"""
        self.history.clear()


class FileItem:
    """
    文件项类
    封装文件的完整信息，包括路径、大小、修改时间等属性
    """
    
    def __init__(self, file_path: str):
        """
        初始化文件项
        
        Args:
            file_path: 文件的完整路径
        """
        self.full_path = file_path
        self.folder_path, self.original_name = os.path.split(file_path)
        self.name, self.ext = os.path.splitext(self.original_name)
        self.new_name = None
        self.is_file = os.path.isfile(file_path)
        
        # 预加载文件属性
        stat = os.stat(file_path)
        self.size = stat.st_size
        self.mod_time = stat.st_mtime
    
    def get_size_str(self) -> str:
        """
        获取格式化的文件大小字符串
        
        Returns:
            str: 格式化的文件大小，如 "1.2 MB"
        """
        size = self.size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"
    
    def get_mod_time_str(self) -> str:
        """
        获取格式化的修改时间字符串
        
        Returns:
            str: 格式化的时间，如 "2024-01-01 12:00:00"
        """
        return datetime.fromtimestamp(self.mod_time).strftime('%Y-%m-%d %H:%M:%S')
    
    def get_new_name(self) -> str:
        """
        获取新文件名（带扩展名）
        
        Returns:
            str: 如果设置了new_name则返回新文件名，否则返回原文件名
        """
        if self.new_name:
            return self.new_name + self.ext
        return self.original_name
    
    def is_changed(self) -> bool:
        """
        检查文件名是否将被修改
        
        Returns:
            bool: 文件名有变化返回True，否则返回False
        """
        return self.get_new_name() != self.original_name
    
    def update_path(self, new_full_path: str):
        """
        更新文件路径信息（重命名后调用）
        
        Args:
            new_full_path: 新的完整文件路径
        """
        self.full_path = new_full_path
        self.folder_path, self.original_name = os.path.split(new_full_path)
        self.name, self.ext = os.path.splitext(self.original_name)
        self.new_name = None
        
        # 重新加载属性（时间可能会变，但大小不变）
        stat = os.stat(new_full_path)
        self.mod_time = stat.st_mtime
