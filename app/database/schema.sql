-- btree_gist нужен для запрета пересекающихся приёмов на уровне БД
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    email         VARCHAR(254) NOT NULL,
    password_hash TEXT NOT NULL,
    full_name     VARCHAR(120) NOT NULL,
    phone         VARCHAR(30) NOT NULL DEFAULT '',
    role          VARCHAR(10) NOT NULL CHECK (role IN ('client', 'doctor', 'admin')),
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS users_email_unique ON users (lower(email));

CREATE TABLE IF NOT EXISTS doctors (
    id               SERIAL PRIMARY KEY,
    user_id          INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    specialization   VARCHAR(120) NOT NULL,
    experience_years INTEGER NOT NULL DEFAULT 0 CHECK (experience_years BETWEEN 0 AND 70),
    bio              TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS services (
    id           SERIAL PRIMARY KEY,
    name         VARCHAR(120) NOT NULL UNIQUE,
    category     VARCHAR(60) NOT NULL,
    description  TEXT NOT NULL DEFAULT '',
    price        INTEGER NOT NULL CHECK (price >= 0),
    duration_min INTEGER NOT NULL CHECK (duration_min BETWEEN 10 AND 480),
    icon         VARCHAR(30) NOT NULL DEFAULT 'stethoscope',
    is_active    BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS doctor_services (
    doctor_id  INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE CASCADE,
    PRIMARY KEY (doctor_id, service_id)
);

CREATE TABLE IF NOT EXISTS pets (
    id         SERIAL PRIMARY KEY,
    owner_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name       VARCHAR(60) NOT NULL,
    species    VARCHAR(40) NOT NULL,
    breed      VARCHAR(80) NOT NULL DEFAULT '',
    age_years  NUMERIC(4,1) NOT NULL CHECK (age_years BETWEEN 0 AND 100),
    sex        VARCHAR(10) NOT NULL CHECK (sex IN ('male', 'female')),
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- weekday: 0 — понедельник ... 6 — воскресенье
CREATE TABLE IF NOT EXISTS schedules (
    doctor_id   INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    weekday     SMALLINT NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    start_time  TIME NOT NULL,
    end_time    TIME NOT NULL,
    break_start TIME,
    break_end   TIME,
    PRIMARY KEY (doctor_id, weekday),
    CHECK (start_time < end_time),
    CHECK ((break_start IS NULL AND break_end IS NULL) OR
           (break_start IS NOT NULL AND break_end IS NOT NULL AND break_start < break_end
            AND break_start >= start_time AND break_end <= end_time))
);

CREATE TABLE IF NOT EXISTS days_off (
    id        SERIAL PRIMARY KEY,
    doctor_id INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    day       DATE NOT NULL,
    reason    VARCHAR(160) NOT NULL DEFAULT '',
    UNIQUE (doctor_id, day)
);

-- Время приёмов хранится как местное время клиники
CREATE TABLE IF NOT EXISTS appointments (
    id            SERIAL PRIMARY KEY,
    client_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    pet_id        INTEGER NOT NULL REFERENCES pets(id) ON DELETE RESTRICT,
    doctor_id     INTEGER NOT NULL REFERENCES doctors(id) ON DELETE RESTRICT,
    service_id    INTEGER NOT NULL REFERENCES services(id) ON DELETE RESTRICT,
    starts_at     TIMESTAMP NOT NULL,
    ends_at       TIMESTAMP NOT NULL,
    price         INTEGER NOT NULL CHECK (price >= 0),
    status        VARCHAR(12) NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending','confirmed','completed','cancelled','rejected','no_show')),
    client_comment VARCHAR(500) NOT NULL DEFAULT '',
    status_note    VARCHAR(300) NOT NULL DEFAULT '',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_at > starts_at),
    CONSTRAINT doctor_no_overlap EXCLUDE USING gist
        (doctor_id WITH =, tsrange(starts_at, ends_at) WITH &&)
        WHERE (status IN ('pending','confirmed','completed')),
    CONSTRAINT pet_no_overlap EXCLUDE USING gist
        (pet_id WITH =, tsrange(starts_at, ends_at) WITH &&)
        WHERE (status IN ('pending','confirmed','completed'))
);
CREATE INDEX IF NOT EXISTS appointments_client_idx ON appointments (client_id, starts_at);
CREATE INDEX IF NOT EXISTS appointments_doctor_idx ON appointments (doctor_id, starts_at);

CREATE TABLE IF NOT EXISTS visit_records (
    appointment_id  INTEGER PRIMARY KEY REFERENCES appointments(id) ON DELETE CASCADE,
    diagnosis       TEXT NOT NULL,
    comments        TEXT NOT NULL DEFAULT '',
    recommendations TEXT NOT NULL DEFAULT '',
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS messages (
    id         SERIAL PRIMARY KEY,
    name       VARCHAR(120) NOT NULL,
    contact    VARCHAR(160) NOT NULL,
    body       VARCHAR(2000) NOT NULL,
    is_read    BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
