"""设备模型"""
from netmiko import ConnectHandler
from utils.crypto import crypto

class Device:
    def __init__(self, name, host, port=22, device_type='cisco_ios',
                 username='admin', password='', description='', location='', group='Default'):
        self.name = name
        self.host = host
        self.port = port
        self.device_type = device_type
        self.username = username
        self.password = password
        self.description = description
        self.location = location
        self.group = group
    
    def get_password(self):
        if self.password.startswith('gAAAAA'):
            return crypto.decrypt(self.password)
        return self.password
    
    def get_connection_params(self):
        return {
            'device_type': self.device_type,
            'host': self.host,
            'port': self.port,
            'username': self.username,
            'password': self.get_password(),
            'timeout': 10,
        }
    
    def connect(self):
        return ConnectHandler(**self.get_connection_params())