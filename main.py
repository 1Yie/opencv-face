import sys
from pathlib import Path

from PyQt6 import QtWidgets

from database.db_manager import DatabaseManager
from ui.main_window import MainWindow


def main() -> None:
    db = DatabaseManager()
    schema_path = Path(__file__).resolve().parent / "database" / "schema.sql"
    db.initialize_schema(schema_path)
    db.close()

    app = QtWidgets.QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
