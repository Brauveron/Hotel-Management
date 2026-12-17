<?php
/**
 * index.php - LOGIN PAGE
 * ======================
 * Shows the login form and checks the username/password with Auth::attempt().
 * Already logged-in users go straight to the dashboard.
 */
require_once __DIR__ . '/includes/bootstrap.php';

if (Auth::user()) {
    redirect('dashboard.php');
}

// ---------------------------------------------------------------------------
// HANDLE THE LOGIN FORM
// ---------------------------------------------------------------------------
$error = '';
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    verify_csrf();
    if (Auth::attempt($_POST['username'] ?? '', $_POST['password'] ?? '')) {
        flash('success', 'Welcome back, ' . Auth::user()['full_name'] . '!');
        redirect('dashboard.php');
    }
    $error = 'Invalid username or password.';
}

// Live counts for the hero tiles (public, harmless numbers).
$counts = Database::run(
    "SELECT (SELECT COUNT(*) FROM spaces WHERE type <> 'conference'),
            (SELECT COUNT(*) FROM spaces WHERE type = 'conference'),
            (SELECT COUNT(*) FROM vehicles)"
)->fetch(PDO::FETCH_NUM);
?>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Log in | <?= e(APP_NAME) ?></title>
    <link rel="stylesheet" href="assets/css/style.css">
</head>
<body class="login-page">
<div class="login-wrap">
    <!-- ===================== HERO TEXT ===================== -->
    <section class="login-hero">
        <span class="eyebrow">Staff portal</span>
        <h1>Savannah Lodge, <span class="serif">simply</span> run</h1>
        <p>Rooms, dining, conference halls, transport and kitchen stock &mdash; one place for the whole shift.</p>
        <div class="stats">
            <div class="stat"><span class="stat-value"><?= e($counts[0]) ?></span><span class="stat-label">rooms</span></div>
            <div class="stat"><span class="stat-value"><?= e($counts[1]) ?></span><span class="stat-label">halls</span></div>
            <div class="stat"><span class="stat-value"><?= e($counts[2]) ?></span><span class="stat-label">vehicles</span></div>
        </div>
    </section>

    <!-- ===================== LOGIN CARD ===================== -->
    <main class="login-card">
        <h2>Sign in</h2>
        <p class="muted">Use your staff or manager account.</p>

        <?php foreach (take_flashes() as $f): ?>
            <div class="alert <?= e($f['type']) ?>"><?= e($f['message']) ?></div>
        <?php endforeach; ?>
        <?php if ($error): ?>
            <div class="alert error"><?= e($error) ?></div>
        <?php endif; ?>

        <form method="post" class="validate" novalidate>
            <?= csrf_field() ?>
            <label>Username
                <input type="text" name="username" required autocomplete="username" autofocus>
            </label>
            <label>Password
                <input type="password" name="password" required autocomplete="current-password">
            </label>
            <button class="btn" type="submit">Log in &rarr;</button>
        </form>
        <p class="hint">Demo: <code>manager / manager123</code> &middot; <code>staff / staff123</code></p>
    </main>
</div>
<script src="assets/js/app.js"></script>
</body>
</html>
