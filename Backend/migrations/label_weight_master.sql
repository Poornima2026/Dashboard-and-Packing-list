-- Create label_weight_master table in packing database (packinglist)
-- Run this in MySQL: USE packinglist; then paste the CREATE TABLE below

CREATE TABLE IF NOT EXISTS label_weight_master (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reference VARCHAR(255) NOT NULL,
    label_name VARCHAR(255) NOT NULL,
    label_type VARCHAR(255) NOT NULL,
    per_weight DECIMAL(10,4) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_reference (reference)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
