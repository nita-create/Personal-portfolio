\
CREATE TABLE IF NOT EXISTS home_info (
  id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(255),
  role VARCHAR(255),
  banner_image VARCHAR(255),
  about_me TEXT
);

CREATE TABLE IF NOT EXISTS projects (
  id INT PRIMARY KEY AUTO_INCREMENT,
  title VARCHAR(255),
  description TEXT,
  image VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS skills (
  skill_id INT PRIMARY KEY AUTO_INCREMENT,
  skill_name VARCHAR(255),
  proficiency VARCHAR(100)
);

DROP TABLE IF EXISTS home_info;

CREATE TABLE home_info (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(255),
  role VARCHAR(255),
  photo VARCHAR(255),
  about_me TEXT
);
CREATE TABLE IF NOT EXISTS contact_info (
  id INT AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(100),
  phone VARCHAR(50),
  address VARCHAR(255)
);
INSERT INTO contact_info (email, phone, address)
VALUES ('you@example.com', '0123456789', 'Phnom Penh, Cambodia');
SELECT * FROM contact_info;







