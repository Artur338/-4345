
import sys
import time

from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QTableWidgetItem,
    QHeaderView
)
from PyQt6.QtCore import QTimer

from untitled import Ui_MainWindow
import db
import serial_port


DEFAULT_DELAY = 3
OPEN_ANGLE, CLOSED_ANGLE = 90, 0


class DoorApp(QMainWindow):
    def __init__(self):
        super().__init__()

        self.ui = u = Ui_MainWindow()
        u.setupUi(self)

        db.init_db()

        s = db.get_settings()

        self.mode = s["mode"]
        self.limit = int(s["threshold_distance"])
        self.locked = bool(s["locked"])

        self.door = False
        self.present = False
        self.dist = 0

        self.delay = DEFAULT_DELAY

        self.free_since = None
        self.open_since = None

        u.spinDist.setRange(10, 200)
        u.spinDist.setValue(self.limit)

        u.spinTime.setRange(1, 120)
        u.spinTime.setValue(self.delay)

        u.tableHistory.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        u.btnOpen.clicked.connect(self.manual_open)
        u.btnClose.clicked.connect(self.manual_close)

        u.btnLock.clicked.connect(lambda: self.set_lock(True))
        u.btnUnlock.clicked.connect(lambda: self.set_lock(False))

        u.btnAuto.clicked.connect(
            lambda: self.set_mode("auto")
        )
        u.btnManual.clicked.connect(
            lambda: self.set_mode("manual")
        )

        u.btnApply.clicked.connect(self.apply_limit)
        u.pushButton.clicked.connect(self.clear_log)

        # Подключение Arduino
        if not serial_port.open_port():
            self.statusBar().showMessage(
                f"Arduino не найдена на {serial_port.PORT}"
            )

        # Таймер обновления
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)

        self.refresh()

    def record(self, *events):
        msg = "; ".join(e for e in events if e)

        if msg:
            mid = db.add_measurement(
                self.dist,
                OPEN_ANGLE if self.door else CLOSED_ANGLE,
                "open" if self.door else "closed"
            )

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

                events.append(
                    self.set_door(True, "Открытие (авто)")
                )

            elif self.door:
                self.free_since = (
                    self.free_since or time.time()
                )

                if time.time() - self.free_since >= self.delay:
                    events.append(
                        self.set_door(False, "Закрытие (авто)")
                    )

        elif self.mode == "manual" and self.door:

            if self.open_since is not None:

                if time.time() - self.open_since >= self.delay:
                    events.append(
                        self.set_door(False, "Закрытие (по таймеру)")
                    )

        self.record(*events)

    def set_door(self, open_, event):

        if open_ == self.door:
            return None

        if open_ and self.locked:
            return None

        self.door = open_

        self.free_since = None

        self.open_since = time.time() if open_ else None

        serial_port.send_command(
            "OPEN" if open_ else "CLOSE"
        )

        return event

    def manual_open(self):

        if self.locked:
            self.statusBar().showMessage(
                "Дверь заблокирована замком", 3000
            )

            self.record("Открытие заблокировано (замок)")

        else:
            self.record(
                self.set_door(True, "Открытие (ручное)")
            )

    def set_lock(self, value):

        if value and self.door and self.present:
            self.statusBar().showMessage(
                "Нельзя заблокировать: в зоне двери есть объект",
                3000
            )

            self.record("Закрытие заблокировано")
            return

        self.locked = value

        db.set_setting("locked", int(value))

        closed = (
            self.set_door(False, "Закрытие (замок)")
            if value else None
        )

        self.record(
            closed,
            "Заблокирована" if value else "Разблокирована"
        )

    def manual_close(self):

        if self.present:
            self.statusBar().showMessage(
                "Закрытие заблокировано: в зоне двери есть объект",
                3000
            )

            self.record("Закрытие заблокировано")

        else:
            self.record(
                self.set_door(False, "Закрытие (ручное)")
            )

    def set_mode(self, mode):

        self.mode = mode
        self.free_since = None

        db.set_setting("mode", mode)

        self.record(
            "Смена режима: " +
            ("ручной" if mode == "manual" else "авто")
        )

    def apply_limit(self):

        self.limit = self.ui.spinDist.value()
        self.delay = self.ui.spinTime.value()

        db.set_setting(
            "threshold_distance",
            self.limit
        )

        self.record(
            f"Смена порога: {self.limit} см"
        )

        self.statusBar().showMessage(
            f"Настройки применены. Время открытия: {self.delay} сек",
            3000
        )

    def clear_log(self):

        db.clear_history()
        self.refresh()

    def closeEvent(self, event):

        serial_port.close_port()
        event.accept()

    def refresh(self):

        u = self.ui
        manual = self.mode == "manual"

        u.lblDist.setText(
            f"Расстояние:"
        )

        u.lblMode.setText(
            "Режим: " +
            ("Ручной" if manual else "Авто")
        )

        u.lblState.setText(
            "Состояние двери: " +
            ("Открыта" if self.door else "Закрыта")
        )

        sec = (
            int(time.time() - self.open_since)
            if self.open_since else 0
        )

        u.lblTime.setText(
            f"Дверь открыта: {sec} сек"
        )

        u.lblLockSt.setText(
            "Блокировка: " +
            ("Заблокирована" if self.locked else "Разблокирована")
        )

        u.btnOpen.setEnabled(manual)
        u.btnClose.setEnabled(manual)

        u.btnLock.setEnabled(not self.locked)
        u.btnUnlock.setEnabled(self.locked)

        rows = db.last_records(50)

        u.tableHistory.setRowCount(len(rows))

        for r, row in enumerate(rows):

            event = row["message"] or (
                "Дверь открыта"
                if row["state"] == "open"
                else "Дверь закрыта"
            )

            values = [
                row["id"],
                event,
                f"{row['distance']:.0f}",
                row["created_at"]
            ]

            for c, val in enumerate(values):
                u.tableHistory.setItem(
                    r, c, QTableWidgetItem(str(val))
                )


if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = DoorApp()
    window.show()

    sys.exit(app.exec())
