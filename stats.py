from .connection import query, query_one


def overview(today, tomorrow):
    return query_one("""
        SELECT
          (SELECT count(*) FROM users WHERE role = 'client') AS clients,
          (SELECT count(*) FROM pets WHERE NOT is_archived) AS pets,
          (SELECT count(*) FROM doctors d JOIN users u ON u.id = d.user_id WHERE u.is_active) AS doctors,
          (SELECT count(*) FROM appointments) AS total,
          (SELECT count(*) FROM appointments WHERE status = 'pending') AS pending,
          (SELECT count(*) FROM appointments WHERE status = 'completed') AS completed,
          (SELECT count(*) FROM appointments WHERE starts_at >= %s AND starts_at < %s
             AND status IN ('pending','confirmed','completed')) AS today,
          (SELECT COALESCE(sum(price), 0) FROM appointments WHERE status = 'completed') AS revenue,
          (SELECT count(*) FROM messages WHERE NOT is_read) AS unread
    """, (today, tomorrow))


def by_status():
    return query("SELECT status, count(*) AS total FROM appointments GROUP BY status ORDER BY total DESC")


def by_day(date_from, date_to):
    return query("""
        SELECT starts_at::date AS day, count(*) AS total,
               count(*) FILTER (WHERE status = 'completed') AS completed
        FROM appointments WHERE starts_at >= %s AND starts_at < %s
          AND status NOT IN ('cancelled','rejected')
        GROUP BY 1 ORDER BY 1""", (date_from, date_to))


def by_doctor():
    return query("""
        SELECT u.full_name AS label, count(a.id) AS total,
               count(a.id) FILTER (WHERE a.status = 'completed') AS completed,
               COALESCE(sum(a.price) FILTER (WHERE a.status = 'completed'), 0) AS revenue
        FROM doctors d JOIN users u ON u.id = d.user_id
        LEFT JOIN appointments a ON a.doctor_id = d.id
        GROUP BY d.id, u.full_name ORDER BY total DESC, u.full_name""")


def popular_services():
    return query("""
        SELECT s.name AS label, count(a.id) AS total
        FROM services s JOIN appointments a ON a.service_id = s.id
        WHERE a.status NOT IN ('cancelled','rejected')
        GROUP BY s.id, s.name ORDER BY total DESC, s.name LIMIT 6""")
