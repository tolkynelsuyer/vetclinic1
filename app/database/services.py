from .connection import execute, query, query_one


def all_services(active_only=True):
    where = "WHERE is_active" if active_only else ""
    return query(f"SELECT * FROM services {where} ORDER BY category, price, name")


def get(service_id):
    return query_one("SELECT * FROM services WHERE id = %s", (service_id,))


FIELDS = ("name", "category", "description", "price", "duration_min", "icon")


def create(data):
    return query_one(
        "INSERT INTO services (name, category, description, price, duration_min, icon) "
        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id", [data[f] for f in FIELDS])["id"]


def update(service_id, data):
    execute("UPDATE services SET name = %s, category = %s, description = %s, price = %s, "
            "duration_min = %s, icon = %s WHERE id = %s", [data[f] for f in FIELDS] + [service_id])


def set_active(service_id, active):
    execute("UPDATE services SET is_active = %s WHERE id = %s", (active, service_id))


def delete_or_hide(service_id):
    """Возвращает True, если услуга удалена, и False, если только скрыта (есть приёмы)."""
    if query_one("SELECT 1 AS x FROM appointments WHERE service_id = %s LIMIT 1", (service_id,)):
        set_active(service_id, False)
        return False
    execute("DELETE FROM services WHERE id = %s", (service_id,))
    return True
