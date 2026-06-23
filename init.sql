-- Merged schema: demand_data + rides + pricing_logs + auth + matching + agent

CREATE TABLE IF NOT EXISTS demand_data (
    id SERIAL PRIMARY KEY,
    zone VARCHAR(1) NOT NULL,
    demand_score FLOAT NOT NULL,
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rides (
    ride_id       VARCHAR(64) PRIMARY KEY,
    zone          VARCHAR(8)  NOT NULL,
    price         NUMERIC     NOT NULL,
    base_price    NUMERIC     NOT NULL,
    surge_applied BOOLEAN     NOT NULL,
    created_at    TIMESTAMP   NOT NULL
);

CREATE TABLE IF NOT EXISTS pricing_logs (
    id SERIAL PRIMARY KEY,
    zone VARCHAR(1),
    hour INT,
    is_raining INT,
    demand_score FLOAT,
    driver_count INT,
    final_price FLOAT,
    competitor_price FLOAT,
    price FLOAT,
    demand_effect FLOAT,
    availability_effect FLOAT,
    surge_applied BOOLEAN,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO demand_data (zone, demand_score) VALUES
    ('A', 1.2), ('B', 1.0), ('C', 1.5), ('D', 0.8);

-- Auth service
CREATE TABLE IF NOT EXISTS users (
    user_id       SERIAL PRIMARY KEY,
    name          VARCHAR(100) NOT NULL,
    email         VARCHAR(150) UNIQUE NOT NULL,
    password_hash VARCHAR(200) NOT NULL,
    role          VARCHAR(20)  NOT NULL CHECK (role IN ('rider', 'driver')),
    vehicle_type  VARCHAR(20)  DEFAULT 'Economy',
    loyalty_tier  VARCHAR(20)  DEFAULT 'Regular',
    created_at    TIMESTAMP    DEFAULT NOW()
);

-- Matching service
CREATE TABLE IF NOT EXISTS online_drivers (
    driver_id      VARCHAR(64)  PRIMARY KEY,
    driver_name    VARCHAR(100) NOT NULL,
    zone           VARCHAR(1)   NOT NULL,
    vehicle_type   VARCHAR(20)  DEFAULT 'Economy',
    avg_rating     FLOAT        DEFAULT 4.5,
    status         VARCHAR(20)  DEFAULT 'available',
    went_online_at TIMESTAMP    DEFAULT NOW()
);

-- accepted_at added to track when ride was accepted (for auto-completion groundwork)
CREATE TABLE IF NOT EXISTS matched_rides (
    ride_id         VARCHAR(64)  PRIMARY KEY,
    rider_id        VARCHAR(64)  NOT NULL,
    rider_name      VARCHAR(100) NOT NULL,
    driver_id       VARCHAR(64),
    driver_name     VARCHAR(100),
    zone            VARCHAR(1)   NOT NULL,
    price           NUMERIC      NOT NULL,
    vehicle_type    VARCHAR(20),
    ride_duration   INTEGER,
    status          VARCHAR(20)  DEFAULT 'matched',
    agent_reasoning TEXT,
    created_at      TIMESTAMP    DEFAULT NOW(),
    accepted_at     TIMESTAMP
);

CREATE TABLE IF NOT EXISTS agent_dispatch_logs (
    id               SERIAL PRIMARY KEY,
    ride_id          VARCHAR(64),
    chosen_driver_id VARCHAR(64),
    reasoning        TEXT,
    tool_calls_made  TEXT,
    created_at       TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS driver_complaints (
    id         SERIAL PRIMARY KEY,
    driver_id  VARCHAR(64) NOT NULL,
    reason     TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);
