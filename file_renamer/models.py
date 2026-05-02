# -*- coding: utf-8 -*-
"""
数据模型模块
包含文件项和重命名历史记录的类定义
"""

import os
from datetime import datetime
from typing import List, Dict, Any, Optional


class RenameHistory:
    """
    重命名历史记录类
    用于保存重命名操作历史，支持多步撤销功能
    """
    
    def __init__(self, max_size: int = 10):
        """
        初始化历史记录管理器
        
        Args:
            max_size: 最大保存历史记录数量，默认为10
        """
        self.history: List[Dict[str, Any]] = []
        self.max_size = max_size
    
    def add_record(
        self, 
        old_names: List[str], 
        new_names: List[str], 
        folder_path: str,
        description: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        添加重命名记录
        
        Args:
            old_names: 原始文件名列表（重命名前）
            new_names: 新文件名列表（重命名后）
            folder_path: 文件夹路径
            description: 操作描述（如"添加前缀 img_"）
            
        Returns:
            Dict: 新添加的记录
        """
        if len(self.history) >= self.max_size:
            self.history.pop(0)
        
        # 自动生成描述
        if description is None:
            description = f"重命名 {len(old_names)} 个文件"
        
        record = {
            'id': len(self.history),
            'timestamp': datetime.now(),
            'old_names': old_names.copy(),
            'new_names': new_names.copy(),
            'folder_path': folder_path,
            'description': description,
            'file_count': len(old_names)
        }
        
        self.history.append(record)
        return record
    
    def has_history(self) -> bool:
        """
        检查是否有可撤销的记录
        
        Returns:
            bool: 存在历史记录返回True，否则返回False
        """
        return len(self.history) > 0
    
    def get_history_count(self) -> int:
        """
        获取历史记录数量
        
        Returns:
            int: 历史记录数量
        """
        return len(self.history)
    
    def get_all_records(self) -> List[Dict[str, Any]]:
        """
        获取所有历史记录（用于显示历史列表）
        
        Returns:
            List[Dict]: 历史记录列表，按时间倒序（最新的在前）
        """
        # 返回副本，防止外部修改
        return [record.copy() for record in reversed(self.history)]
    
    def get_last_record(self) -> Optional[Dict[str, Any]]:
        """
        获取最后一条记录（不弹出）
        
        Returns:
            Optional[Dict]: 最后一条历史记录，没有则返回None
        """
        if self.has_history():
            return self.history[-1].copy()
        return None
    
    def get_record_at(self, index_from_end: int) -> Optional[Dict[str, Any]]:
        """
        获取指定位置的记录（从末尾开始数）
        
        Args:
            index_from_end: 从末尾开始的索引（0=最后一条，1=倒数第二条，...）
            
        Returns:
            Optional[Dict]: 历史记录，索引无效则返回None
        """
        if 0 <= index_from_end < len(self.history):
            actual_index = len(self.history) - 1 - index_from_end
            return self.history[actual_index].copy()
        return None
    
    def pop_last_record(self) -> Optional[Dict[str, Any]]:
        """
        弹出最后一条记录（撤销后从历史中移除）
        
        Returns:
            Optional[Dict]: 最后一条历史记录，没有则返回None
        """
        if self.has_history():
            return self.history.pop()
        return None
    
    def pop_record_at(self, index_from_end: int) -> Optional[Dict[str, Any]]:
        """
        弹出指定位置的记录（用于撤销任意一步）
        
        注意：撤销中间的记录可能会影响后续记录的顺序！
        正确的多步撤销应该从最新的开始逐步撤销
        
        Args:
            index_from_end: 从末尾开始的索引
            
        Returns:
            Optional[Dict]: 历史记录
        """
        if 0 <= index_from_end < len(self.history):
            actual_index = len(self.history) - 1 - index_from_end
            return self.history.pop(actual_index)
        return None
    
    def clear(self):
        """清空所有历史记录"""
        self.history.clear()
    
    def format_record_display(self, record: Dict[str, Any]) -> str:
        """
        格式化历史记录用于显示
        
        Args:
            record: 历史记录字典
            
        Returns:
            str: 格式化的显示字符串
        """
        time_str = record['timestamp'].strftime('%H:%M:%S')
        return f"[{time_str}] {record['description']} ({record['file_count']} 个文件)"
    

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
            str: 如果设置了new_name（包括空字符串）则返回新文件名，否则返回原文件名
        """
        # 使用 is not None 来判断，空字符串 "" 也是有效的设置
        if self.new_name is not None:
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
