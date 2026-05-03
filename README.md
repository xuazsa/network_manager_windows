# 网络设备管理器 (Network Device Manager)

基于 PyQt5 的网络设备管理工具，支持思科、华为、H3C 等设备。

## 功能

- 设备管理（添加/编辑/删除/分组）
- 命令执行（Telnet/SSH）
- VLAN 管理
- 配置备份与对比
- 网段扫描
- 命令历史记录
- 密码加密存储
- JSON 导入/导出

## 安装

### Windows
双击 `install.bat`

### Linux
pip install -r requirements.txt

## 运行

### Windows
双击 `run.bat`

### Linux
python3 main.py

## 设备类型支持

- Cisco IOS (Telnet/SSH)
- Cisco IOS-XE (SSH)
- Cisco NX-OS (SSH)
- Huawei (Telnet/SSH)
- H3C/HP Comware (SSH)
- Arista EOS (SSH)
- Juniper JunOS (SSH)