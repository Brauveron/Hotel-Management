<?php
/**
 * dashboard.php - OVERVIEW
 * ========================
 * Live numbers for the shift: occupancy, guests in house, open bills,
 * vehicles out, today's food sales. Managers also see a revenue summary.
 */
require_once __DIR__ . '/includes/bootstrap.php';
$user = require_login();

// ---------------------------------------------------------------------------
// COLLECT THE STATISTICS (one small query each)
// ---------------------------------------------------------------------------
$stats = [
    'Rooms occupied'   => Database::run("SELECT CONCAT(SUM(status='occupied'), ' / ', COUNT(*)) FROM spaces WHERE type <> 'conference'")->fetchColumn(),
    'Guests in house'  => Database::run("SELECT COUNT(*) FROM room_bookings WHERE status = 'active'")->fetchColumn(),
    'Halls in use'     => Database::run("SELECT COUNT(*) FROM conference_bookings WHERE status = 'active'")->fetchColumn(),
    'Vehicles out'     => Database::run("SELECT COUNT(*) FROM vehicles WHERE status = 'on_trip'")->fetchColumn(),
    'Open invoices'    => Database::run("SELECT COUNT(*) FROM invoices WHERE status = 'open'")->fetchColumn(),
    "Today's food sales" => money(Database::run("SELECT COALESCE(SUM(amount),0) FROM orders WHERE served_on = CURDATE()")->fetchColumn()),
];

// Revenue by source - managers only.
$revenue = [];
if (Auth::isManager()) {
    $revenue = [
        'Accommodation' => Database::run("SELECT COALESCE(SUM(room_cost),0) FROM room_bookings")->fetchColumn(),
        'Conferences'   => Database::run("SELECT COALESCE(SUM(ii.amount),0) FROM invoice_items ii JOIN conference_bookings cb ON cb.invoice_id = ii.invoice_id")->fetchColumn(),
        'Transport'     => Database::run("SELECT COALESCE(SUM(cost),0) FROM trips")->fetchColumn(),
        'Food & buffet' => Database::run("SELECT COALESCE(SUM(amount),0) FROM orders")->fetchColumn(),
        'Stock bought'  => -Database::run("SELECT COALESCE(SUM(total_cost),0) FROM restock_orders")->fetchColumn(),
    ];
}

// Guests currently in house.
$inHouse = Database::run(
    "SELECT g.full_name, g.meal_plan, s.code, rb.nights, rb.check_in_at
     FROM room_bookings rb JOIN guests g ON g.id = rb.guest_id JOIN spaces s ON s.id = rb.space_id
     WHERE rb.status = 'active' ORDER BY rb.check_in_at DESC"
)->fetchAll();

$pageTitle = 'Dashboard';
$activePage = 'dashboard.php';
require __DIR__ . '/includes/header.php';
?>
<!-- ===================== STAT CARDS ===================== -->
<section class="stats">
    <?php foreach ($stats as $label => $value): ?>
        <div class="stat"><span class="stat-value"><?= e($value) ?></span><span class="stat-label"><?= e($label) ?></span></div>
    <?php endforeach; ?>
</section>

<div class="grid-2">
    <!-- ===================== GUESTS IN HOUSE ===================== -->
    <section class="card">
        <h2>Guests in house</h2>
        <?php if (!$inHouse): ?>
            <p class="muted">No guests checked in. <a href="rooms.php">Check someone in</a>.</p>
        <?php else: ?>
            <table>
                <thead><tr><th>Guest</th><th>Room</th><th>Plan</th><th>Nights</th></tr></thead>
                <tbody>
                <?php foreach ($inHouse as $g): ?>
                    <tr><td><?= e($g['full_name']) ?></td><td><?= e($g['code']) ?></td><td><?= e($g['meal_plan']) ?></td><td><?= e($g['nights']) ?></td></tr>
                <?php endforeach; ?>
                </tbody>
            </table>
        <?php endif; ?>
    </section>

    <!-- ===================== REVENUE (MANAGER) / QUICK LINKS ===================== -->
    <section class="card">
        <?php if ($revenue): ?>
            <h2>Revenue summary <small class="muted">(before VAT)</small></h2>
            <table>
                <?php foreach ($revenue as $label => $amount): ?>
                    <tr><td><?= e($label) ?></td><td class="num"><?= money($amount) ?></td></tr>
                <?php endforeach; ?>
                <tr class="total"><td>Net</td><td class="num"><?= money(array_sum($revenue)) ?></td></tr>
            </table>
        <?php else: ?>
            <h2>Quick actions</h2>
            <div class="quick-links">
                <a class="btn" href="rooms.php">Check in a guest</a>
                <a class="btn" href="dining.php">Take a food order</a>
                <a class="btn" href="transport.php">Book a trip</a>
                <a class="btn" href="conference.php">Book a hall</a>
            </div>
        <?php endif; ?>
    </section>
</div>
<?php require __DIR__ . '/includes/footer.php'; ?>
