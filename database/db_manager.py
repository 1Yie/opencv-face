import sqlite3
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

from config.settings import DB_PATH


class DatabaseManager:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self._ensure_parent_dir()
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row

    def _ensure_parent_dir(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def close(self) -> None:
        self.connection.close()

    def initialize_schema(self, schema_path: Path) -> None:
        with open(schema_path, "r", encoding="utf-8") as file:
            sql_script = file.read()
        self.connection.executescript(sql_script)
        self.connection.commit()

    def create_employee(
        self, employee_id: str, name: str, department: str, email: str, phone: str
    ) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO employees (employee_id, name, department, email, phone)
            VALUES (?, ?, ?, ?, ?)
            """,
            (employee_id, name, department, email, phone),
        )
        self.connection.commit()
        lastrowid = cursor.lastrowid
        if lastrowid is None:
            raise RuntimeError("Failed to create employee")
        return int(lastrowid)

    def list_employees(self) -> List[sqlite3.Row]:
        cursor = self.connection.execute("SELECT * FROM employees ORDER BY id DESC")
        return cursor.fetchall()

    def list_employees_with_face_count(self) -> List[sqlite3.Row]:
        cursor = self.connection.execute(
            """
            SELECT employees.*, COUNT(face_encodings.id) AS face_count
            FROM employees
            LEFT JOIN face_encodings ON employees.id = face_encodings.employee_id
            GROUP BY employees.id
            ORDER BY employees.id DESC
            """
        )
        return cursor.fetchall()

    def get_employee_by_id(self, employee_id: int) -> Optional[sqlite3.Row]:
        cursor = self.connection.execute(
            "SELECT * FROM employees WHERE id = ?", (employee_id,)
        )
        return cursor.fetchone()

    def get_employee_by_employee_id(self, employee_id: str) -> Optional[sqlite3.Row]:
        cursor = self.connection.execute(
            "SELECT * FROM employees WHERE employee_id = ?", (employee_id,)
        )
        return cursor.fetchone()

    def update_employee(
        self, employee_id: int, name: str, department: str, email: str, phone: str
    ) -> None:
        self.connection.execute(
            """
            UPDATE employees
            SET name = ?, department = ?, email = ?, phone = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (name, department, email, phone, employee_id),
        )
        self.connection.commit()

    def delete_employee(self, employee_id: int) -> None:
        self.connection.execute(
            "DELETE FROM face_encodings WHERE employee_id = ?", (employee_id,)
        )
        self.connection.execute(
            "DELETE FROM attendance_records WHERE employee_id = ?", (employee_id,)
        )
        self.connection.execute("DELETE FROM employees WHERE id = ?", (employee_id,))
        self.connection.commit()

    def add_face_encoding(
        self, employee_id: int, face_image_path: str, face_encoding: np.ndarray
    ) -> None:
        encoding_blob = face_encoding.tobytes()
        self.connection.execute(
            """
            INSERT INTO face_encodings (employee_id, face_image_path, face_encoding)
            VALUES (?, ?, ?)
            """,
            (employee_id, face_image_path, encoding_blob),
        )
        self.connection.commit()

    def list_face_encodings(self) -> List[Tuple[int, np.ndarray]]:
        cursor = self.connection.execute(
            "SELECT employee_id, face_encoding FROM face_encodings"
        )
        results = []
        for row in cursor.fetchall():
            encoding_array = np.frombuffer(row["face_encoding"], dtype=np.float64)
            results.append((row["employee_id"], encoding_array))
        return results

    def list_face_records_by_employee(self, employee_id: int) -> List[sqlite3.Row]:
        cursor = self.connection.execute(
            """
            SELECT id, face_image_path, encoding_timestamp
            FROM face_encodings
            WHERE employee_id = ?
            ORDER BY id DESC
            """,
            (employee_id,),
        )
        return cursor.fetchall()

    def delete_face_encoding(self, face_id: int) -> None:
        self.connection.execute("DELETE FROM face_encodings WHERE id = ?", (face_id,))
        self.connection.commit()

    def create_or_update_attendance(
        self, employee_id: int, check_in_time: str, check_out_time: Optional[str]
    ) -> None:
        cursor = self.connection.execute(
            """
            SELECT * FROM attendance_records
            WHERE employee_id = ? AND attendance_date = date('now')
            """,
            (employee_id,),
        )
        record = cursor.fetchone()

        if record is None:
            self.connection.execute(
                """
                INSERT INTO attendance_records (employee_id, check_in_time, check_out_time, attendance_date, status)
                VALUES (?, ?, ?, date('now'), ?)
                """,
                (
                    employee_id,
                    check_in_time,
                    check_out_time,
                    "checked_in" if check_out_time is None else "completed",
                ),
            )
        else:
            new_status = "completed" if check_out_time else record["status"]
            self.connection.execute(
                """
                UPDATE attendance_records
                SET check_out_time = ?, status = ?
                WHERE id = ?
                """,
                (check_out_time, new_status, record["id"]),
            )
        self.connection.commit()

    def get_today_attendance(self, employee_id: int) -> Optional[sqlite3.Row]:
        cursor = self.connection.execute(
            """
            SELECT * FROM attendance_records
            WHERE employee_id = ? AND attendance_date = date('now')
            """,
            (employee_id,),
        )
        return cursor.fetchone()

    def list_attendance_records(self) -> List[sqlite3.Row]:
        cursor = self.connection.execute(
            """
            SELECT attendance_records.id,
                   employees.employee_id AS employee_code,
                   employees.name AS employee_name,
                   attendance_records.attendance_date,
                   attendance_records.check_in_time,
                   attendance_records.check_out_time,
                   attendance_records.status
            FROM attendance_records
            JOIN employees ON attendance_records.employee_id = employees.id
            ORDER BY attendance_records.attendance_date DESC, attendance_records.id DESC
            """
        )
        return cursor.fetchall()
