<?php
/**
 * includes/header.php
 * ===================
 * Shared top of every logged-in page: <head>, navigation bar, low-stock
 * alert and flash messages. Each page sets $pageTitle and $activePage first.
 */
$user = Auth::user();
$navLinks = [
    'dashboard.php'  => 'Dashboard',
    'rooms.php'      => 'Rooms & Stays',
    'dining.php'     => 'Dining',
    'conference.php' => 'Conferences',
    'transport.php'  => 'Transport',
    'stock.php'      => 'Kitchen Stock',
    'invoices.php'   => 'Invoices',
];
$lowStock = Kitchen::lowStock();
?>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title><?= e($pageTitle ?? APP_NAME) ?> | <?= e(APP_NAME) ?></title>
    <link rel="stylesheet" href="assets/css/style.css">
</head>
<body>
<!-- ===================== NAVIGATION BAR ===================== -->
<header class="topbar">
    <?php [$brandFirst, $brandLast] = explode(' ', APP_NAME, 2); ?>
    <a class="brand" href="dashboard.php"><?= e($brandFirst) ?> <em><?= e($brandLast) ?></em></a>
    <button class="nav-toggle" type="button" aria-label="Open menu" aria-expanded="false">&#9776;</button>
    <nav class="nav" id="main-nav">
        <?php foreach ($navLinks as $file => $label): ?>
            <a href="<?= $file ?>" class="<?= ($activePage ?? '') === $file ? 'active' : '' ?>"><?= e($label) ?></a>
        <?php endforeach; ?>
    </nav>
    <div class="user-box">
        <span><?= e($user['full_name']) ?> <small class="badge <?= e($user['role']) ?>"><?= e(ucfirst($user['role'])) ?></small></span>
        <a class="btn btn-small btn-light" href="logout.php">Log out</a>
    </div>
</header>

<main class="container">
    <!-- ===================== ALERTS ===================== -->
    <?php if ($lowStock): ?>
        <div class="alert warning">
            <strong>Low stock:</strong>
            <?= e(implode(', ', array_column($lowStock, 'name'))) ?> &mdash;
            <?= Auth::isManager() ? '<a href="stock.php">re-order now</a>' : 'please tell a manager' ?>.
        </div>
    <?php endif; ?>
    <?php foreach (take_flashes() as $f): ?>
        <div class="alert <?= e($f['type']) ?>" data-autohide><?= e($f['message']) ?></div>
    <?php endforeach; ?>

    <p class="eyebrow"><?= date('l j F Y') ?></p>
    <h1><?= e($pageTitle ?? '') ?></h1>
