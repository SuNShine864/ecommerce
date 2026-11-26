INSERT INTO categories(name) VALUES ('Electronics'),('Books'),('Clothing');
INSERT INTO products(name, description, price, image_url,category_id) VALUES
('Wireless Headphones', 'Over-ear Bluetooth headphones with 30h battery.', 99.00, '/images/headphones.jpg', 1),
('Mechanical Keyboard', 'Compact 75% keyboard with tactile switches.', 3999.00, 'images/keyboard.jpg', 1),
('Python Crash Course', 'Hands-on introduction to programming with Python.', 799.00, '/images/python.jpg', 2),
('Clean Code', 'A handbook of agile software craftsmanship.', 899.00, '/images/software.jpg', 2),
('Cotton T-Shirt', 'Soft, breathable everyday t-shirt.', 499.00, '/images/tshirt.jpg', 3),
('Denim Jacket', 'Classic fit denim jacket.', 2199.00, '/images/denim_jacket.jpg', 3,0);