from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
FACES_DIR = DATA_DIR / "faces"
DB_PATH = DATA_DIR / "database.db"

FACE_DISTANCE_THRESHOLD = 0.45
CAMERA_INDEX = 0
