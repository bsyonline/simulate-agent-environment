-- SQLite database initialization script for fastgate

-- Drop tables if they exist
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS services;

-- Create users table
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT UNIQUE,
    hashed_password TEXT NOT NULL,
    role TEXT DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for users table
CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_email ON users(email);

-- Create services table
CREATE TABLE services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    url TEXT NOT NULL,
    prefix TEXT NOT NULL,
    description TEXT,
    status INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for services table
CREATE INDEX idx_services_name ON services(name);

-- Insert default admin user
-- Password: admin123 (hashed)
INSERT INTO users (username, email, hashed_password, role) VALUES 
('admin', 'admin@example.com', '$2b$12$N69jOMVpZTJjYzQ5MjQ1NeO8.W.M9q3HbR3p8K4dJz5u5b5b5b5bO', 'admin');

-- Insert sample service
INSERT INTO services (name, url, prefix, description, status) VALUES 
('sample-service', 'http://localhost:8080', '/api/v1', '示例服务', 1);