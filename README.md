# OpenCV 人脸识别考勤系统

基于 OpenCV 与 `face_recognition` 库实现的本地人脸识别考勤桌面应用，使用 PyQt6 作为图形界面，SQLite 作为嵌入式数据库。

适合用于小型团队 / 实验室 / 自助考勤 Demo 等本地场景，无需联网即可运行。

---

## 功能特性

- 人脸采集与注册
  - 通过摄像头实时采集人脸
  - 自动检查是否为已存在人脸，避免重复注册
  - 人脸特征向量持久化存储，支持多张人脸图片
- 员工信息管理
  - 员工基本信息维护（编号、姓名、部门、邮箱、电话）
  - 员工列表展示与搜索（按表格行选择）
  - 支持新增 / 修改 / 删除员工
  - 支持查看并管理员工的人脸记录
- 人脸识别考勤
  - 实时摄像头画面显示
  - 自动识别当前摄像头中的人脸并显示“当前人脸”
  - 一键打卡上班 / 打卡下班
  - 自动根据当天是否已打卡进行逻辑判断，防止重复打卡
- 打卡记录管理
  - 查看所有员工的历史打卡记录
  - 支持导出为 CSV 文件
  - 显示当天状态（未完成 / 已上班 / 已完成）
- 本地化设计
  - 全界面中文
  - 使用本地 SQLite 数据库，无需额外服务

---

## 目录结构

```text
opencv-face-system/
├─ main.py                  # 程序入口，初始化数据库并启动主界面
├─ pyproject.toml           # 项目与依赖配置
├─ uv.lock                  # uv 依赖锁定文件（如使用 uv 管理）
├─ config/
│  ├─ __init__.py
│  └─ settings.py           # 通用配置：路径、摄像头索引、阈值等
├─ data/
│  ├─ database.db           # SQLite 数据库文件（运行后生成）
│  └─ faces/                # 人脸图片存储目录（运行后生成）
├─ database/
│  ├─ __init__.py
│  ├─ db_manager.py         # 数据库访问封装（员工、人脸、考勤）
│  └─ schema.sql            # 数据库初始化建表脚本
├─ face_engine/
│  ├─ __init__.py
│  └─ recognizer.py         # 摄像头采集、人脸编码与匹配
├─ models/
│  ├─ __init__.py
│  └─ employee.py           # 员工数据模型（如有扩展可在此集中管理）
└─ ui/
   ├─ __init__.py
   └─ main_window.py        # PyQt6 界面与交互逻辑
```

> 提示：`data/database.db` 与 `data/faces/` 目录会在程序运行后自动创建，无需手工建立。

---

## 运行环境

- 操作系统：
  - Windows / macOS / Linux（需支持 OpenCV 打开摄像头）
- Python：`>= 3.8`
- 依赖：见 `pyproject.toml`
  - `opencv-python>=4.8.0`
  - `face-recognition>=1.3.0`
  - `face-recognition-models`
  - `PyQt6>=6.0.0`
  - `numpy>=1.24.0`
  - `Pillow>=10.0.0`

> 注意：`face_recognition` 库内部依赖 dlib，在 Windows / macOS 上编译较慢，建议优先尝试官方已编译 wheel 或使用支持 CUDA 的环境。

---

## 安装与启动

### 1. 克隆仓库

```bash
git clone <your-repo-url> opencv-face-system
cd opencv-face-system
```

### 2. 创建虚拟环境

可以任选其一方式：

#### 方式 A：使用 `uv`（推荐）

如果已安装 [uv](https://github.com/astral-sh/uv)：

```bash
uv venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
uv pip install -r <(uv pip compile pyproject.toml -q)
```

或直接：

```bash
uv sync
source .venv/bin/activate
```

#### 方式 B：使用 `venv + pip`

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -U pip
pip install -e .
```

> 如果不希望以可编辑模式安装，也可以直接执行：
>
> ```bash
> pip install -r requirements.txt
> ```
>
> 并根据 `pyproject.toml` 手动列出依赖创建 `requirements.txt`。

### 3. 初始化数据库并启动程序

直接运行入口脚本：

```bash
python main.py
```

第一次运行时会自动：

- 在 `data/` 目录下创建 SQLite 数据库 `database.db`
- 执行 `database/schema.sql` 建表脚本
- 打开主界面并启动摄像头

---

## 使用说明

### 主界面

主界面由以下部分组成（`ui/main_window.py`）：

- 摄像头画面：中央视频区域，实时显示当前摄像头图像
- 操作按钮：
  - `注册人脸`：打开人脸注册对话框
  - `员工管理`：打开员工信息管理对话框
  - `打卡记录`：查看与导出历史考勤记录
  - `打卡上班`：以当前识别的人脸进行上班打卡
  - `打卡下班`：以当前识别的人脸进行下班打卡
- 状态栏：
  - `当前人脸`：显示当前识别到的员工姓名 / 未知 / 无
  - `状态`：显示最近一次操作结果（例如“上班打卡成功”、“未检测到人脸”等）

程序启动后会：

1. 初始化数据库连接
2. 创建 `FaceRecognizer` 实例，并打开摄像头
3. 启动定时器（默认每 30ms 更新一帧）
4. 每隔一定帧（默认 15 帧）进行一次人脸识别，识别结果显示在“当前人脸”标签中

### 注册人脸

入口：主界面按钮 `注册人脸`，对应 `RegisterDialog`（`ui/main_window.py`）。

操作流程：

1. 打开对话框后，系统会持续从摄像头画面中尝试采集人脸
2. 采集中：
   - 如果未检测到人脸，状态提示为“扫描中...”
   - 如果检测到人脸：
     - 若该人脸与数据库中已有记录匹配，提示“已存在该人脸，请重新采集”
     - 若为新的人脸，停止摄像头采集，提示“已捕获人脸，请点击下一步”
3. 点击 `下一步`：
   - 显示员工信息表单：员工编号、姓名、部门、邮箱、电话
   - 若填写的员工编号不存在，则将创建新员工；否则绑定到已存在员工
4. 点击 `保存`：
   - 将当前捕获的人脸图像保存到 `data/faces/` 目录
   - 计算的人脸编码以 BLOB 形式保存到 `face_encodings` 表
   - 状态提示“已为 X 注册人脸”，并关闭对话框

常见约束：

- 新员工必须填写姓名
- 员工编号不能为空，且同一编号不可重复新增

### 员工管理

入口：主界面按钮 `员工管理`，对应 `EmployeeManagementDialog`。

主要功能：

- 列表展示所有员工及其绑定的人脸数量
- 支持：
  - `新增`：添加新员工信息
  - `修改`：更新当前选中员工的信息
  - `删除`：删除员工及其所有人脸与考勤记录（操作前有确认弹窗）
  - `人脸管理`：打开指定员工的人脸列表
  - `刷新`：重新从数据库加载列表数据

### 人脸管理

入口：在“员工管理”中选择员工后点击 `人脸管理`，对应 `FaceManagementDialog`。

主要功能：

- 查看该员工下所有人脸记录（编号、图片路径、采集时间）
- 支持删除单条人脸记录（删除前有确认弹窗）

### 打卡记录

入口：主界面按钮 `打卡记录`，对应 `AttendanceDialog`。

主要功能：

- 列表查看所有员工的考勤记录：
  - 员工编号
  - 姓名
  - 日期
  - 上班时间
  - 下班时间
  - 状态（未完成 / 已上班 / 已完成）
- `导出表格`：将当前查询结果导出为 CSV 文件，默认文件名 `attendance.csv`
- `刷新`：重新从数据库加载考勤数据

### 打卡逻辑说明

打卡入口为主界面 `打卡上班`、`打卡下班` 按钮，底层实现为 `_process_attendance` 方法：

1. 从摄像头获取当前帧，并进行人脸检测与编码
2. 将编码与数据库中所有已保存的人脸编码进行比对
3. 若匹配成功，获取对应员工的当天考勤记录：
   - 上班打卡：
     - 若当天已有 `check_in_time`，提示“今日已打卡上班”
     - 否则插入新的考勤记录（状态为 `checked_in`）
   - 下班打卡：
     - 若当天没有上班打卡记录，提示“未找到上班打卡记录”
     - 若已有下班时间，提示“今日已打卡下班”
     - 否则更新当前记录的 `check_out_time`，并将状态置为 `completed`

---

## 配置说明

配置文件位于 `config/settings.py`：

```python
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
FACES_DIR = DATA_DIR / "faces"
DB_PATH = DATA_DIR / "database.db"

FACE_DISTANCE_THRESHOLD = 0.45
CAMERA_INDEX = 0
```

- `DATA_DIR`：数据目录，默认 `项目根目录/data`
- `FACES_DIR`：人脸图片保存目录
- `DB_PATH`：SQLite 数据库路径
- `FACE_DISTANCE_THRESHOLD`：人脸匹配阈值，数值越小越严格
- `CAMERA_INDEX`：摄像头索引，通常内置摄像头为 `0`，如果打不开可以尝试改为 `1`、`2` 等

如需修改，可直接编辑该文件后重新运行程序。

---

## 技术实现概览

- 图像采集与显示
  - 使用 `cv2.VideoCapture` 打开摄像头
  - 通过 `QTimer` 周期性读取帧
  - 使用 `cv2.cvtColor` 将 BGR 转换为 RGB，再封装为 `QImage` / `QPixmap` 显示到 `QLabel`
- 人脸检测与编码
  - 使用 `face_recognition.face_locations` 检测图像中的人脸框
  - 使用 `face_recognition.face_encodings` 生成 128 维人脸特征向量
- 人脸匹配
  - 从数据库中读取所有人脸编码（BLOB -> `np.ndarray`）
  - 使用 `face_recognition.face_distance` 计算距离
  - 选择最小距离并与阈值 `FACE_DISTANCE_THRESHOLD` 比较
- 数据持久化
  - 使用 SQLite（`sqlite3` 标准库）
  - 人脸编码以二进制形式存储，读取时通过 `np.frombuffer` 还原为数组
  - 所有 CRUD 操作封装在 `DatabaseManager` 中
- 界面与交互
  - 使用 PyQt6 实现多对话框：主窗口 + 人脸注册 + 员工管理 + 人脸管理 + 考勤记录
  - 通过信号槽连接按钮与对应的业务逻辑

---

## 常见问题

### 1. 无法打开摄像头 / 画面空白

- 确认：
  - 设备已连接，且未被其他程序占用
  - 修改 `config/settings.py` 中的 `CAMERA_INDEX` 尝试其他索引（如 1、2）
- 在代码中可以临时打印 `self.camera.isOpened()` 辅助排查

### 2. 安装 `face_recognition` 失败

- 原因通常为 dlib 编译失败，可尝试：
  - 使用 Python 3.8–3.10 等 dlib 支持较好的版本
  - 搜索并安装适配当前系统的预编译 wheel
  - 在 Linux 上安装编译依赖（`cmake`、`build-essential` 等）

### 3. 识别不准确 / 误识别

- 可适当调整 `FACE_DISTANCE_THRESHOLD`：
  - 减小（如 0.40）可以减少误识别，但可能增加未识别
  - 增大（如 0.5）可以提高识别率，但误识别风险变大
- 建议为每个员工采集多张表情 / 角度不同的照片

### 4. 修改数据库结构

- 数据库结构定义在 `database/schema.sql`
- 如需增加字段或表：
  - 修改 `schema.sql`
  - 删除旧的 `data/database.db`（会丢失原有数据，请谨慎操作）
  - 再次运行 `python main.py`，系统会重新初始化数据库

---

## 后续扩展方向

根据需要，可以在当前代码基础上扩展：

- 增加考勤统计报表（按部门 / 按天 / 按月汇总）
- 增加迟到、早退规则与自动判定
- 与门禁硬件或打卡机对接
- 将本地 SQLite 替换为 MySQL / PostgreSQL 等中心数据库
- 增加用户权限与登录系统

