-- ============================================================
--  Delete a user safely (handles all FK dependencies)
--  Usage: change @uid to the user_id you want to delete,
--         then run in phpMyAdmin > SQL tab  (or import this file)
-- ============================================================

SET @uid = 3;  -- <-- change this

-- Player-side cleanup
DELETE FROM tournament_registration WHERE customer_id = @uid;
DELETE ci FROM cart_item ci INNER JOIN cart c ON ci.cart_id = c.cart_id WHERE c.customer_id = @uid;
DELETE FROM cart WHERE customer_id = @uid;
DELETE FROM hall_review WHERE customer_id = @uid;
DELETE oi FROM shop_order_items oi INNER JOIN shop_orders o ON oi.order_id = o.order_id WHERE o.user_id = @uid;
DELETE FROM shop_orders WHERE user_id = @uid;
DELETE FROM booking WHERE customer_id = @uid;

-- Owner-side cleanup (safe to run even if user is a customer)
DELETE tr FROM tournament_registration tr
  INNER JOIN tournament t ON tr.tournament_id = t.tournament_id
  INNER JOIN billiard_hall bh ON t.hall_id = bh.hall_id
  WHERE bh.owner_id = @uid;

DELETE t FROM tournament t
  INNER JOIN billiard_hall bh ON t.hall_id = bh.hall_id
  WHERE bh.owner_id = @uid;

DELETE b FROM booking b
  INNER JOIN billiard_table bt ON b.table_id = bt.table_id
  INNER JOIN billiard_hall bh ON bt.hall_id = bh.hall_id
  WHERE bh.owner_id = @uid;

DELETE hr FROM hall_review hr
  INNER JOIN billiard_hall bh ON hr.hall_id = bh.hall_id
  WHERE bh.owner_id = @uid;

DELETE FROM billiard_hall WHERE owner_id = @uid;

-- Finally delete the user
DELETE FROM users WHERE user_id = @uid;
