<?php
/**
 * includes/config.php
 * ===================
 * Database connection settings.
 *
 * These are the XAMPP defaults (user "root" with NO password). If your
 * MySQL has a password, change DB_PASS here - nowhere else.
 */

define('DB_HOST', '127.0.0.1');
define('DB_NAME', 'hotel_db');
define('DB_USER', 'root');
define('DB_PASS', '');

define('APP_NAME', 'Savannah Lodge');
define('VAT_RATE', 0.16);              // Kenyan VAT, added to every invoice
define('BUFFET_PRICE', 1800);          // KES, when the meal plan does not include it
define('CATERING_PER_HEAD', 1200);     // KES, conference tea breaks + lunch
