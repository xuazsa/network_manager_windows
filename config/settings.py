"""全局配置文件"""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')
DB_PATH = os.path.join(DATA_DIR, 'network_manager.db')
BACKUP_DIR = os.path.join(DATA_DIR, 'backups')

DEVICE_TYPES = {
    'cisco_ios': 'Cisco IOS (SSH)',
    'cisco_ios_telnet': 'Cisco IOS (Telnet)',
    'cisco_xe': 'Cisco IOS-XE (SSH)',
    'cisco_nxos': 'Cisco NX-OS (SSH)',
    'huawei': 'Huawei (SSH)',
    'huawei_telnet': 'Huawei (Telnet)',
    'hp_comware': 'H3C/HP Comware (SSH)',
    'arista_eos': 'Arista EOS (SSH)',
    'juniper': 'Juniper JunOS (SSH)',
}

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)