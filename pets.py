from .connection import execute, query, query_one


def for_owner(owner_id):
    return query("SELECT * FROM pets WHERE owner_id = %s AND NOT is_archived ORDER BY id", (owner_id,))


def get_owned(pet_id, owner_id):
    return query_one("SELECT * FROM pets WHERE id = %s AND owner_id = %s AND NOT is_archived",
                     (pet_id, owner_id))


def create(owner_id, data):
    return query_one(
        "INSERT INTO pets (owner_id, name, species, breed, age_years, sex) "
        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
        (owner_id, data["name"], data["species"], data["breed"], data["age_years"], data["sex"]))["id"]


def update(pet_id, owner_id, data):
    execute("UPDATE pets SET name = %s, species = %s, breed = %s, age_years = %s, sex = %s "
            "WHERE id = %s AND owner_id = %s",
            (data["name"], data["species"], data["breed"], data["age_years"], data["sex"],
             pet_id, owner_id))


def remove(pet_id):
    """Питомца с историей приёмов архивируем, чтобы не потерять медицинские записи."""
    if query_one("SELECT 1 AS x FROM appointments WHERE pet_id = %s LIMIT 1", (pet_id,)):
        execute("UPDATE pets SET is_archived = TRUE WHERE id = %s", (pet_id,))
    else:
        execute("DELETE FROM pets WHERE id = %s", (pet_id,))


def get_for_doctor(pet_id, doctor_id):
    """Врач видит питомца, только если у него есть действующий или прошедший приём с ним."""
    return query_one(
        "SELECT p.*, u.full_name AS owner_name, u.phone AS owner_phone, u.email AS owner_email "
        "FROM pets p JOIN users u ON u.id = p.owner_id "
        "WHERE p.id = %s AND EXISTS (SELECT 1 FROM appointments a WHERE a.pet_id = p.id "
        "AND a.doctor_id = %s AND a.status NOT IN ('cancelled', 'rejected'))",
        (pet_id, doctor_id))


def patients_of(doctor_id, text=""):
    sql = ("SELECT p.*, u.full_name AS owner_name, u.phone AS owner_phone, u.email AS owner_email "
           "FROM pets p JOIN users u ON u.id = p.owner_id "
           "WHERE EXISTS (SELECT 1 FROM appointments a WHERE a.pet_id = p.id "
           "AND a.doctor_id = %s AND a.status NOT IN ('cancelled', 'rejected'))")
    params = [doctor_id]
    if text:
        sql += " AND (p.name ILIKE %s OR u.full_name ILIKE %s)"
        params += [f"%{text}%"] * 2
    return query(sql + " ORDER BY u.full_name, p.name", params)
