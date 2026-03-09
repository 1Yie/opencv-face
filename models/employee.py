from dataclasses import dataclass


@dataclass
class Employee:
    id: int
    employee_id: str
    name: str
    department: str
    email: str
    phone: str
