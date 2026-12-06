import sys, time
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidgetItem, QHeaderView
from PyQt6.QtCore import QTimer
from untitled import Ui_MainWindow
import db
import serial_port

DELAY = 3
OPEN_ANGLE, CLOSED_ANGLE = 90, 0


class DoorApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = u = Ui_MainWindow()
        u.setupUi(self)
        db.init_db()
        s = db.get_settings()
        self.mode, self.limit, self.locked = s["mode"], int(s["threshold_distance"]), bool(s["locked"])
        self.door = False
        self.present, self.dist, self.free_since = False, 0, None

        u.spinDist.setRange(10, 200)
        u.spinDist.setValue(self.limit)
        u.tableHistory.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

        u.btnOpen.clicked.connect(self.manual_open)
        u.btnLock.clicked.connect(lambda: self.set_lock(True))
        u.btnUnlock.clicked.connect(lambda: self.set_lock(False))
        u.btnClose.clicked.connect(self.manual_close)
        u.btnAuto.clicked.connect(lambda: self.set_mode("auto"))
        u.btnManual.clicked.connect(lambda: self.set_mode("manual"))
        u.btnApply.clicked.connect(self.apply_limit)
        u.pushButton.clicked.connect(self.clear_log)

        if not serial_port.open_port():
            self.statusBar().showMessage(f"Arduino не найдена на {serial_port.PORT}")

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.refresh()

    def record(self, *events):
        mid = db.add_measurement(self.dist, OPEN_ANGLE if self.door else CLOSED_ANGLE,
                                 "open" if self.door else "closed")
        msg = "; ".join(e for e in events if e)
        if msg:
            db.add_event(mid, msg)
        self.refresh()

    def tick(self):
        dist = serial_port.read_distance()
        if dist is None:
            return
        self.dist = dist
        self.present = dist < self.limit
        events = []
        if self.mode == "auto":
            if self.present:
                self.free_since = None
                events.append(self.set_door(True, "Открытие (авто)"))
            elif self.door:
                self.free_since = self.free_since or time.time()
                if time.time() - self.free_since >= DELAY:
                    events.append(self.set_door(False, "Закрытие (авто)"))
        self.record(*events)

    def set_door(self, open_, event):
        if open_ == self.door or (open_ and self.locked):
            return None
        self.door = open_
        self.free_since = None
        serial_port.send_command("OPEN" if open_ else "CLOSE")
        return event

    def manual_open(self):
        if self.locked:
            self.statusBar().showMessage("Дверь заблокирована замком", 3000)
            self.record("Открытие заблокировано (замок)")
        else:
            self.record(self.set_door(True, "Открытие (ручное)"))

    def set_lock(self, value):
        if value and self.door and self.present:
            self.statusBar().showMessage("Нельзя заблокировать: в зоне двери есть объект", 3000)
            self.record("Закрытие заблокировано")
            return
        self.locked = value
        db.set_setting("locked", int(value))
        closed = self.set_door(False, "Закрытие (замок)") if value else None
        self.record(closed, "Заблокирована" if value else "Разблокирована")

    def manual_close(self):
        if self.present:
            self.statusBar().showMessage("Закрытие заблокировано: в зоне двери есть объект", 3000)
            self.record("Закрытие заблокировано")
        else:
            self.record(self.set_door(False, "Закрытие (ручное)"))

    def set_mode(self, mode):
        self.mode = mode
        self.free_since = None
        db.set_setting("mode", mode)
        self.record("Смена режима: " + ("ручной" if mode == "manual" else "авто"))

    def apply_limit(self):
        self.limit = self.ui.spinDist.value()
        db.set_setting("threshold_distance", self.limit)
        self.record(f"Смена порога: {self.limit} см")

    def clear_log(self):
        db.clear_history()
        self.refresh()

    def closeEvent(self, event):
        serial_port.close_port()
        event.accept()

    def refresh(self):
        u, manual = self.ui, self.mode == "manual"
        u.lblDist.setText(f"Расстояние:  ")
        u.lblMode.setText("Режим: " + ("Ручной" if manual else "Авто"))
        u.lblState.setText("Состояние двери: " + ("Открыта" if self.door else "Закрыта"))
        u.lblLockSt.setText("Блокировка: " + ("Заблокирована" if self.locked else "Разблокирована"))
        u.btnOpen.setEnabled(manual)
        u.btnClose.setEnabled(manual)
        u.btnLock.setEnabled(not self.locked)
        u.btnUnlock.setEnabled(self.locked)
        rows = db.last_records(50)
        u.tableHistory.setRowCount(len(rows))
        for r, row in enumerate(rows):
            event = row["message"] or ("Дверь открыта" if row["state"] == "open" else "Дверь закрыта")
            for c, val in enumerate([row["id"], event, f"{row['distance']:.0f}", row["created_at"]]):
                u.tableHistory.setItem(r, c, QTableWidgetItem(str(val)))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = DoorApp()
    window.show()
    sys.exit(app.exec())