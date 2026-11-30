CREATE DATABASE food_donation;

USE food_donation;

CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100),
    email VARCHAR(100) UNIQUE,
    password VARCHAR(255),
    role VARCHAR(30)
);

CREATE TABLE donations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    donor_id INT,
    food_name VARCHAR(100),
    quantity VARCHAR(100),
    food_type VARCHAR(50),
    location VARCHAR(200),
    expiry_date DATE,
    status VARCHAR(30) DEFAULT 'Available',
    FOREIGN KEY (donor_id) REFERENCES users(id)
);

CREATE TABLE requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    donation_id INT,
    ngo_id INT,
    request_status VARCHAR(30) DEFAULT 'Pending',
    FOREIGN KEY (donation_id) REFERENCES donations(id),
    FOREIGN KEY (ngo_id) REFERENCES users(id)
);