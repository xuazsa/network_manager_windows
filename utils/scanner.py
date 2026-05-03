"""设备扫描器"""
import socket
from PyQt5.QtCore import QThread, pyqtSignal

class DeviceScanner(QThread):
    result = pyqtSignal(dict, bool, str)
    
    def __init__(self, device_dict):
        super().__init__()
        self.device_dict = device_dict
    
    def run(self):
        device_id = self.device_dict.get('id')
        name = self.device_dict.get('name', 'Unknown')
        host = self.device_dict.get('host')
        port = self.device_dict.get('port', 22)
        
        try:
            sock = socket.socket()
            sock.settimeout(3)
            result = sock.connect_ex((host, port))
            sock.close()
            
            if result != 0:
                self.result.emit({'id': device_id, 'name': name}, False, '端口不可达')
                return
            
            self.result.emit({'id': device_id, 'name': name}, True, f'端口 {port} 开放')
        except Exception as e:
            self.result.emit({'id': device_id, 'name': name}, False, str(e)[:80])

class NetworkScanner(QThread):
    found = pyqtSignal(str, int, bool)
    
    def __init__(self, subnet, ports=None):
        super().__init__()
        self.subnet = subnet
        self.ports = ports or [22, 23, 80, 443]
    
    def run(self):
        base = '.'.join(self.subnet.split('.')[:-1])
        for i in range(1, 255):
            host = f"{base}.{i}"
            for port in self.ports:
                try:
                    sock = socket.socket()
                    sock.settimeout(0.3)
                    if sock.connect_ex((host, port)) == 0:
                        self.found.emit(host, port, True)
                    sock.close()
                except:
                    pass