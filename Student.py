import uuid


class Student:
    def __init__(self, name="", surname="", preferred_name="", photo_path="", student_id=None):
        self.name = name
        self.surname = surname
        self.preferred_name = preferred_name
        self.photo_path = photo_path
        self.student_id = student_id or f"{name}_{surname}_{uuid.uuid4().hex[:8]}"

    def get_full_name(self):
        return f"{self.name} {self.surname}" + (f" ({self.preferred_name})" if self.preferred_name.strip() else "")

    def get_name_for_pdf(self):
        """The full name, without a preferred name that only repeats the first name. That leaves space for larger letters."""
        if self.preferred_name.strip().casefold() == self.name.strip().casefold():
            return f"{self.name} {self.surname}"
        return self.get_full_name()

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
