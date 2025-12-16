-- Таблица температурных зон
CREATE TABLE thermal_zones (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    x INTEGER,
    y INTEGER,
    width INTEGER,
    height INTEGER,
    warning_temp DECIMAL(5,2) DEFAULT 50.0,
    alarm_temp DECIMAL(5,2) DEFAULT 70.0,
    emissivity DECIMAL(3,2) DEFAULT 0.95,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Таблица измерений температуры
CREATE TABLE temperature_measurements (
    id SERIAL PRIMARY KEY,
    zone_id INTEGER REFERENCES thermal_zones(id),
    temperature DECIMAL(5,2),
    measurement_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) CHECK (status IN ('normal', 'warning', 'alarm'))
);

-- Таблица тревог
CREATE TABLE alarms (
    id SERIAL PRIMARY KEY,
    zone_id INTEGER REFERENCES thermal_zones(id),
    alarm_type VARCHAR(20) CHECK (alarm_type IN ('warning', 'alarm')),
    temperature DECIMAL(5,2),
    threshold DECIMAL(5,2),
    message TEXT,
    acknowledged BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    acknowledged_at TIMESTAMP
);

-- Таблица системных настроек
CREATE TABLE system_settings (
    id SERIAL PRIMARY KEY,
    key VARCHAR(50) UNIQUE,
    value TEXT,
    description TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Индексы для производительности
CREATE INDEX idx_measurements_zone_time ON temperature_measurements(zone_id, measurement_time);
CREATE INDEX idx_alarms_created ON alarms(created_at) WHERE acknowledged = FALSE;
CREATE INDEX idx_alarms_zone ON alarms(zone_id, acknowledged);

-- Вставка начальных настроек
INSERT INTO system_settings (key, value, description) VALUES
    ('warning_threshold', '50', 'Температура предупреждения (°C)'),
    ('alarm_threshold', '70', 'Температура аварии (°C)'),
    ('emissivity_default', '0.95', 'Коэффициент излучения по умолчанию'),
    ('measurement_interval', '5', 'Интервал измерений (секунды)'),
    ('alarm_duration', '10', 'Длительность тревоги перед повторным оповещением (секунды)');

-- Таблица для хранения снимков
CREATE TABLE snapshots (
    id SERIAL PRIMARY KEY,
    zone_id INTEGER REFERENCES thermal_zones(id),
    image_path TEXT,
    temperature DECIMAL(5,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Таблица истории действий
CREATE TABLE audit_log (
    id SERIAL PRIMARY KEY,
    user_id INTEGER,
    action VARCHAR(100),
    details JSONB,
    ip_address INET,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);