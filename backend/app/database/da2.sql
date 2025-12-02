-- 1. Tạo database
CREATE DATABASE IF NOT EXISTS epaper_price
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE epaper_price;

-- (TUỲ CHỌN) Xoá bảng nếu đang dev và muốn tạo lại từ đầu
-- DROP TABLE IF EXISTS display_status_logs;
-- DROP TABLE IF EXISTS displays;
-- DROP TABLE IF EXISTS products;

------------------------------------------------------------
-- 2. Bảng products (sản phẩm)
------------------------------------------------------------
CREATE TABLE IF NOT EXISTS products (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  sku VARCHAR(64) NOT NULL,
  name VARCHAR(255) NOT NULL,
  price DECIMAL(10,2) NOT NULL,
  currency CHAR(3) NOT NULL DEFAULT 'VND',
  description TEXT NULL,
  image_url VARCHAR(500) NULL,
  status ENUM('active','inactive','deleted') NOT NULL DEFAULT 'active',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP,

  UNIQUE KEY uk_products_sku (sku),
  INDEX idx_products_name (name),
  INDEX idx_products_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

------------------------------------------------------------
-- 3. Bảng displays (thiết bị / màn hình)
------------------------------------------------------------
CREATE TABLE IF NOT EXISTS displays (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  code VARCHAR(64) NOT NULL,
  name VARCHAR(255) NULL,
  location VARCHAR(255) NULL,
  product_id BIGINT UNSIGNED NULL,
  battery_level TINYINT UNSIGNED NULL,
  signal_strength TINYINT NULL,
  last_seen_at DATETIME NULL,
  status ENUM('online','offline','error') NOT NULL DEFAULT 'offline',
  firmware_version VARCHAR(32) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP,

  UNIQUE KEY uk_displays_code (code),
  INDEX idx_displays_product_id (product_id),
  INDEX idx_displays_status (status),
  INDEX idx_displays_location (location),

  CONSTRAINT fk_displays_product
    FOREIGN KEY (product_id)
    REFERENCES products(id)
    ON UPDATE CASCADE
    ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

------------------------------------------------------------
-- 4. Bảng display_status_logs (log trạng thái – tuỳ chọn)
------------------------------------------------------------
CREATE TABLE IF NOT EXISTS display_status_logs (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  display_id BIGINT UNSIGNED NOT NULL,
  battery_level TINYINT UNSIGNED NULL,
  signal_strength TINYINT NULL,
  status ENUM('online','offline','error') NULL,
  firmware_version VARCHAR(32) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

  INDEX idx_logs_display_created (display_id, created_at),

  CONSTRAINT fk_status_display
    FOREIGN KEY (display_id)
    REFERENCES displays(id)
    ON UPDATE CASCADE
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
