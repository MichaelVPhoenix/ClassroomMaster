from Student import Student


def test_full_name():
    assert Student("Ada", "Lovelace").get_full_name() == "Ada Lovelace"
    assert Student("Ada", "Lovelace", "Addie").get_full_name() == "Ada Lovelace (Addie)"
    assert Student("Ada", "Lovelace", "  ").get_full_name() == "Ada Lovelace"
    assert Student("", "Lovelace").get_full_name() == "Lovelace" and Student("Ada").get_seat_name() == "Ada"
    assert Student("", "", "Addie").get_full_name() == Student("", "", "Addie").get_seat_name() == "Addie"


def test_missing_id_is_generated():
    assert Student("Ada", "Lovelace").student_id.startswith("Ada_Lovelace_")
    assert Student("Ada", "Lovelace", student_id="").student_id
    assert Student("Ada", "Lovelace").student_id != Student("Ada", "Lovelace").student_id


def test_dict_round_trip():
    data = {"student_id": "7", "name": "Zoë", "surname": "Ng", "preferred_name": "Z", "photo_path": "p.jpg"}
    assert Student.from_dict(data).to_dict() == data
