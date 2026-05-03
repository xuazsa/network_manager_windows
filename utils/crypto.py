"""密码加密"""
import os
from cryptography.fernet import Fernet

class CryptoManager:
    def __init__(self, key_file='secret.key'):
        self.key_file = key_file
        if os.path.exists(key_file):
            with open(key_file, 'rb') as f:
                self.key = f.read()
        else:
            self.key = Fernet.generate_key()
            with open(key_file, 'wb') as f:
                f.write(self.key)
        self.cipher = Fernet(self.key)
    
    def encrypt(self, plaintext):
        return self.cipher.encrypt(plaintext.encode()).decode()
    
    def decrypt(self, ciphertext):
        return self.cipher.decrypt(ciphertext.encode()).decode()

crypto = CryptoManager()