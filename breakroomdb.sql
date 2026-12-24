-- phpMyAdmin SQL Dump
-- version 5.2.1
-- https://www.phpmyadmin.net/
--
-- Host: 127.0.0.1:3307
-- Generation Time: May 22, 2026 at 09:58 AM
-- Server version: 10.4.32-MariaDB
-- PHP Version: 8.2.12

SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";
START TRANSACTION;
SET time_zone = "+00:00";


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;

--
-- Database: `breakroomdb`
--

-- --------------------------------------------------------

--
-- Table structure for table `billiard_hall`
--

CREATE TABLE `billiard_hall` (
  `hall_id` int(11) NOT NULL,
  `owner_id` int(11) NOT NULL,
  `hall_name` varchar(100) NOT NULL,
  `street_address` varchar(255) NOT NULL,
  `location` varchar(255) DEFAULT NULL,
  `hours` varchar(100) DEFAULT NULL,
  `postal_code` varchar(10) DEFAULT NULL,
  `contact_number` varchar(20) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
  `header_color` varchar(100) DEFAULT NULL,
  `hall_icon` varchar(50) NOT NULL DEFAULT 'ball',
  `description` text DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Dumping data for table `billiard_hall`
--

INSERT INTO `billiard_hall` (`hall_id`, `owner_id`, `hall_name`, `street_address`, `location`, `hours`, `postal_code`, `contact_number`, `created_at`, `header_color`, `hall_icon`, `description`) VALUES
(10, 19, 'BNR', 'Pateros, NCR', 'Pateros, NCR', '7:15 AM – 12:00 AM', NULL, NULL, '2026-05-22 08:47:19', NULL, 'ball', 'weh');

-- --------------------------------------------------------

--
-- Table structure for table `billiard_table`
--

CREATE TABLE `billiard_table` (
  `table_id` int(11) NOT NULL,
  `hall_id` int(11) NOT NULL,
  `table_number` varchar(20) NOT NULL,
  `hourly_rate` decimal(10,2) NOT NULL,
  `table_status` enum('available','reserved','occupied') NOT NULL DEFAULT 'available'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Dumping data for table `billiard_table`
--

INSERT INTO `billiard_table` (`table_id`, `hall_id`, `table_number`, `hourly_rate`, `table_status`) VALUES
(14, 10, 'Table ni ic', 150.00, 'available'),
(25, 10, 'Table 2', 150.00, 'occupied'),
(26, 10, 'Table 3', 150.00, 'available'),
(27, 10, 'Table 4', 150.00, 'available'),
(28, 10, 'Table 5', 150.00, 'occupied');

-- --------------------------------------------------------

--
-- Table structure for table `booking`
--

CREATE TABLE `booking` (
  `booking_id` int(11) NOT NULL,
  `table_id` int(11) NOT NULL,
  `customer_id` int(11) DEFAULT NULL,
  `start_time` datetime NOT NULL,
  `end_time` datetime NOT NULL,
  `reserved_hours` decimal(5,2) NOT NULL,
  `total_amount` decimal(10,2) NOT NULL,
  `reservation_fee` decimal(10,2) NOT NULL DEFAULT 0.00,
  `player_name` varchar(100) DEFAULT NULL,
  `player_email` varchar(150) DEFAULT NULL,
  `payment_method` varchar(20) NOT NULL DEFAULT 'Cash on Site',
  `balance` decimal(10,2) NOT NULL DEFAULT 0.00,
  `payment_status` enum('unpaid','paid','confirmed') NOT NULL DEFAULT 'unpaid',
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
  `is_cleared` tinyint(1) NOT NULL DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Dumping data for table `booking`
--

INSERT INTO `booking` (`booking_id`, `table_id`, `customer_id`, `start_time`, `end_time`, `reserved_hours`, `total_amount`, `reservation_fee`, `player_name`, `player_email`, `payment_method`, `balance`, `payment_status`, `created_at`, `is_cleared`) VALUES
(28, 26, 20, '2026-05-23 23:00:00', '2026-05-24 00:00:00', 1.00, 150.00, 0.00, NULL, NULL, 'Cash on Site', 0.00, 'unpaid', '2026-05-22 15:09:38', 0);

-- --------------------------------------------------------

--
-- Table structure for table `cart`
--

CREATE TABLE `cart` (
  `cart_id` int(11) NOT NULL,
  `customer_id` int(11) NOT NULL,
  `created_at` datetime NOT NULL DEFAULT current_timestamp()
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- --------------------------------------------------------

--
-- Table structure for table `cart_item`
--

CREATE TABLE `cart_item` (
  `cart_item_id` int(11) NOT NULL,
  `cart_id` int(11) NOT NULL,
  `item_name` varchar(255) NOT NULL,
  `item_price` decimal(10,2) NOT NULL DEFAULT 0.00,
  `item_img` varchar(500) DEFAULT NULL,
  `item_cat` varchar(100) DEFAULT NULL,
  `quantity` int(11) NOT NULL DEFAULT 1,
  `stock_limit` int(11) DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- --------------------------------------------------------

--
-- Table structure for table `general_review`
--

CREATE TABLE `general_review` (
  `review_id` int(11) NOT NULL,
  `reviewer_name` varchar(100) NOT NULL,
  `star_rating` tinyint(4) NOT NULL CHECK (`star_rating` between 1 and 5),
  `visit_type` varchar(50) DEFAULT NULL,
  `comment` text DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT current_timestamp()
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Dumping data for table `general_review`
--

INSERT INTO `general_review` (`review_id`, `reviewer_name`, `star_rating`, `visit_type`, `comment`, `created_at`) VALUES
(1, 'Ron', 4, 'booking', 'very convenient', '2026-05-22 15:05:04'),
(2, 'ic', 5, 'tournament', 'paldo', '2026-05-22 15:05:58');

-- --------------------------------------------------------

--
-- Table structure for table `hall_image`
--

CREATE TABLE `hall_image` (
  `image_id` int(11) NOT NULL,
  `hall_id` int(11) NOT NULL,
  `image_path` varchar(500) NOT NULL,
  `caption` varchar(255) DEFAULT NULL,
  `uploaded_at` datetime NOT NULL DEFAULT current_timestamp()
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- --------------------------------------------------------

--
-- Table structure for table `hall_review`
--

CREATE TABLE `hall_review` (
  `review_id` int(11) NOT NULL,
  `hall_id` int(11) NOT NULL,
  `customer_id` int(11) NOT NULL,
  `star_rating` tinyint(4) NOT NULL CHECK (`star_rating` between 1 and 5),
  `comment` text DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
  `booking_id` int(11) DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- --------------------------------------------------------

--
-- Table structure for table `product`
--

CREATE TABLE `product` (
  `product_id` int(11) NOT NULL,
  `hall_id` int(11) NOT NULL,
  `product_name` varchar(150) NOT NULL,
  `category` enum('gloves','chalk','cue stick','cue tip','case') NOT NULL,
  `price` decimal(10,2) NOT NULL,
  `stock` int(11) NOT NULL DEFAULT 0,
  `description` text DEFAULT NULL,
  `view_count` int(11) NOT NULL DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- --------------------------------------------------------

--
-- Table structure for table `shop_orders`
--

CREATE TABLE `shop_orders` (
  `order_id` varchar(20) NOT NULL,
  `user_id` int(11) NOT NULL,
  `total_amount` int(11) NOT NULL,
  `payment_method` varchar(20) NOT NULL DEFAULT 'cod',
  `created_at` datetime NOT NULL DEFAULT current_timestamp()
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- --------------------------------------------------------

--
-- Table structure for table `shop_order_items`
--

CREATE TABLE `shop_order_items` (
  `item_id` int(11) NOT NULL,
  `order_id` varchar(20) NOT NULL,
  `item_name` varchar(255) NOT NULL,
  `quantity` int(11) NOT NULL DEFAULT 1,
  `unit_price` int(11) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- --------------------------------------------------------

--
-- Table structure for table `tournament`
--

CREATE TABLE `tournament` (
  `tournament_id` int(11) NOT NULL,
  `hall_id` int(11) NOT NULL,
  `organizer_id` int(11) NOT NULL,
  `tournament_name` varchar(150) NOT NULL,
  `tournament_date` datetime NOT NULL,
  `registration_deadline` datetime NOT NULL,
  `registration_fee` decimal(10,2) NOT NULL DEFAULT 0.00,
  `allowed_class` varchar(50) DEFAULT NULL,
  `game_mode` enum('6-ball','8-ball','9-ball','10-ball','straight ball','15-ball rotation') NOT NULL DEFAULT '9-ball',
  `slots` int(11) NOT NULL DEFAULT 16,
  `tournament_status` enum('open','closed','ongoing','cancelled') NOT NULL DEFAULT 'open',
  `prize_amount` decimal(10,2) NOT NULL DEFAULT 0.00
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- --------------------------------------------------------

--
-- Table structure for table `tournament_registration`
--

CREATE TABLE `tournament_registration` (
  `registration_id` int(11) NOT NULL,
  `tournament_id` int(11) NOT NULL,
  `customer_id` int(11) DEFAULT NULL,
  `billiard_class` varchar(10) NOT NULL,
  `registered_at` datetime NOT NULL DEFAULT current_timestamp(),
  `player_name` varchar(100) DEFAULT NULL,
  `player_email` varchar(150) DEFAULT NULL,
  `payment_method` varchar(20) NOT NULL DEFAULT 'Cash on Site',
  `payment_status` varchar(20) NOT NULL DEFAULT 'Unpaid',
  `phone_number` varchar(20) DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- --------------------------------------------------------

--
-- Table structure for table `users`
--

CREATE TABLE `users` (
  `user_id` int(11) NOT NULL,
  `full_name` varchar(100) NOT NULL,
  `email` varchar(150) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `date_of_birth` date DEFAULT NULL,
  `role` enum('customer','owner') NOT NULL DEFAULT 'customer',
  `billiard_class` varchar(10) DEFAULT NULL,
  `profile_picture` varchar(500) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
  `is_deleted` tinyint(1) NOT NULL DEFAULT 0,
  `gender` varchar(20) DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Dumping data for table `users`
--

INSERT INTO `users` (`user_id`, `full_name`, `email`, `password_hash`, `date_of_birth`, `role`, `billiard_class`, `profile_picture`, `created_at`, `is_deleted`, `gender`) VALUES
(19, 'Aileron Pelayo', 'user1@example.com', 'scrypt:32768:8:1$J9266iwzn8BnLxCn$b7f576111c65e8620ac47edd37eb5586d3621c7293c2825302949bea6ada11d3276b567a95040e1dbff6a897cca435ffff006da390506bbbf59b65d927b09420', '2000-11-14', 'owner', NULL, NULL, '2026-05-22 08:47:19', 0, 'Male'),
(20, 'Aileron Pelayo', 'user1@example.com', 'scrypt:32768:8:1$xPJGc1ZHN3hNGZfx$c34640b22866da503bb9f3e1e5a1a583b11f906c5022a0a08e9bcbc8a9f6ec9eaa6360e9b2ff02e3555b7381bc3709c05b594e296f7a850b52b3917a544b6828', '2006-11-14', 'customer', 'A', NULL, '2026-05-22 15:07:10', 0, 'Male');

--
-- Indexes for dumped tables
--

--
-- Indexes for table `billiard_hall`
--
ALTER TABLE `billiard_hall`
  ADD PRIMARY KEY (`hall_id`),
  ADD KEY `fk_hall_owner` (`owner_id`);

--
-- Indexes for table `billiard_table`
--
ALTER TABLE `billiard_table`
  ADD PRIMARY KEY (`table_id`),
  ADD KEY `fk_table_hall` (`hall_id`);

--
-- Indexes for table `booking`
--
ALTER TABLE `booking`
  ADD PRIMARY KEY (`booking_id`),
  ADD KEY `fk_booking_table` (`table_id`),
  ADD KEY `fk_booking_customer` (`customer_id`);

--
-- Indexes for table `cart`
--
ALTER TABLE `cart`
  ADD PRIMARY KEY (`cart_id`),
  ADD KEY `fk_cart_customer` (`customer_id`);

--
-- Indexes for table `cart_item`
--
ALTER TABLE `cart_item`
  ADD PRIMARY KEY (`cart_item_id`),
  ADD KEY `fk_cartitem_cart` (`cart_id`);

--
-- Indexes for table `general_review`
--
ALTER TABLE `general_review`
  ADD PRIMARY KEY (`review_id`);

--
-- Indexes for table `hall_image`
--
ALTER TABLE `hall_image`
  ADD PRIMARY KEY (`image_id`),
  ADD KEY `fk_image_hall` (`hall_id`);

--
-- Indexes for table `hall_review`
--
ALTER TABLE `hall_review`
  ADD PRIMARY KEY (`review_id`),
  ADD UNIQUE KEY `uq_booking` (`booking_id`),
  ADD KEY `fk_review_hall` (`hall_id`),
  ADD KEY `fk_review_customer` (`customer_id`);

--
-- Indexes for table `product`
--
ALTER TABLE `product`
  ADD PRIMARY KEY (`product_id`),
  ADD KEY `fk_product_hall` (`hall_id`);

--
-- Indexes for table `shop_orders`
--
ALTER TABLE `shop_orders`
  ADD PRIMARY KEY (`order_id`),
  ADD KEY `fk_sorder_user` (`user_id`);

--
-- Indexes for table `shop_order_items`
--
ALTER TABLE `shop_order_items`
  ADD PRIMARY KEY (`item_id`),
  ADD KEY `fk_sitem_order` (`order_id`);

--
-- Indexes for table `tournament`
--
ALTER TABLE `tournament`
  ADD PRIMARY KEY (`tournament_id`),
  ADD KEY `fk_tournament_hall` (`hall_id`),
  ADD KEY `fk_tournament_organizer` (`organizer_id`);

--
-- Indexes for table `tournament_registration`
--
ALTER TABLE `tournament_registration`
  ADD PRIMARY KEY (`registration_id`),
  ADD UNIQUE KEY `uq_tournament_customer` (`tournament_id`,`customer_id`),
  ADD KEY `fk_treg_customer` (`customer_id`);

--
-- Indexes for table `users`
--
ALTER TABLE `users`
  ADD PRIMARY KEY (`user_id`),
  ADD UNIQUE KEY `email` (`email`);

--
-- AUTO_INCREMENT for dumped tables
--

--
-- AUTO_INCREMENT for table `billiard_hall`
--
ALTER TABLE `billiard_hall`
  MODIFY `hall_id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=11;

--
-- AUTO_INCREMENT for table `billiard_table`
--
ALTER TABLE `billiard_table`
  MODIFY `table_id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=30;

--
-- AUTO_INCREMENT for table `booking`
--
ALTER TABLE `booking`
  MODIFY `booking_id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=29;

--
-- AUTO_INCREMENT for table `cart`
--
ALTER TABLE `cart`
  MODIFY `cart_id` int(11) NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT for table `cart_item`
--
ALTER TABLE `cart_item`
  MODIFY `cart_item_id` int(11) NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT for table `general_review`
--
ALTER TABLE `general_review`
  MODIFY `review_id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=3;

--
-- AUTO_INCREMENT for table `hall_image`
--
ALTER TABLE `hall_image`
  MODIFY `image_id` int(11) NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT for table `hall_review`
--
ALTER TABLE `hall_review`
  MODIFY `review_id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=7;

--
-- AUTO_INCREMENT for table `product`
--
ALTER TABLE `product`
  MODIFY `product_id` int(11) NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT for table `shop_order_items`
--
ALTER TABLE `shop_order_items`
  MODIFY `item_id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=26;

--
-- AUTO_INCREMENT for table `tournament`
--
ALTER TABLE `tournament`
  MODIFY `tournament_id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=25;

--
-- AUTO_INCREMENT for table `tournament_registration`
--
ALTER TABLE `tournament_registration`
  MODIFY `registration_id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=8;

--
-- AUTO_INCREMENT for table `users`
--
ALTER TABLE `users`
  MODIFY `user_id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=21;

--
-- Constraints for dumped tables
--

--
-- Constraints for table `billiard_hall`
--
ALTER TABLE `billiard_hall`
  ADD CONSTRAINT `fk_hall_owner` FOREIGN KEY (`owner_id`) REFERENCES `users` (`user_id`);

--
-- Constraints for table `billiard_table`
--
ALTER TABLE `billiard_table`
  ADD CONSTRAINT `fk_table_hall` FOREIGN KEY (`hall_id`) REFERENCES `billiard_hall` (`hall_id`) ON DELETE CASCADE;

--
-- Constraints for table `booking`
--
ALTER TABLE `booking`
  ADD CONSTRAINT `fk_booking_customer` FOREIGN KEY (`customer_id`) REFERENCES `users` (`user_id`),
  ADD CONSTRAINT `fk_booking_table` FOREIGN KEY (`table_id`) REFERENCES `billiard_table` (`table_id`);

--
-- Constraints for table `cart`
--
ALTER TABLE `cart`
  ADD CONSTRAINT `fk_cart_customer` FOREIGN KEY (`customer_id`) REFERENCES `users` (`user_id`);

--
-- Constraints for table `cart_item`
--
ALTER TABLE `cart_item`
  ADD CONSTRAINT `fk_cartitem_cart` FOREIGN KEY (`cart_id`) REFERENCES `cart` (`cart_id`) ON DELETE CASCADE;

--
-- Constraints for table `hall_image`
--
ALTER TABLE `hall_image`
  ADD CONSTRAINT `fk_image_hall` FOREIGN KEY (`hall_id`) REFERENCES `billiard_hall` (`hall_id`) ON DELETE CASCADE;

--
-- Constraints for table `hall_review`
--
ALTER TABLE `hall_review`
  ADD CONSTRAINT `fk_review_customer` FOREIGN KEY (`customer_id`) REFERENCES `users` (`user_id`),
  ADD CONSTRAINT `fk_review_hall` FOREIGN KEY (`hall_id`) REFERENCES `billiard_hall` (`hall_id`);

--
-- Constraints for table `product`
--
ALTER TABLE `product`
  ADD CONSTRAINT `fk_product_hall` FOREIGN KEY (`hall_id`) REFERENCES `billiard_hall` (`hall_id`);

--
-- Constraints for table `shop_orders`
--
ALTER TABLE `shop_orders`
  ADD CONSTRAINT `fk_sorder_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`);

--
-- Constraints for table `shop_order_items`
--
ALTER TABLE `shop_order_items`
  ADD CONSTRAINT `fk_sitem_order` FOREIGN KEY (`order_id`) REFERENCES `shop_orders` (`order_id`);

--
-- Constraints for table `tournament`
--
ALTER TABLE `tournament`
  ADD CONSTRAINT `fk_tournament_hall` FOREIGN KEY (`hall_id`) REFERENCES `billiard_hall` (`hall_id`),
  ADD CONSTRAINT `fk_tournament_organizer` FOREIGN KEY (`organizer_id`) REFERENCES `users` (`user_id`);

--
-- Constraints for table `tournament_registration`
--
ALTER TABLE `tournament_registration`
  ADD CONSTRAINT `fk_treg_customer` FOREIGN KEY (`customer_id`) REFERENCES `users` (`user_id`),
  ADD CONSTRAINT `fk_treg_tournament` FOREIGN KEY (`tournament_id`) REFERENCES `tournament` (`tournament_id`);
COMMIT;

/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
