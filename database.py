import json
import os
from typing import Dict, List, Optional
from datetime import datetime

class JSONDatabase:
    def __init__(self, data_dir: str = "users_data"):
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
    
    def _get_user_file(self, chat_id: int) -> str:
        return os.path.join(self.data_dir, f"user_{chat_id}.json")
    
    def _load_user_data(self, chat_id: int) -> dict:
        file_path = self._get_user_file(chat_id)
        if os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        else:
            return {
                "chat_id": chat_id,
                "lists": {},
                "active_list": None
            }
    
    def _save_user_data(self, user_data: dict):
        file_path = self._get_user_file(user_data["chat_id"])
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(user_data, f, ensure_ascii=False, indent=2)
    
    def create_list(self, chat_id: int, list_name: str) -> bool:
        user_data = self._load_user_data(chat_id)
        
        if list_name in user_data["lists"]:
            return False  # Список уже существует
        
        user_data["lists"][list_name] = {
            "list_id": list_name,
            "list_name": list_name,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "tasks": {},
            "next_task_id": 1
        }
        
        # Если это первый список, делаем его активным
        if user_data["active_list"] is None:
            user_data["active_list"] = list_name
            
        self._save_user_data(user_data)
        return True
    
    def get_lists(self, chat_id: int) -> List[str]:
        user_data = self._load_user_data(chat_id)
        return list(user_data["lists"].keys())
    
    def set_active_list(self, chat_id: int, list_name: str) -> bool:
        user_data = self._load_user_data(chat_id)
        
        if list_name not in user_data["lists"]:
            return False
        
        user_data["active_list"] = list_name
        self._save_user_data(user_data)
        return True
    
    def get_active_list(self, chat_id: int) -> Optional[str]:
        user_data = self._load_user_data(chat_id)
        return user_data.get("active_list")
    
    def delete_list(self, chat_id: int, list_name: str) -> bool:
        user_data = self._load_user_data(chat_id)
        
        if list_name not in user_data["lists"]:
            return False
        
        del user_data["lists"][list_name]
        
        # Если удалили активный список, выбираем другой или сбрасываем
        if user_data["active_list"] == list_name:
            user_data["active_list"] = next(iter(user_data["lists"]), None)
            
        self._save_user_data(user_data)
        return True
    
    def add_task(self, chat_id: int, task_text: str, list_name: str = None) -> int:
        user_data = self._load_user_data(chat_id)
        
        # Если список не указан, используем активный
        if list_name is None:
            list_name = user_data["active_list"]
        
        if list_name not in user_data["lists"]:
            return -1  # Список не найден
        
        task_list = user_data["lists"][list_name]
        task_id = task_list["next_task_id"]
        
        task_list["tasks"][str(task_id)] = {
            "id": task_id,
            "text": task_text,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "completed": False
        }
        
        task_list["next_task_id"] += 1
        self._save_user_data(user_data)
        return task_id
    
    def get_tasks(self, chat_id: int, list_name: str = None) -> List[dict]:
        user_data = self._load_user_data(chat_id)
        
        if list_name is None:
            list_name = user_data["active_list"]
        
        if list_name not in user_data["lists"]:
            return []
        
        tasks = list(user_data["lists"][list_name]["tasks"].values())
        return sorted(tasks, key=lambda x: x["id"])
    
    def complete_task(self, chat_id: int, task_id: int, list_name: str = None) -> bool:
        user_data = self._load_user_data(chat_id)
        
        if list_name is None:
            list_name = user_data["active_list"]
        
        if list_name not in user_data["lists"]:
            return False
        
        task_list = user_data["lists"][list_name]
        task_key = str(task_id)
        
        if task_key in task_list["tasks"]:
            task_list["tasks"][task_key]["completed"] = True
            self._save_user_data(user_data)
            return True
        return False
    
    def delete_task(self, chat_id: int, task_id: int, list_name: str = None) -> bool:
        user_data = self._load_user_data(chat_id)
        
        if list_name is None:
            list_name = user_data["active_list"]
        
        if list_name not in user_data["lists"]:
            return False
        
        task_list = user_data["lists"][list_name]
        task_key = str(task_id)
        
        if task_key in task_list["tasks"]:
            del task_list["tasks"][task_key]
            self._save_user_data(user_data)
            return True
        return False