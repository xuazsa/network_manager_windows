"""
PyQt5 主界面 - 网络设备管理器（真机版）
适用于真实思科/华为/H3C 交换机、路由器
"""
import sys
import json
from datetime import datetime
from threading import Thread

from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *

from database.db_manager import DatabaseManager
from models.device import Device
from utils.scanner import DeviceScanner, NetworkScanner
from utils.crypto import crypto
from config.settings import DEVICE_TYPES, BACKUP_DIR


class MainWindow(QMainWindow):
    # 信号定义
    log_signal = pyqtSignal(str)
    vlan_table_signal = pyqtSignal(list)
    backup_list_signal = pyqtSignal(list)
    status_signal = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()
        self.scanner = None
        self.net_scanner = None
        
        self.setWindowTitle("网络设备管理器 - 真机版")
        self.setGeometry(100, 100, 1200, 800)
        
        # 连接信号
        self.log_signal.connect(self._safe_log)
        self.vlan_table_signal.connect(self._safe_update_vlan_table)
        self.backup_list_signal.connect(self._safe_update_backup_list)
        self.status_signal.connect(self.statusBar().showMessage)
        
        self.init_ui()
        self.refresh_device_list()
        self.load_settings()
    
    def _safe_log(self, text):
        self.cmd_output.append(text)
        cursor = self.cmd_output.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.cmd_output.setTextCursor(cursor)
    
    def _safe_update_vlan_table(self, data):
        self.vlan_table.setRowCount(0)
        for row_data in data:
            row = self.vlan_table.rowCount()
            self.vlan_table.insertRow(row)
            for col, value in enumerate(row_data):
                self.vlan_table.setItem(row, col, QTableWidgetItem(value))
    
    def _safe_update_backup_list(self, items):
        self.backup_list.clear()
        for text in items:
            self.backup_list.addItem(text)
    
    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        
        # ==================== 左侧面板 ====================
        left_panel = QWidget()
        left_panel.setMaximumWidth(350)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(5, 5, 5, 5)
        
        # 设备分组
        top_bar = QHBoxLayout()
        self.group_combo = QComboBox()
        self.group_combo.addItem("全部组")
        self.group_combo.currentTextChanged.connect(self.refresh_device_list)
        top_bar.addWidget(QLabel("分组:"))
        top_bar.addWidget(self.group_combo)
        left_layout.addLayout(top_bar)
        
        # 设备列表
        self.device_tree = QTreeWidget()
        self.device_tree.setHeaderLabels(["设备", "主机:端口", "状态"])
        self.device_tree.setColumnWidth(0, 120)
        self.device_tree.setColumnWidth(1, 140)
        self.device_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.device_tree.customContextMenuRequested.connect(self.show_context_menu)
        self.device_tree.itemSelectionChanged.connect(self.on_device_selected)
        left_layout.addWidget(self.device_tree)
        
        # 设备信息
        info_group = QGroupBox("选中设备信息")
        info_layout = QFormLayout(info_group)
        self.info_name = QLabel("-")
        self.info_host = QLabel("-")
        self.info_type = QLabel("-")
        self.info_location = QLabel("-")
        info_layout.addRow("名称:", self.info_name)
        info_layout.addRow("地址:", self.info_host)
        info_layout.addRow("类型:", self.info_type)
        info_layout.addRow("位置:", self.info_location)
        left_layout.addWidget(info_group)
        
        # 按钮
        btn_layout = QHBoxLayout()
        btn_add = QPushButton("➕ 添加")
        btn_add.clicked.connect(self.add_device_dialog)
        btn_scan = QPushButton("🔍 扫描")
        btn_scan.clicked.connect(self.scan_selected)
        btn_edit = QPushButton("✏️ 编辑")
        btn_edit.clicked.connect(self.edit_device_dialog)
        btn_delete = QPushButton("🗑️ 删除")
        btn_delete.clicked.connect(self.delete_device)
        btn_layout.addWidget(btn_add)
        btn_layout.addWidget(btn_scan)
        btn_layout.addWidget(btn_edit)
        btn_layout.addWidget(btn_delete)
        left_layout.addLayout(btn_layout)
        
        btn_layout_bottom = QHBoxLayout()
        btn_save_db = QPushButton("💾 保存到数据库")
        btn_save_db.clicked.connect(self.save_to_db)
        btn_export = QPushButton("📤 导出JSON")
        btn_export.clicked.connect(self.export_devices)
        btn_import = QPushButton("📥 导入JSON")
        btn_import.clicked.connect(self.import_devices)
        btn_layout_bottom.addWidget(btn_save_db)
        btn_layout_bottom.addWidget(btn_export)
        btn_layout_bottom.addWidget(btn_import)
        left_layout.addLayout(btn_layout_bottom)
        
        # ==================== 右侧面板 ====================
        right_panel = QTabWidget()
        
        # ---- 标签页1: 命令执行 ----
        cmd_tab = QWidget()
        cmd_layout = QVBoxLayout(cmd_tab)
        
        quick_cmds = QHBoxLayout()
        for text, cmd in [
            ("版本", "show version"),
            ("VLAN", "show vlan"),
            ("接口", "show ip interface brief"),
            ("配置", "show running-config"),
            ("MAC表", "show mac address-table"),
            ("邻居", "show cdp neighbors"),
        ]:
            btn = QPushButton(text)
            btn.clicked.connect(lambda checked, c=cmd: self.quick_command(c))
            quick_cmds.addWidget(btn)
        cmd_layout.addLayout(quick_cmds)
        
        self.cmd_output = QTextEdit()
        self.cmd_output.setReadOnly(True)
        self.cmd_output.setFont(QFont("Courier New", 10))
        cmd_layout.addWidget(self.cmd_output)
        
        input_layout = QHBoxLayout()
        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("输入命令，回车执行...")
        self.cmd_input.returnPressed.connect(self.send_command)
        input_layout.addWidget(QLabel("命令:"))
        input_layout.addWidget(self.cmd_input)
        self.cmd_send_btn = QPushButton("发送")
        self.cmd_send_btn.clicked.connect(self.send_command)
        input_layout.addWidget(self.cmd_send_btn)
        self.btn_save_output = QPushButton("💾 保存输出")
        self.btn_save_output.clicked.connect(self.save_output)
        input_layout.addWidget(self.btn_save_output)
        self.btn_clear_output = QPushButton("🗑️ 清空")
        self.btn_clear_output.clicked.connect(lambda: self.cmd_output.clear())
        input_layout.addWidget(self.btn_clear_output)
        cmd_layout.addLayout(input_layout)
        right_panel.addTab(cmd_tab, "📟 命令执行")
        
        # ---- 标签页2: VLAN管理 ----
        vlan_tab = QWidget()
        vlan_layout = QVBoxLayout(vlan_tab)
        vlan_table_layout = QHBoxLayout()
        self.vlan_table = QTableWidget()
        self.vlan_table.setColumnCount(4)
        self.vlan_table.setHorizontalHeaderLabels(["VLAN ID", "名称", "状态", "端口"])
        self.vlan_table.horizontalHeader().setStretchLastSection(True)
        vlan_table_layout.addWidget(self.vlan_table)
        
        vlan_btn_layout = QVBoxLayout()
        btn_refresh_vlan = QPushButton("🔄 刷新")
        btn_refresh_vlan.clicked.connect(self.refresh_vlan)
        btn_add_vlan = QPushButton("➕ 添加VLAN")
        btn_add_vlan.clicked.connect(self.add_vlan_dialog)
        btn_del_vlan = QPushButton("➖ 删除VLAN")
        btn_del_vlan.clicked.connect(self.delete_vlan)
        vlan_btn_layout.addWidget(btn_refresh_vlan)
        vlan_btn_layout.addWidget(btn_add_vlan)
        vlan_btn_layout.addWidget(btn_del_vlan)
        vlan_btn_layout.addStretch()
        vlan_table_layout.addLayout(vlan_btn_layout)
        vlan_layout.addLayout(vlan_table_layout)
        right_panel.addTab(vlan_tab, "🏷️ VLAN管理")
        
        # ---- 标签页3: 配置备份 ----
        backup_tab = QWidget()
        backup_layout = QVBoxLayout(backup_tab)
        self.backup_list = QListWidget()
        backup_layout.addWidget(QLabel("配置备份历史:"))
        backup_layout.addWidget(self.backup_list)
        backup_btn_layout = QHBoxLayout()
        btn_backup_now = QPushButton("💾 立即备份")
        btn_backup_now.clicked.connect(self.backup_config)
        btn_restore = QPushButton("📥 查看选中")
        btn_restore.clicked.connect(self.view_backup)
        btn_diff = QPushButton("📊 对比最新")
        btn_diff.clicked.connect(self.diff_config)
        backup_btn_layout.addWidget(btn_backup_now)
        backup_btn_layout.addWidget(btn_restore)
        backup_btn_layout.addWidget(btn_diff)
        backup_layout.addLayout(backup_btn_layout)
        right_panel.addTab(backup_tab, "💾 配置备份")
        
        # ---- 标签页4: 历史记录 ----
        history_tab = QWidget()
        history_layout = QVBoxLayout(history_tab)
        self.history_table = QTableWidget()
        self.history_table.setColumnCount(4)
        self.history_table.setHorizontalHeaderLabels(["时间", "设备", "命令", "状态"])
        self.history_table.horizontalHeader().setStretchLastSection(True)
        history_layout.addWidget(self.history_table)
        btn_refresh_history = QPushButton("刷新历史")
        btn_refresh_history.clicked.connect(self.refresh_history)
        history_layout.addWidget(btn_refresh_history)
        right_panel.addTab(history_tab, "📜 历史")
        
        # ---- 标签页5: 网段扫描 ----
        scan_tab = QWidget()
        scan_layout = QVBoxLayout(scan_tab)
        scan_input = QHBoxLayout()
        self.subnet_input = QLineEdit("192.168.1.0")
        self.subnet_input.setPlaceholderText("例: 192.168.1.0")
        scan_input.addWidget(QLabel("网段:"))
        scan_input.addWidget(self.subnet_input)
        btn_net_scan = QPushButton("扫描网段")
        btn_net_scan.clicked.connect(self.scan_network)
        scan_input.addWidget(btn_net_scan)
        scan_layout.addLayout(scan_input)
        self.scan_result = QTextEdit()
        self.scan_result.setReadOnly(True)
        self.scan_result.setFont(QFont("Courier New", 10))
        scan_layout.addWidget(self.scan_result)
        right_panel.addTab(scan_tab, "🔎 网段扫描")
        
        main_layout.addWidget(left_panel)
        main_layout.addWidget(right_panel)
        self.statusBar().showMessage("真机版就绪 | 选择设备开始操作")
    
    # ==================== 设备列表操作 ====================
    
    def refresh_device_list(self, group=None):
        self.device_tree.clear()
        self.group_combo.blockSignals(True)
        self.group_combo.clear()
        self.group_combo.addItem("全部组")
        groups = self.db.get_device_groups()
        for g in groups:
            self.group_combo.addItem(g)
        selected_group = self.group_combo.currentText()
        if selected_group == "全部组":
            devices = self.db.get_all_devices()
        else:
            devices = self.db.get_all_devices(group=selected_group)
        self.group_combo.blockSignals(False)
        for dev in devices:
            item = QTreeWidgetItem([
                dev['name'],
                f"{dev['host']}:{dev['port']}",
                "⚪ 未检测"
            ])
            item.setData(0, Qt.UserRole, dev)
            self.device_tree.addTopLevelItem(item)
    
    def on_device_selected(self):
        items = self.device_tree.selectedItems()
        if not items:
            return
        dev = items[0].data(0, Qt.UserRole)
        self.info_name.setText(dev.get('name', '-'))
        self.info_host.setText(f"{dev.get('host', '-')}:{dev.get('port', '-')}")
        self.info_type.setText(dev.get('device_type', '-'))
        self.info_location.setText(dev.get('location', '-'))
        self.statusBar().showMessage(f"已选择: {dev.get('name')}")
    
    def get_selected_device(self):
        items = self.device_tree.selectedItems()
        if items:
            return items[0].data(0, Qt.UserRole)
        return None
    
    # ==================== 设备CRUD ====================
    
    def add_device_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("添加设备")
        layout = QFormLayout(dialog)
        
        name_edit = QLineEdit()
        host_edit = QLineEdit()
        port_edit = QSpinBox(); port_edit.setRange(1, 65535); port_edit.setValue(22)
        type_combo = QComboBox()
        # 真机优先用SSH
        ssh_types = {k: v for k, v in DEVICE_TYPES.items() if 'telnet' not in k.lower()}
        for key, label in ssh_types.items():
            type_combo.addItem(label, key)
        user_edit = QLineEdit("admin")
        pass_edit = QLineEdit()
        pass_edit.setEchoMode(QLineEdit.Password)
        pass_edit.setPlaceholderText("输入密码")
        desc_edit = QLineEdit()
        loc_edit = QLineEdit()
        group_edit = QLineEdit("Default")
        
        layout.addRow("名称*:", name_edit)
        layout.addRow("主机*:", host_edit)
        layout.addRow("端口:", port_edit)
        layout.addRow("类型:", type_combo)
        layout.addRow("用户名:", user_edit)
        layout.addRow("密码:", pass_edit)
        layout.addRow("描述:", desc_edit)
        layout.addRow("位置:", loc_edit)
        layout.addRow("分组:", group_edit)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        
        if dialog.exec_():
            name = name_edit.text().strip()
            host = host_edit.text().strip()
            if not name or not host:
                QMessageBox.warning(self, "错误", "名称和主机不能为空")
                return
            
            enc_pass = crypto.encrypt(pass_edit.text().strip() or 'admin')
            dev_id = self.db.add_device(
                name=name, host=host, port=port_edit.value(),
                device_type=type_combo.currentData(),
                username=user_edit.text().strip() or 'admin',
                password=enc_pass,
                description=desc_edit.text().strip(),
                location=loc_edit.text().strip(),
                group=group_edit.text().strip() or 'Default'
            )
            if dev_id:
                self.refresh_device_list()
                self.log_signal.emit(f"✅ 已添加设备: {name} ({host})")
            else:
                QMessageBox.warning(self, "错误", "设备名称已存在")
    
    def edit_device_dialog(self):
        dev = self.get_selected_device()
        if not dev:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(f"编辑: {dev['name']}")
        layout = QFormLayout(dialog)
        host_edit = QLineEdit(dev.get('host', ''))
        port_edit = QSpinBox(); port_edit.setRange(1, 65535); port_edit.setValue(dev.get('port', 22))
        type_combo = QComboBox()
        for key, label in DEVICE_TYPES.items():
            type_combo.addItem(label, key)
        current_type = dev.get('device_type', '')
        for i in range(type_combo.count()):
            if type_combo.itemData(i) == current_type:
                type_combo.setCurrentIndex(i)
                break
        user_edit = QLineEdit(dev.get('username', 'admin'))
        pass_edit = QLineEdit()
        pass_edit.setEchoMode(QLineEdit.Password)
        pass_edit.setPlaceholderText("留空不修改密码")
        desc_edit = QLineEdit(dev.get('description', ''))
        loc_edit = QLineEdit(dev.get('location', ''))
        group_edit = QLineEdit(dev.get('group_name', 'Default'))
        
        layout.addRow("主机:", host_edit)
        layout.addRow("端口:", port_edit)
        layout.addRow("类型:", type_combo)
        layout.addRow("用户名:", user_edit)
        layout.addRow("密码:", pass_edit)
        layout.addRow("描述:", desc_edit)
        layout.addRow("位置:", loc_edit)
        layout.addRow("分组:", group_edit)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        
        if dialog.exec_():
            kwargs = {
                'host': host_edit.text().strip(),
                'port': port_edit.value(),
                'device_type': type_combo.currentData(),
                'username': user_edit.text().strip(),
                'description': desc_edit.text().strip(),
                'location': loc_edit.text().strip(),
                'group_name': group_edit.text().strip(),
            }
            if pass_edit.text().strip():
                kwargs['password_encrypted'] = crypto.encrypt(pass_edit.text().strip())
            self.db.update_device(dev['id'], **kwargs)
            self.refresh_device_list()
            self.log_signal.emit(f"✅ 已更新设备: {dev['name']}")
    
    def delete_device(self):
        dev = self.get_selected_device()
        if not dev:
            return
        reply = QMessageBox.question(self, "确认", f"确认删除 {dev['name']}?")
        if reply == QMessageBox.Yes:
            self.db.delete_device(dev['id'])
            self.refresh_device_list()
            self.log_signal.emit(f"🗑️ 已删除: {dev['name']}")
    
    # ==================== 保存/导入/导出 ====================
    
    def save_to_db(self):
        devices = self.db.get_all_devices()
        self.log_signal.emit(f"✅ 已保存 {len(devices)} 台设备到数据库")
    
    def export_devices(self):
        devices = self.db.get_all_devices()
        export_data = []
        for dev in devices:
            export_data.append({
                'name': dev['name'], 'host': dev['host'],
                'port': dev['port'], 'device_type': dev['device_type'],
                'username': dev['username'],
                'description': dev.get('description', ''),
                'location': dev.get('location', ''),
                'group_name': dev.get('group_name', 'Default'),
            })
        filename, _ = QFileDialog.getSaveFileName(
            self, "导出设备列表", "devices_export.json", "JSON文件 (*.json)"
        )
        if filename:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)
            self.log_signal.emit(f"✅ 已导出 {len(export_data)} 台设备")
    
    def import_devices(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "导入设备列表", "", "JSON文件 (*.json)"
        )
        if not filename:
            return
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                import_data = json.load(f)
            count = 0
            for dev in import_data:
                dev_id = self.db.add_device(
                    name=dev['name'], host=dev['host'],
                    port=dev.get('port', 22),
                    device_type=dev.get('device_type', 'cisco_ios'),
                    username=dev.get('username', 'admin'),
                    password=crypto.encrypt('admin'),
                    description=dev.get('description', ''),
                    location=dev.get('location', ''),
                    group=dev.get('group_name', 'Default'),
                )
                if dev_id:
                    count += 1
            self.refresh_device_list()
            self.log_signal.emit(f"✅ 成功导入 {count} 台设备")
        except Exception as e:
            QMessageBox.warning(self, "导入失败", str(e))
    
    def save_output(self):
        text = self.cmd_output.toPlainText()
        if not text.strip():
            return
        filename, _ = QFileDialog.getSaveFileName(
            self, "保存输出", f"output_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            "文本文件 (*.txt)"
        )
        if filename:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(text)
            self.status_signal.emit(f"已保存: {filename}")
    
    # ==================== 扫描 ====================
    
    def scan_selected(self):
        dev = self.get_selected_device()
        if not dev:
            return
        self.log_signal.emit(f"\n扫描: {dev['name']}...")
        self.scanner = DeviceScanner(dev)
        self.scanner.result.connect(self.on_scan_result)
        self.scanner.start()
    
    def on_scan_result(self, dev_info, success, msg):
        status = "✅ 在线" if success else "❌ 离线"
        self.log_signal.emit(f"  {status}: {msg}")
        for i in range(self.device_tree.topLevelItemCount()):
            item = self.device_tree.topLevelItem(i)
            d = item.data(0, Qt.UserRole)
            if d and d.get('id') == dev_info.get('id'):
                item.setText(2, status)
                break
    
    # ==================== 命令执行 ====================
    
    def send_command(self):
        dev = self.get_selected_device()
        if not dev:
            return
        cmd = self.cmd_input.text().strip()
        if not cmd:
            return
        self.cmd_input.clear()
        self.log_signal.emit(f"\n[{dev['name']}] > {cmd}")
        self._execute_command(dev, cmd)
    
    def quick_command(self, cmd):
        dev = self.get_selected_device()
        if not dev:
            return
        self.log_signal.emit(f"\n[{dev['name']}] > {cmd}")
        self._execute_command(dev, cmd)
    
    def _execute_command(self, dev_dict, cmd):
        def run():
            try:
                dev = Device(
                    name=dev_dict['name'], host=dev_dict['host'],
                    port=dev_dict.get('port', 22),
                    device_type=dev_dict.get('device_type', 'cisco_ios'),
                    username=dev_dict.get('username', 'admin'),
                    password=dev_dict.get('password_encrypted', ''),
                )
                conn = dev.connect()
                output = conn.send_command(cmd, read_timeout=30)
                conn.disconnect()
                self.log_signal.emit(output)
                self.db.save_command(dev_dict['id'], cmd, output, 'success')
            except Exception as e:
                self.log_signal.emit(f"❌ 错误: {e}")
                self.db.save_command(dev_dict['id'], cmd, str(e), 'failed')
        Thread(target=run, daemon=True).start()
    
    def _execute_config(self, dev_dict, commands):
        def run():
            try:
                dev = Device(
                    name=dev_dict['name'], host=dev_dict['host'],
                    port=dev_dict.get('port', 22),
                    device_type=dev_dict.get('device_type', 'cisco_ios'),
                    username=dev_dict.get('username', 'admin'),
                    password=dev_dict.get('password_encrypted', ''),
                )
                conn = dev.connect()
                output = conn.send_config_set(commands)
                conn.save_config()
                conn.disconnect()
                self.log_signal.emit(f"✅ 配置完成:\n{output}")
            except Exception as e:
                self.log_signal.emit(f"❌ 配置失败: {e}")
        Thread(target=run, daemon=True).start()
    
    # ==================== VLAN管理 ====================
    
    def refresh_vlan(self):
        dev = self.get_selected_device()
        if not dev:
            return
        self.log_signal.emit("⏳ 正在刷新VLAN...")
        
        def run():
            try:
                dev_obj = Device(
                    name=dev['name'], host=dev['host'],
                    port=dev.get('port', 22),
                    device_type=dev.get('device_type', 'cisco_ios'),
                    username=dev.get('username', 'admin'),
                    password=dev.get('password_encrypted', ''),
                )
                conn = dev_obj.connect()
                output = conn.send_command('show vlan brief', read_timeout=30)
                conn.disconnect()
                
                table_data = []
                lines = output.split('\n')
                for line in lines[2:]:  # 跳过表头
                    parts = line.split()
                    if len(parts) >= 2 and parts[0].isdigit():
                        table_data.append([
                            parts[0],
                            parts[1] if len(parts) > 1 else '',
                            parts[2] if len(parts) > 2 else 'active',
                            ' '.join(parts[3:]) if len(parts) > 3 else ''
                        ])
                
                self.vlan_table_signal.emit(table_data)
                self.log_signal.emit(f"✅ 刷新完成，共 {len(table_data)} 条")
            except Exception as e:
                self.log_signal.emit(f"❌ 刷新失败: {e}")
        
        Thread(target=run, daemon=True).start()
    
    def add_vlan_dialog(self):
        dev = self.get_selected_device()
        if not dev:
            return
        
        dialog = QDialog(self)
        dialog.setWindowTitle("添加VLAN")
        layout = QFormLayout(dialog)
        vlan_id = QSpinBox(); vlan_id.setRange(2, 4094)
        vlan_name = QLineEdit()
        layout.addRow("VLAN ID:", vlan_id)
        layout.addRow("名称:", vlan_name)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        
        if dialog.exec_():
            vlan_name_text = vlan_name.text().strip() or f'VLAN{vlan_id.value()}'
            cmds = [
                f'vlan {vlan_id.value()}',
                f'name {vlan_name_text}'
            ]
            self._execute_config(dev, cmds)
            QTimer.singleShot(1000, self.refresh_vlan)
    
    def delete_vlan(self):
        row = self.vlan_table.currentRow()
        if row < 0:
            return
        vlan_id = self.vlan_table.item(row, 0).text()
        dev = self.get_selected_device()
        if not dev or vlan_id == '1':
            QMessageBox.warning(self, "提示", "不能删除VLAN 1")
            return
        reply = QMessageBox.question(self, "确认", f"确认删除 VLAN {vlan_id}?")
        if reply == QMessageBox.Yes:
            self._execute_config(dev, [f'no vlan {vlan_id}'])
            QTimer.singleShot(1000, self.refresh_vlan)
    
    # ==================== 配置备份 ====================
    
    def backup_config(self):
        dev = self.get_selected_device()
        if not dev:
            return
        self.log_signal.emit("⏳ 正在备份配置...")
        
        def run():
            try:
                dev_obj = Device(
                    name=dev['name'], host=dev['host'],
                    port=dev.get('port', 22),
                    device_type=dev.get('device_type', 'cisco_ios'),
                    username=dev.get('username', 'admin'),
                    password=dev.get('password_encrypted', ''),
                )
                conn = dev_obj.connect()
                config = conn.send_command('show running-config', read_timeout=60)
                conn.disconnect()
                
                self.db.save_config_backup(dev['id'], config)
                filename = f"{BACKUP_DIR}/{dev['name']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.cfg"
                with open(filename, 'w') as f:
                    f.write(config)
                
                self.log_signal.emit(f"✅ 配置已备份: {filename}")
                backups = self.db.get_config_backups(dev['id'])
                items = [f"{b['backup_at']} [{b['backup_type']}]" for b in backups]
                self.backup_list_signal.emit(items)
            except Exception as e:
                self.log_signal.emit(f"❌ 备份失败: {e}")
        
        Thread(target=run, daemon=True).start()
    
    def refresh_backups(self, device_id):
        def run():
            backups = self.db.get_config_backups(device_id)
            items = [f"{b['backup_at']} [{b['backup_type']}]" for b in backups]
            self.backup_list_signal.emit(items)
        Thread(target=run, daemon=True).start()
    
    def view_backup(self):
        row = self.backup_list.currentRow()
        if row < 0:
            return
        dev = self.get_selected_device()
        if not dev:
            return
        backups = self.db.get_config_backups(dev['id'])
        if row < len(backups):
            config = backups[row]['config_text']
            dialog = QDialog(self)
            dialog.setWindowTitle("配置查看")
            dialog.resize(600, 400)
            layout = QVBoxLayout(dialog)
            text = QTextEdit()
            text.setPlainText(config)
            text.setFont(QFont("Courier New", 9))
            layout.addWidget(text)
            dialog.exec_()
    
    def diff_config(self):
        dev = self.get_selected_device()
        if not dev:
            return
        backups = self.db.get_config_backups(dev['id'], 2)
        if len(backups) < 2:
            QMessageBox.information(self, "提示", "需要至少2个备份才能对比")
            return
        self.log_signal.emit(f"\n===== 配置对比 =====")
        self.log_signal.emit(f"最新: {backups[0]['backup_at']}")
        self.log_signal.emit(f"上次: {backups[1]['backup_at']}")
    
    # ==================== 历史记录 ====================
    
    def refresh_history(self):
        dev = self.get_selected_device()
        device_id = dev['id'] if dev else None
        history = self.db.get_command_history(device_id)
        self.history_table.setRowCount(0)
        for h in history:
            row = self.history_table.rowCount()
            self.history_table.insertRow(row)
            self.history_table.setItem(row, 0, QTableWidgetItem(h.get('executed_at', '')))
            self.history_table.setItem(row, 1, QTableWidgetItem(f"ID:{h.get('device_id', '')}"))
            self.history_table.setItem(row, 2, QTableWidgetItem(h.get('command', '')))
            self.history_table.setItem(row, 3, QTableWidgetItem(h.get('status', '')))
    
    # ==================== 网段扫描 ====================
    
    def scan_network(self):
        subnet = self.subnet_input.text().strip()
        self.scan_result.clear()
        self.scan_result.append(f"扫描网段: {subnet}0/24\n")
        self.net_scanner = NetworkScanner(subnet)
        self.net_scanner.found.connect(self.on_net_scan_found)
        self.net_scanner.start()
    
    def on_net_scan_found(self, host, port, alive):
        self.scan_result.append(f"  {host}:{port} {'✅' if alive else ''}")
    
    # ==================== 右键菜单 ====================
    
    def show_context_menu(self, pos):
        item = self.device_tree.itemAt(pos)
        if not item:
            return
        dev = item.data(0, Qt.UserRole)
        menu = QMenu()
        menu.addAction("🔍 扫描检测", self.scan_selected)
        menu.addSeparator()
        menu.addAction("📋 查看VLAN", lambda: self.quick_command("show vlan"))
        menu.addAction("🔌 查看接口", lambda: self.quick_command("show ip interface brief"))
        menu.addAction("💾 备份配置", self.backup_config)
        menu.addSeparator()
        menu.addAction("✏️ 编辑", self.edit_device_dialog)
        menu.addAction("🗑️ 删除", self.delete_device)
        menu.exec_(self.device_tree.mapToGlobal(pos))
    
    # ==================== 设置 ====================
    
    def load_settings(self):
        width = self.db.get_setting('window_width')
        height = self.db.get_setting('window_height')
        if width and height:
            self.resize(int(width), int(height))
    
    def closeEvent(self, event):
        self.db.set_setting('window_width', str(self.width()))
        self.db.set_setting('window_height', str(self.height()))
        event.accept()