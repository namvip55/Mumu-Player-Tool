from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, QUrl
from PySide6.QtGui import QDesktopServices, QFontDatabase
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMainWindow, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)
from ..config import DEFAULT_PIPELINE_CONFIG_PATH, ROOT_DIR, PipelineConfig
from ..core.mumu import list_mumu_instances
from ..core.registry import GameRegistry


class MuMuControlWindow(QMainWindow):
    def __init__(self, config_path=DEFAULT_PIPELINE_CONFIG_PATH):
        super().__init__()
        font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"
        if font.is_file() and "Segoe UI" not in QFontDatabase.families():
            QFontDatabase.addApplicationFont(str(font))
        self.config_path = Path(config_path)
        self.config = PipelineConfig.load(self.config_path)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read_output)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(lambda error: self.log.appendPlainText(self.process.errorString()))
        self.setWindowTitle("MUMU-TOOL")
        self.resize(1040, 760)
        self.setMinimumSize(700, 520)
        self.setStyleSheet('''
            QWidget { font-family:"Segoe UI"; font-size:13px; color:#18372F; }
            QMainWindow { background:#F3F6F4; }
            QLineEdit,QComboBox { background:white; border:1px solid #CCD9D2; padding:9px; border-radius:6px; }
            QPushButton { background:#E3EEE8; border:0; padding:10px 16px; border-radius:6px; }
            QPushButton:hover { background:#CFE2D7; }
            QPushButton:disabled { color:#8C9D94; }
            QPlainTextEdit { background:#112D25; color:#DCF4E5; padding:12px; border:0; }
        ''')
        body = QWidget()
        self.setCentralWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(28, 24, 28, 24)
        title = QLabel("MUMU-TOOL")
        title.setStyleSheet("font-size:26px; font-weight:700;")
        layout.addWidget(title)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        form = QFormLayout()
        self.games = QComboBox()

        self.serial = QComboBox()
        self.serial.setEditable(True)
        if self.config.emulator.adb_serial:
            self.serial.addItem(self.config.emulator.adb_serial, self.config.emulator.adb_serial)
            self.serial.setEditText(self.config.emulator.adb_serial)
        self.refresh_serial_btn = QPushButton("Tìm MuMu")
        self.refresh_serial_btn.clicked.connect(self.refresh_instances)
        serial_row = QHBoxLayout()
        serial_row.addWidget(self.serial, 1)
        serial_row.addWidget(self.refresh_serial_btn)

        self.adb = QLineEdit(self.config.emulator.adb_path or "")
        self.adb.setPlaceholderText("Tự tìm adb.exe của MuMu")
        adb_browse = QPushButton("Chọn...")
        adb_browse.clicked.connect(self.browse_adb)
        adb_row = QHBoxLayout()
        adb_row.addWidget(self.adb, 1)
        adb_row.addWidget(adb_browse)

        self.settings = QLineEdit()
        self.settings.setPlaceholderText("Tệp cấu hình riêng của tool, nếu cần")
        settings_browse = QPushButton("Chọn...")
        settings_browse.clicked.connect(self.browse_settings)
        settings_row = QHBoxLayout()
        settings_row.addWidget(self.settings, 1)
        settings_row.addWidget(settings_browse)

        form.addRow("Game", self.games)
        form.addRow("Serial MuMu", serial_row)
        form.addRow("ADB", adb_row)
        form.addRow("Cấu hình tool", settings_row)
        layout.addLayout(form)
        row = QHBoxLayout()
        self.actions = []
        for title, callback in (
            ("Tải lại game", self.refresh_games),
            ("Danh sách MuMu", self.list_instances_action),
            ("Kiểm tra", lambda: self.run("probe")),
            ("Chạy thử", lambda: self.run("live", True)),
            ("Chạy tool", lambda: self.run("live")),
            ("README", self.open_readme),
        ):
            button = QPushButton(title)
            button.clicked.connect(callback)
            row.addWidget(button)
            self.actions.append(button)
        layout.addLayout(row)
        self.stop = QPushButton("Dừng phiên")
        self.stop.clicked.connect(self.stop_run)
        self.stop.setEnabled(False)
        layout.addWidget(self.stop)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)
        layout.addWidget(self.log, 1)
        self.refresh_games()

    def refresh_games(self):
        selected = self.games.currentData() or self.config.active_game
        self.games.clear()
        for manifest in GameRegistry().list_manifests():
            if not manifest.development_only:
                self.games.addItem(manifest.display_name, manifest.game_id)
        index = self.games.findData(selected)
        if index >= 0:
            self.games.setCurrentIndex(index)
        self.hint.setText(
            "Chọn game và kiểm tra kết nối trước khi chạy."
            if self.games.count() else
            'Chưa có game. Tạo tool bằng python scripts/new_tool.py game_id "Tên game" com.vendor.game "Công việc", rồi bấm Tải lại game.'
        )

    def refresh_instances(self):
        current = self.serial.currentText().strip()
        instances = list_mumu_instances(self.adb.text().strip() or None)
        self.serial.clear()
        for inst in instances:
            self.serial.addItem(f"{inst['label']} [{inst['serial']}]", inst["serial"])
        if current:
            idx = self.serial.findData(current)
            if idx >= 0:
                self.serial.setCurrentIndex(idx)
            else:
                self.serial.setEditText(current)
        elif instances:
            self.serial.setCurrentIndex(0)
        if instances:
            self.log.appendPlainText(f"Tìm thấy {len(instances)} MuMu instance.")
        else:
            self.log.appendPlainText("Không thấy MuMu instance đang chạy.")

    def list_instances_action(self):
        self.refresh_instances()
        self.run("list-instances")

    def browse_adb(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn adb.exe", self.adb.text().strip() or str(ROOT_DIR), "Executable (*.exe);;All Files (*)"
        )
        if path:
            self.adb.setText(path)

    def browse_settings(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn cấu hình tool", str(ROOT_DIR / "games"), "JSON (*.json);;All Files (*)"
        )
        if path:
            self.settings.setText(path)

    def run(self, mode, dry_run=False):
        if self.process.state() != QProcess.NotRunning:
            return
        if mode != "list-instances" and not self.games.currentData():
            self.log.appendPlainText("Tạo một plugin game trước khi chạy.")
            return
        serial_value = (self.serial.currentData() if self.serial.currentIndex() >= 0 and self.serial.currentText() == self.serial.itemText(self.serial.currentIndex()) else None) or self.serial.currentText()
        args = ["-u", "-m", "src.main", "--mode", mode, "--config", str(self.config_path)]
        if self.games.currentData():
            args += ["--game", self.games.currentData()]
        for flag, value in (("--adb-serial", serial_value), ("--adb-path", self.adb.text()), ("--game-settings", self.settings.text())):
            if value.strip():
                args += [flag, value.strip()]
        if dry_run:
            args.append("--dry-run")
        self.process.setWorkingDirectory(str(ROOT_DIR))
        self.log.appendPlainText("Bắt đầu " + mode + (" (chạy thử)" if dry_run else ""))
        for button in self.actions:
            button.setEnabled(False)
        self.stop.setEnabled(True)
        self.process.start(sys.executable, args)

    def read_output(self):
        output = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self.log.moveCursor(self.log.textCursor().MoveOperation.End)
        self.log.insertPlainText(output)

    def finished(self, code, status):
        self.read_output()
        self.log.appendPlainText(f"Phiên kết thúc, mã {code}")
        for button in self.actions:
            button.setEnabled(True)
        self.stop.setEnabled(False)

    def stop_run(self):
        if self.process.state() == QProcess.NotRunning:
            return
        self.process.terminate()
        if not self.process.waitForFinished(1500):
            self.process.kill()
            self.process.waitForFinished(500)

    def open_readme(self):
        game = self.games.currentData()
        path = ROOT_DIR / "games" / game / "README.md" if game else ROOT_DIR / "README.md"
        if not path.is_file():
            self.log.appendPlainText(f"Không tìm thấy README: {path}")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def closeEvent(self, event):
        self.stop_run()
        super().closeEvent(event)


def launch_qt_control_center(config_path=DEFAULT_PIPELINE_CONFIG_PATH):
    app = QApplication.instance() or QApplication(sys.argv)
    window = MuMuControlWindow(config_path)
    window.show()
    return app.exec()
