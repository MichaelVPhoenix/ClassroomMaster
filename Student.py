from datetime import datetime


class Student:
    def __init__(self, name="", surname="", preferred_name="", photo_path="", student_id=None):
        self.name = name
        self.surname = surname
        self.preferred_name = preferred_name
        self.photo_path = photo_path
        self.student_id = student_id or f"{name}_{surname}_{datetime.now().timestamp()}"

    def get_full_name(self):
        return f"{self.name} {self.surname}" + (f" ({self.preferred_name})" if self.preferred_name.strip() else "")

    def to_dict(self):
        return {
            'student_id': self.student_id,
            'name': self.name,
            'surname': self.surname,
            'preferred_name': self.preferred_name,
            'photo_path': self.photo_path
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            name=data.get('name', ''),
            surname=data.get('surname', ''),
            preferred_name=data.get('preferred_name', ''),
            photo_path=data.get('photo_path', ''),
            student_id=data.get('student_id')
        )
