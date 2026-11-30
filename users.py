from .connection import execute, query, query_one


def get_by_id(user_id):
    return query_one("SELECT * FROM users WHERE id = %s", (user_id,))


def get_by_email(email):
    return query_one("SELECT * FROM users WHERE lower(email) = lower(%s)", (email,))


def create(email, password_hash, full_name, phone, role):
    return query_one(
        "INSERT INTO users (email, password_hash, full_name, phone, role) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (email.lower(), password_hash, full_name, phone, role))["id"]


def update_profile(user_id, email, full_name, phone):
    execute("UPDATE users SET email = %s, full_name = %s, phone = %s WHERE id = %s",
            (email.lower(), full_name, phone, user_id))


def set_password(user_id, password_hash):
    execute("UPDATE users SET password_hash = %s WHERE id = %s", (password_hash, user_id))


def set_active(user_id, active):
    execute("UPDATE users SET is_active = %s WHERE id = %s", (active, user_id))


def delete(user_id):
    execute("DELETE FROM users WHERE id = %s", (user_id,))


def search(role="", text=""):
    sql = ("SELECT u.*, "
           "(SELECT count(*) FROM pets p WHERE p.owner_id = u.id AND NOT p.is_archived) AS pets_count, "
           "(SELECT count(*) FROM appointments a WHERE a.client_id = u.id) AS appointments_count "
           "FROM users u WHERE TRUE")
    params = []
    if role:
        sql += " AND u.role = %s"
        params.append(role)
    if text:
        sql += " AND (u.full_name ILIKE %s OR u.email ILIKE %s OR u.phone ILIKE %s)"
        params += [f"%{text}%"] * 3
    return query(sql + " ORDER BY u.created_at DESC, u.id DESC", params)
