"""数据库管理器"""
import sqlite3
import json
from datetime import datetime
from config.settings import DB_PATH

class DatabaseManager:
    def __init__(self, db_path=None):
        self.db_path = db_path or DB_PATH
        self.init_db()
    
    def get_conn(self):
        return sqlite3.connect(self.db_path)
    
    def init_db(self):
        """初始化数据库表"""
        conn = self.get_conn()
        cursor = conn.cursor()
        
        # 设备表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                host TEXT NOT NULL,
                port INTEGER DEFAULT 23,
                device_type TEXT DEFAULT 'cisco_ios_telnet',
                username TEXT DEFAULT 'admin',
                password_encrypted TEXT,
                description TEXT,
                location TEXT,
                group_name TEXT DEFAULT 'Default',
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 设备配置备份表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS config_backups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id INTEGER NOT NULL,
                config_text TEXT NOT NULL,
                backup_type TEXT DEFAULT 'manual',
                backup_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE CASCADE
            )
        ''')
        
        # 命令历史表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS command_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id INTEGER,
                command TEXT NOT NULL,
                output TEXT,
                executed_at TEXT DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'success',
                FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE SET NULL
            )
        ''')
        
        # VLAN配置表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS vlan_configs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id INTEGER NOT NULL,
                vlan_id INTEGER NOT NULL,
                vlan_name TEXT,
                description TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE CASCADE
            )
        ''')
        
        # 系统设置表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        
        conn.commit()
        conn.close()
    
    # ===== 设备管理 =====
    
    def add_device(self, name, host, port=23, device_type='cisco_ios_telnet',
                   username='admin', password='', description='', location='', group='Default'):
        conn = self.get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO devices (name, host, port, device_type, username, 
                                     password_encrypted, description, location, group_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (name, host, port, device_type, username, password, description, location, group))
            conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            return None
        finally:
            conn.close()
    
    def update_device(self, device_id, **kwargs):
        conn = self.get_conn()
        cursor = conn.cursor()
        
        sets = ', '.join([f"{k}=?" for k in kwargs.keys()])
        sets += ", updated_at=CURRENT_TIMESTAMP"
        values = list(kwargs.values()) + [device_id]
        
        cursor.execute(f"UPDATE devices SET {sets} WHERE id=?", values)
        conn.commit()
        conn.close()
    
    def delete_device(self, device_id):
        conn = self.get_conn()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM devices WHERE id=?", (device_id,))
        conn.commit()
        conn.close()
    
    def get_device(self, device_id):
        conn = self.get_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM devices WHERE id=?", (device_id,))
        row = cursor.fetchone()
        conn.close()
        return self._row_to_dict(row) if row else None
    
    def get_all_devices(self, group=None):
        conn = self.get_conn()
        cursor = conn.cursor()
        if group:
            cursor.execute("SELECT * FROM devices WHERE group_name=? ORDER BY name", (group,))
        else:
            cursor.execute("SELECT * FROM devices ORDER BY group_name, name")
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_dict(r) for r in rows]
    
    def get_device_groups(self):
        conn = self.get_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT group_name FROM devices ORDER BY group_name")
        rows = cursor.fetchall()
        conn.close()
        return [r[0] for r in rows]
    
    # ===== 配置备份 =====
    
    def save_config_backup(self, device_id, config_text, backup_type='manual'):
        conn = self.get_conn()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO config_backups (device_id, config_text, backup_type)
            VALUES (?, ?, ?)
        ''', (device_id, config_text, backup_type))
        conn.commit()
        conn.close()
    
    def get_config_backups(self, device_id, limit=10):
        conn = self.get_conn()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM config_backups 
            WHERE device_id=? 
            ORDER BY backup_at DESC 
            LIMIT ?
        ''', (device_id, limit))
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_dict(r) for r in rows]
    
    # ===== VLAN管理 =====
    
    def add_vlan_config(self, device_id, vlan_id, vlan_name, description=''):
        conn = self.get_conn()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO vlan_configs (device_id, vlan_id, vlan_name, description)
            VALUES (?, ?, ?, ?)
        ''', (device_id, vlan_id, vlan_name, description))
        conn.commit()
        conn.close()
    
    def get_vlan_configs(self, device_id):
        conn = self.get_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM vlan_configs WHERE device_id=? ORDER BY vlan_id", (device_id,))
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_dict(r) for r in rows]
    
    # ===== 命令历史 =====
    
    def save_command(self, device_id, command, output, status='success'):
        conn = self.get_conn()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO command_history (device_id, command, output, status)
            VALUES (?, ?, ?, ?)
        ''', (device_id, command, output, status))
        conn.commit()
        conn.close()
    
    def get_command_history(self, device_id=None, limit=50):
        conn = self.get_conn()
        cursor = conn.cursor()
        if device_id:
            cursor.execute('''
                SELECT * FROM command_history WHERE device_id=? 
                ORDER BY executed_at DESC LIMIT ?
            ''', (device_id, limit))
        else:
            cursor.execute('''
                SELECT * FROM command_history 
                ORDER BY executed_at DESC LIMIT ?
            ''', (limit,))
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_dict(r) for r in rows]
    
    # ===== 系统设置 =====
    
    def set_setting(self, key, value):
        conn = self.get_conn()
        cursor = conn.cursor()
        cursor.execute('INSERT OR REPLACE INTO settings VALUES (?, ?)', (key, value))
        conn.commit()
        conn.close()
    
    def get_setting(self, key, default=None):
        conn = self.get_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key=?", (key,))
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else default
    
    def _row_to_dict(self, row):
        """将数据库行转为字典"""
        if not row:
            return None
        return {
            'id': row[0],
            'name': row[1],
            'host': row[2],
            'port': row[3],
            'device_type': row[4],
            'username': row[5],
            'password_encrypted': row[6] if len(row) > 6 else '',
            'description': row[7] if len(row) > 7 else '',
            'location': row[8] if len(row) > 8 else '',
            'group_name': row[9] if len(row) > 9 else 'Default',
            'is_active': row[10] if len(row) > 10 else 1,
            'created_at': row[11] if len(row) > 11 else '',
            'updated_at': row[12] if len(row) > 12 else '',
        }