import cv2
from datetime import datetime

from PyQt6 import QtCore, QtGui, QtWidgets

from config.settings import FACES_DIR
from database.db_manager import DatabaseManager
from face_engine.recognizer import FaceRecognizer


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("OpenCV 人脸识别考勤")
        self.resize(900, 600)

        self.db = DatabaseManager()
        self.recognizer = FaceRecognizer()
        self.frame_counter = 0
        self.last_detected_name = ""

        self._setup_ui()
        self._setup_camera_timer()

    def _setup_ui(self) -> None:
        central_widget = QtWidgets.QWidget()
        self.setCentralWidget(central_widget)

        layout = QtWidgets.QVBoxLayout(central_widget)

        self.video_label = QtWidgets.QLabel("摄像头画面")
        self.video_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumHeight(400)
        layout.addWidget(self.video_label)

        button_layout = QtWidgets.QHBoxLayout()

        self.register_btn = QtWidgets.QPushButton("注册人脸")
        self.manage_btn = QtWidgets.QPushButton("员工管理")
        self.attendance_btn = QtWidgets.QPushButton("打卡记录")
        self.check_in_btn = QtWidgets.QPushButton("打卡上班")
        self.check_out_btn = QtWidgets.QPushButton("打卡下班")

        self.register_btn.clicked.connect(self.open_register_dialog)
        self.manage_btn.clicked.connect(self.open_management_dialog)
        self.attendance_btn.clicked.connect(self.open_attendance_dialog)
        self.check_in_btn.clicked.connect(self.check_in)
        self.check_out_btn.clicked.connect(self.check_out)

        button_layout.addWidget(self.register_btn)
        button_layout.addWidget(self.manage_btn)
        button_layout.addWidget(self.attendance_btn)
        button_layout.addWidget(self.check_in_btn)
        button_layout.addWidget(self.check_out_btn)

        layout.addLayout(button_layout)

        self.current_person_label = QtWidgets.QLabel("当前人脸: 无")
        layout.addWidget(self.current_person_label)

        self.status_label = QtWidgets.QLabel("状态: 就绪")
        layout.addWidget(self.status_label)

    def _setup_camera_timer(self) -> None:
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(30)

    def update_frame(self) -> None:
        frame = self.recognizer.capture_frame()
        if frame is None:
            return
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        height, width, _ = rgb_frame.shape
        bytes_per_line = 3 * width
        q_img = QtGui.QImage(
            rgb_frame.data.tobytes(),
            width,
            height,
            bytes_per_line,
            QtGui.QImage.Format.Format_RGB888,
        )
        pixmap = QtGui.QPixmap.fromImage(q_img)
        self.video_label.setPixmap(
            pixmap.scaled(
                self.video_label.size(), QtCore.Qt.AspectRatioMode.KeepAspectRatio
            )
        )

        self.frame_counter += 1
        if self.frame_counter % 15 == 0:
            self._update_current_face(frame)

    def _update_current_face(self, frame) -> None:
        face_encoding = self.recognizer.encode_face(frame)
        if face_encoding is None:
            self.current_person_label.setText("当前人脸: 无")
            self.last_detected_name = ""
            return

        known_encodings = self.db.list_face_encodings()
        matched_employee_id = self.recognizer.match_face(face_encoding, known_encodings)
        if matched_employee_id is None:
            self.current_person_label.setText("当前人脸: 未知")
            self.last_detected_name = ""
            return

        employee = self.db.get_employee_by_id(matched_employee_id)
        if employee is None:
            self.current_person_label.setText("当前人脸: 未知")
            self.last_detected_name = ""
            return

        name = employee["name"]
        if name != self.last_detected_name:
            self.current_person_label.setText(f"当前人脸: {name}")
            self.last_detected_name = name

    def open_register_dialog(self) -> None:
        self.timer.stop()
        dialog = RegisterDialog(self.db, self.recognizer, self)
        dialog.exec()
        self.timer.start(30)

    def open_management_dialog(self) -> None:
        dialog = EmployeeManagementDialog(self.db, self)
        dialog.exec()

    def open_attendance_dialog(self) -> None:
        dialog = AttendanceDialog(self.db, self)
        dialog.exec()

    def _process_attendance(self, action: str) -> None:
        frame = self.recognizer.capture_frame()
        if frame is None:
            self.status_label.setText("状态: 摄像头不可用")
            return

        face_encoding = self.recognizer.encode_face(frame)
        if face_encoding is None:
            self.status_label.setText("状态: 未检测到人脸")
            return

        known_encodings = self.db.list_face_encodings()
        matched_employee_id = self.recognizer.match_face(face_encoding, known_encodings)
        if matched_employee_id is None:
            self.status_label.setText("状态: 未识别到人员")
            return

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        today_record = self.db.get_today_attendance(matched_employee_id)

        if action == "check_in":
            if today_record and today_record["check_in_time"]:
                self.status_label.setText("状态: 今日已打卡上班")
                return
            self.db.create_or_update_attendance(matched_employee_id, now, None)
            self.status_label.setText("状态: 上班打卡成功")
        else:
            if not today_record or not today_record["check_in_time"]:
                self.status_label.setText("状态: 未找到上班打卡记录")
                return
            if today_record["check_out_time"]:
                self.status_label.setText("状态: 今日已打卡下班")
                return
            self.db.create_or_update_attendance(
                matched_employee_id, today_record["check_in_time"], now
            )
            self.status_label.setText("状态: 下班打卡成功")

    def check_in(self) -> None:
        self._process_attendance("check_in")

    def check_out(self) -> None:
        self._process_attendance("check_out")

    def closeEvent(self, a0: QtGui.QCloseEvent | None) -> None:
        self.recognizer.release()
        self.db.close()
        if a0 is not None:
            a0.accept()


class RegisterDialog(QtWidgets.QDialog):
    def __init__(
        self, db: DatabaseManager, recognizer: FaceRecognizer, parent=None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("注册人脸")
        self.resize(700, 500)

        self.db = db
        self.recognizer = recognizer
        self.captured_frame = None
        self.captured_encoding = None
        self.current_frame = None
        self.scan_counter = 0

        self._setup_ui()
        self._setup_camera_timer()

    def _setup_ui(self) -> None:
        layout = QtWidgets.QVBoxLayout(self)

        self.video_label = QtWidgets.QLabel("等待摄像头...")
        self.video_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumHeight(320)
        layout.addWidget(self.video_label)

        self.status_label = QtWidgets.QLabel("状态: 就绪")
        layout.addWidget(self.status_label)

        button_layout = QtWidgets.QHBoxLayout()
        self.capture_btn = QtWidgets.QPushButton("重新采集")
        self.next_btn = QtWidgets.QPushButton("下一步")
        self.next_btn.setEnabled(False)
        self.capture_btn.clicked.connect(self.resume_scan)
        self.next_btn.clicked.connect(self.show_form)
        button_layout.addWidget(self.capture_btn)
        button_layout.addWidget(self.next_btn)
        layout.addLayout(button_layout)

        self.form_widget = QtWidgets.QWidget()
        form_layout = QtWidgets.QFormLayout(self.form_widget)

        self.employee_id_input = QtWidgets.QLineEdit()
        self.name_input = QtWidgets.QLineEdit()
        self.department_input = QtWidgets.QLineEdit()
        self.email_input = QtWidgets.QLineEdit()
        self.phone_input = QtWidgets.QLineEdit()

        form_layout.addRow("员工编号", self.employee_id_input)
        form_layout.addRow("姓名", self.name_input)
        form_layout.addRow("部门", self.department_input)
        form_layout.addRow("邮箱", self.email_input)
        form_layout.addRow("电话", self.phone_input)

        self.save_btn = QtWidgets.QPushButton("保存")
        self.save_btn.clicked.connect(self.save_employee)
        form_layout.addRow(self.save_btn)

        self.form_widget.setVisible(False)
        layout.addWidget(self.form_widget)

    def _setup_camera_timer(self) -> None:
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(30)

    def update_frame(self) -> None:
        frame = self.recognizer.capture_frame()
        if frame is None:
            return
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        height, width, _ = rgb_frame.shape
        bytes_per_line = 3 * width
        q_img = QtGui.QImage(
            rgb_frame.data.tobytes(),
            width,
            height,
            bytes_per_line,
            QtGui.QImage.Format.Format_RGB888,
        )
        pixmap = QtGui.QPixmap.fromImage(q_img)
        self.video_label.setPixmap(
            pixmap.scaled(
                self.video_label.size(), QtCore.Qt.AspectRatioMode.KeepAspectRatio
            )
        )
        self.current_frame = frame

        if self.captured_encoding is not None:
            return

        self.scan_counter += 1
        if self.scan_counter % 10 != 0:
            return

        face_encoding = self.recognizer.encode_face(frame)
        if face_encoding is None:
            self.status_label.setText("状态: 扫描中...")
            return

        known_encodings = self.db.list_face_encodings()
        matched_employee_id = self.recognizer.match_face(face_encoding, known_encodings)
        if matched_employee_id is not None:
            self.status_label.setText("状态: 已存在该人脸，请重新采集")
            return

        self.captured_frame = frame
        self.captured_encoding = face_encoding
        self.status_label.setText("状态: 已捕获人脸，请点击下一步")
        self.next_btn.setEnabled(True)
        self.timer.stop()

    def resume_scan(self) -> None:
        self.captured_frame = None
        self.captured_encoding = None
        self.scan_counter = 0
        self.next_btn.setEnabled(False)
        self.status_label.setText("状态: 扫描中...")
        if not self.timer.isActive():
            self.timer.start(30)

    def show_form(self) -> None:
        if self.captured_encoding is None:
            self.status_label.setText("状态: 请先采集人脸")
            return
        self.form_widget.setVisible(True)

    def save_employee(self) -> None:
        employee_id = self.employee_id_input.text().strip()
        name = self.name_input.text().strip()
        department = self.department_input.text().strip()
        email = self.email_input.text().strip()
        phone = self.phone_input.text().strip()

        if not employee_id:
            self.status_label.setText("状态: 员工编号不能为空")
            return

        existing_employee = self.db.get_employee_by_employee_id(employee_id)
        if existing_employee is None:
            if not name:
                self.status_label.setText("状态: 新员工需要填写姓名")
                return
            employee_db_id = self.db.create_employee(
                employee_id, name, department, email, phone
            )
        else:
            employee_db_id = existing_employee["id"]
            name = existing_employee["name"]

        if self.captured_frame is None or self.captured_encoding is None:
            self.status_label.setText("状态: 未捕获人脸")
            return

        FACES_DIR.mkdir(parents=True, exist_ok=True)
        image_path = (
            FACES_DIR / f"{employee_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.jpg"
        )
        cv2.imwrite(str(image_path), self.captured_frame)
        self.db.add_face_encoding(
            employee_db_id, str(image_path), self.captured_encoding
        )

        self.status_label.setText(f"状态: 已为 {name} 注册人脸")
        self.accept()


class EmployeeManagementDialog(QtWidgets.QDialog):
    def __init__(self, db: DatabaseManager, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("员工管理")
        self.resize(800, 500)

        self.db = db

        self._setup_ui()
        self._load_employees()

    def _setup_ui(self) -> None:
        layout = QtWidgets.QVBoxLayout(self)

        self.table = QtWidgets.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["员工编号", "姓名", "部门", "邮箱", "电话", "人脸数"]
        )
        self.table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setEditTriggers(
            QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setCornerButtonEnabled(False)
        header = self.table.horizontalHeader()
        if header is not None:
            header.setStretchLastSection(True)
        layout.addWidget(self.table)

        form_layout = QtWidgets.QFormLayout()
        self.employee_id_input = QtWidgets.QLineEdit()
        self.name_input = QtWidgets.QLineEdit()
        self.department_input = QtWidgets.QLineEdit()
        self.email_input = QtWidgets.QLineEdit()
        self.phone_input = QtWidgets.QLineEdit()

        form_layout.addRow("员工编号", self.employee_id_input)
        form_layout.addRow("姓名", self.name_input)
        form_layout.addRow("部门", self.department_input)
        form_layout.addRow("邮箱", self.email_input)
        form_layout.addRow("电话", self.phone_input)
        layout.addLayout(form_layout)

        button_layout = QtWidgets.QHBoxLayout()
        self.add_btn = QtWidgets.QPushButton("新增")
        self.update_btn = QtWidgets.QPushButton("修改")
        self.delete_btn = QtWidgets.QPushButton("删除")
        self.face_btn = QtWidgets.QPushButton("人脸管理")
        self.refresh_btn = QtWidgets.QPushButton("刷新")

        self.add_btn.clicked.connect(self.add_employee)
        self.update_btn.clicked.connect(self.update_employee)
        self.delete_btn.clicked.connect(self.delete_employee)
        self.face_btn.clicked.connect(self.open_face_management)
        self.refresh_btn.clicked.connect(self._load_employees)

        button_layout.addWidget(self.add_btn)
        button_layout.addWidget(self.update_btn)
        button_layout.addWidget(self.delete_btn)
        button_layout.addWidget(self.face_btn)
        button_layout.addWidget(self.refresh_btn)
        layout.addLayout(button_layout)

        self.status_label = QtWidgets.QLabel("状态: 就绪")
        layout.addWidget(self.status_label)

        self.table.itemSelectionChanged.connect(self._fill_form_from_selection)

    def _load_employees(self) -> None:
        self.table.setRowCount(0)
        for row in self.db.list_employees_with_face_count():
            row_index = self.table.rowCount()
            self.table.insertRow(row_index)
            self.table.setItem(
                row_index, 0, QtWidgets.QTableWidgetItem(row["employee_id"])
            )
            self.table.setItem(row_index, 1, QtWidgets.QTableWidgetItem(row["name"]))
            self.table.setItem(
                row_index, 2, QtWidgets.QTableWidgetItem(row["department"] or "")
            )
            self.table.setItem(
                row_index, 3, QtWidgets.QTableWidgetItem(row["email"] or "")
            )
            self.table.setItem(
                row_index, 4, QtWidgets.QTableWidgetItem(row["phone"] or "")
            )
            self.table.setItem(
                row_index, 5, QtWidgets.QTableWidgetItem(str(row["face_count"]))
            )
            self.table.setVerticalHeaderItem(
                row_index, QtWidgets.QTableWidgetItem(str(row["id"]))
            )

        self.table.resizeColumnsToContents()
        self.status_label.setText("状态: 数据已加载")

    def _fill_form_from_selection(self) -> None:
        selected = self.table.selectedItems()
        if not selected:
            return
        row = selected[0].row()
        employee_id_item = self.table.item(row, 0)
        name_item = self.table.item(row, 1)
        department_item = self.table.item(row, 2)
        email_item = self.table.item(row, 3)
        phone_item = self.table.item(row, 4)
        if employee_id_item is None or name_item is None:
            return
        self.employee_id_input.setText(employee_id_item.text())
        self.name_input.setText(name_item.text())
        self.department_input.setText(
            department_item.text() if department_item is not None else ""
        )
        self.email_input.setText(email_item.text() if email_item is not None else "")
        self.phone_input.setText(phone_item.text() if phone_item is not None else "")

    def _get_selected_employee_db_id(self) -> int | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        header_item = self.table.verticalHeaderItem(row)
        if header_item is None:
            return None
        try:
            return int(header_item.text())
        except ValueError:
            return None

    def add_employee(self) -> None:
        employee_id = self.employee_id_input.text().strip()
        name = self.name_input.text().strip()
        department = self.department_input.text().strip()
        email = self.email_input.text().strip()
        phone = self.phone_input.text().strip()

        if not employee_id or not name:
            self.status_label.setText("状态: 员工编号和姓名不能为空")
            return

        existing = self.db.get_employee_by_employee_id(employee_id)
        if existing is not None:
            self.status_label.setText("状态: 员工编号已存在，不能重复新增")
            return

        self.db.create_employee(employee_id, name, department, email, phone)
        self.status_label.setText("状态: 新增成功")
        self._load_employees()

    def update_employee(self) -> None:
        employee_db_id = self._get_selected_employee_db_id()
        if employee_db_id is None:
            self.status_label.setText("状态: 请先选择要修改的员工")
            return

        name = self.name_input.text().strip()
        department = self.department_input.text().strip()
        email = self.email_input.text().strip()
        phone = self.phone_input.text().strip()

        if not name:
            self.status_label.setText("状态: 姓名不能为空")
            return

        self.db.update_employee(employee_db_id, name, department, email, phone)
        self.status_label.setText("状态: 修改成功")
        self._load_employees()

    def delete_employee(self) -> None:
        employee_db_id = self._get_selected_employee_db_id()
        if employee_db_id is None:
            self.status_label.setText("状态: 请先选择要删除的员工")
            return

        confirm = QtWidgets.QMessageBox.question(
            self,
            "确认删除",
            "删除员工会同时删除人脸与打卡记录，是否继续？",
            QtWidgets.QMessageBox.StandardButton.Yes
            | QtWidgets.QMessageBox.StandardButton.No,
        )
        if confirm != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        self.db.delete_employee(employee_db_id)
        self.status_label.setText("状态: 删除成功")
        self._load_employees()

    def open_face_management(self) -> None:
        employee_db_id = self._get_selected_employee_db_id()
        if employee_db_id is None:
            self.status_label.setText("状态: 请先选择员工")
            return
        dialog = FaceManagementDialog(self.db, employee_db_id, self)
        dialog.exec()
        self._load_employees()


class FaceManagementDialog(QtWidgets.QDialog):
    def __init__(self, db: DatabaseManager, employee_id: int, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("人脸管理")
        self.resize(700, 400)

        self.db = db
        self.employee_id = employee_id

        self._setup_ui()
        self._load_faces()

    def _setup_ui(self) -> None:
        layout = QtWidgets.QVBoxLayout(self)
        self.table = QtWidgets.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["编号", "图片路径", "采集时间"])
        self.table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setEditTriggers(
            QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setCornerButtonEnabled(False)
        header = self.table.horizontalHeader()
        if header is not None:
            header.setStretchLastSection(True)
        layout.addWidget(self.table)

        button_layout = QtWidgets.QHBoxLayout()
        self.delete_btn = QtWidgets.QPushButton("删除人脸")
        self.refresh_btn = QtWidgets.QPushButton("刷新")
        self.delete_btn.clicked.connect(self.delete_face)
        self.refresh_btn.clicked.connect(self._load_faces)
        button_layout.addWidget(self.delete_btn)
        button_layout.addWidget(self.refresh_btn)
        layout.addLayout(button_layout)

        self.status_label = QtWidgets.QLabel("状态: 就绪")
        layout.addWidget(self.status_label)

    def _load_faces(self) -> None:
        self.table.setRowCount(0)
        for row in self.db.list_face_records_by_employee(self.employee_id):
            row_index = self.table.rowCount()
            self.table.insertRow(row_index)
            self.table.setItem(row_index, 0, QtWidgets.QTableWidgetItem(str(row["id"])))
            self.table.setItem(
                row_index, 1, QtWidgets.QTableWidgetItem(row["face_image_path"])
            )
            self.table.setItem(
                row_index, 2, QtWidgets.QTableWidgetItem(row["encoding_timestamp"])
            )
        self.table.resizeColumnsToContents()
        self.status_label.setText("状态: 人脸数据已加载")

    def _get_selected_face_id(self) -> int | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if item is None:
            return None
        try:
            return int(item.text())
        except ValueError:
            return None

    def delete_face(self) -> None:
        face_id = self._get_selected_face_id()
        if face_id is None:
            self.status_label.setText("状态: 请先选择人脸")
            return
        confirm = QtWidgets.QMessageBox.question(
            self,
            "确认删除",
            "确定删除该人脸记录吗？",
            QtWidgets.QMessageBox.StandardButton.Yes
            | QtWidgets.QMessageBox.StandardButton.No,
        )
        if confirm != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.db.delete_face_encoding(face_id)
        self.status_label.setText("状态: 删除成功")
        self._load_faces()


class AttendanceDialog(QtWidgets.QDialog):
    def __init__(self, db: DatabaseManager, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("打卡记录")
        self.resize(900, 500)

        self.db = db

        self._setup_ui()
        self._load_records()

    def _setup_ui(self) -> None:
        layout = QtWidgets.QVBoxLayout(self)
        self.table = QtWidgets.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["员工编号", "姓名", "日期", "上班时间", "下班时间", "状态"]
        )
        self.table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setEditTriggers(
            QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
        )
        header = self.table.horizontalHeader()
        if header is not None:
            header.setStretchLastSection(True)
        layout.addWidget(self.table)

        button_layout = QtWidgets.QHBoxLayout()
        self.export_btn = QtWidgets.QPushButton("导出表格")
        self.refresh_btn = QtWidgets.QPushButton("刷新")
        self.export_btn.clicked.connect(self.export_csv)
        self.refresh_btn.clicked.connect(self._load_records)
        button_layout.addWidget(self.export_btn)
        button_layout.addWidget(self.refresh_btn)
        layout.addLayout(button_layout)

        self.status_label = QtWidgets.QLabel("状态: 就绪")
        layout.addWidget(self.status_label)

    def _status_text(self, status: str) -> str:
        mapping = {
            "pending": "未完成",
            "checked_in": "已上班",
            "completed": "已完成",
        }
        return mapping.get(status, status)

    def _load_records(self) -> None:
        self.table.setRowCount(0)
        for row in self.db.list_attendance_records():
            row_index = self.table.rowCount()
            self.table.insertRow(row_index)
            self.table.setItem(
                row_index, 0, QtWidgets.QTableWidgetItem(row["employee_code"])
            )
            self.table.setItem(
                row_index, 1, QtWidgets.QTableWidgetItem(row["employee_name"])
            )
            self.table.setItem(
                row_index, 2, QtWidgets.QTableWidgetItem(row["attendance_date"])
            )
            self.table.setItem(
                row_index,
                3,
                QtWidgets.QTableWidgetItem(row["check_in_time"] or ""),
            )
            self.table.setItem(
                row_index,
                4,
                QtWidgets.QTableWidgetItem(row["check_out_time"] or ""),
            )
            self.table.setItem(
                row_index,
                5,
                QtWidgets.QTableWidgetItem(self._status_text(row["status"])),
            )
        self.table.resizeColumnsToContents()
        self.status_label.setText("状态: 打卡记录已加载")

    def export_csv(self) -> None:
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "导出打卡记录", "attendance.csv", "CSV 文件 (*.csv)"
        )
        if not path:
            return
        records = self.db.list_attendance_records()
        try:
            import csv

            with open(path, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow(
                    ["员工编号", "姓名", "日期", "上班时间", "下班时间", "状态"]
                )
                for row in records:
                    writer.writerow(
                        [
                            row["employee_code"],
                            row["employee_name"],
                            row["attendance_date"],
                            row["check_in_time"] or "",
                            row["check_out_time"] or "",
                            self._status_text(row["status"]),
                        ]
                    )
            self.status_label.setText("状态: 导出成功")
        except OSError:
            self.status_label.setText("状态: 导出失败")
