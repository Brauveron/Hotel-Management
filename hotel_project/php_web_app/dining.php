<?php
/**
 * dining.php - RESTAURANT & BUFFET
 * ================================
 * Two ways of eating, handled differently:
 *   BUFFET (Dining Hall)   - resident guests only. Free if their meal plan
 *                            includes that meal, otherwise a flat surcharge.
 *                            Each meal can be collected once per day.
 *   A LA CARTE (Restaurant) - anyone orders specific dishes. Residents can
 *                            charge to room; day guests get a receipt.
 * Every order removes its ingredients from kitchen stock - all or nothing.
 */
require_once __DIR__ . '/includes/bootstrap.php';
$user = require_login();
$db = Database::get();

// Which buffet meals each meal plan already includes.
const PLAN_MEALS = [
    'Room Only'       => [],
    'Bed & Breakfast' => ['Breakfast'],
    'Half Board'      => ['Breakfast', 'Dinner'],
    'Full Board'      => ['Breakfast', 'Lunch', 'Dinner'],
];

// =============================================================================
// SECTION 1: HANDLE FORM SUBMISSIONS
// =============================================================================
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    verify_csrf();
    $action = $_POST['action'] ?? '';
    try {
        // ------------------------------------------------------------ A LA CARTE
        if ($action === 'order') {
            // Which dishes, how many (only rows with qty > 0).
            $dishes = [];
            foreach ((array) ($_POST['qty'] ?? []) as $menuId => $qty) {
                $qty = (int) $qty;
                if ($qty < 0 || $qty > 50) {
                    throw new InvalidArgumentException('Quantities must be between 0 and 50.');
                }
                if ($qty > 0) {
                    $dishes[(int) $menuId] = $qty;
                }
            }
            if (!$dishes) {
                throw new InvalidArgumentException('Add at least one dish to the order.');
            }

            $db->beginTransaction();
            // Who is eating? An in-house resident, or a new walk-in day guest.
            if (($_POST['customer'] ?? '') === 'resident') {
                $guestId = input_int('guest_id', 'Resident');
            } else {
                $guestId = Billing::createGuest(input_text('day_name', 'Guest name'), input_phone('day_phone'), 'day');
            }

            Kitchen::deduct(Kitchen::ingredientsFor($dishes));     // throws if anything is short

            $total = 0;
            $lines = [];
            foreach ($dishes as $menuId => $qty) {
                $dish = Database::run('SELECT * FROM menu_items WHERE id = ?', [$menuId])->fetch();
                if (!$dish) {
                    throw new InvalidArgumentException('Unknown dish.');
                }
                $total += $dish['price'] * $qty;
                $lines[] = [$menuId, $qty, $dish['price'], "{$qty}x {$dish['name']}"];
            }
            $invoiceId = Billing::invoiceForCharge($guestId);       // room bill or walk-in receipt
            Database::run(
                "INSERT INTO orders (guest_id, invoice_id, kind, amount, served_on) VALUES (?, ?, 'alacarte', ?, CURDATE())",
                [$guestId, $invoiceId, $total]
            );
            $orderId = (int) $db->lastInsertId();
            foreach ($lines as [$menuId, $qty, $price]) {
                Database::run('INSERT INTO order_items (order_id, menu_item_id, qty, unit_price) VALUES (?, ?, ?, ?)',
                    [$orderId, $menuId, $qty, $price]);
            }
            Billing::addItem($invoiceId, 'Restaurant: ' . implode(', ', array_column($lines, 3)), $total);
            $db->commit();
            flash('success', 'Order sent to the kitchen: ' . money($total) . '.');
            redirect('invoices.php?id=' . $invoiceId);

        // ------------------------------------------------------------ BUFFET
        } elseif ($action === 'buffet') {
            $guestId = input_int('guest_id', 'Resident');
            $meal = input_text('meal_window', 'Meal');
            if (!in_array($meal, ['Breakfast', 'Lunch', 'Dinner'], true)) {
                throw new InvalidArgumentException('Choose breakfast, lunch or dinner.');
            }
            $guest = Database::run(
                "SELECT g.full_name, g.meal_plan FROM guests g
                 JOIN room_bookings rb ON rb.guest_id = g.id AND rb.status = 'active' WHERE g.id = ?",
                [$guestId]
            )->fetch();
            if (!$guest) {
                throw new InvalidArgumentException('The buffet is for checked-in residents only.');
            }
            $cost = in_array($meal, PLAN_MEALS[$guest['meal_plan']], true) ? 0 : BUFFET_PRICE;

            $db->beginTransaction();
            Kitchen::deduct(Kitchen::buffetIngredients(1));
            $invoiceId = Billing::invoiceForCharge($guestId);
            // The UNIQUE key (guest, meal, date) rejects a second collection of the same meal.
            Database::run(
                "INSERT INTO orders (guest_id, invoice_id, kind, meal_window, amount, served_on) VALUES (?, ?, 'buffet', ?, ?, CURDATE())",
                [$guestId, $invoiceId, $meal, $cost]
            );
            Billing::addItem($invoiceId, "Buffet $meal (not in meal plan)", $cost);
            $db->commit();
            flash('success', "{$guest['full_name']}: $meal served" . ($cost ? ', ' . money($cost) . ' charged to room.' : ' (included in meal plan).'));
        }
    } catch (InvalidArgumentException | RuntimeException $e) {
        if ($db->inTransaction()) {
            $db->rollBack();
        }
        $message = $e->getMessage();
        if ($e instanceof PDOException && $e->getCode() === '23000') {
            $message = 'This guest has already had that buffet meal today.';
        } elseif ($e instanceof PDOException) {
            $message = 'Database error - the order was not saved.';
        }
        flash('error', $message);
    }
    redirect('dining.php');
}

// =============================================================================
// SECTION 2: LOAD DATA FOR THE PAGE
// =============================================================================
$residents = Database::run(
    "SELECT g.id, g.full_name, g.meal_plan, s.code FROM room_bookings rb
     JOIN guests g ON g.id = rb.guest_id JOIN spaces s ON s.id = rb.space_id
     WHERE rb.status = 'active' ORDER BY s.code"
)->fetchAll();
$menu = Database::run('SELECT * FROM menu_items ORDER BY code')->fetchAll();
$today = Database::run(
    "SELECT o.kind, o.meal_window, o.amount, o.created_at, g.full_name, g.guest_type
     FROM orders o JOIN guests g ON g.id = o.guest_id
     WHERE o.served_on = CURDATE() ORDER BY o.created_at DESC LIMIT 15"
)->fetchAll();

$pageTitle = 'Dining: Restaurant & Buffet';
$activePage = 'dining.php';
require __DIR__ . '/includes/header.php';
?>
<div class="grid-2">
    <!-- ===================== A LA CARTE ORDER ===================== -->
    <section class="card">
        <h2>Restaurant order <small class="muted">(a la carte)</small></h2>
        <form method="post" class="validate" novalidate data-order-form>
            <?= csrf_field() ?>
            <input type="hidden" name="action" value="order">
            <fieldset class="toggle">
                <label><input type="radio" name="customer" value="day" checked data-show="#day-fields"> Day guest (pay now)</label>
                <label><input type="radio" name="customer" value="resident" data-show="#resident-fields" <?= $residents ? '' : 'disabled' ?>> Resident (charge to room)</label>
            </fieldset>
            <div id="day-fields" class="row">
                <label>Name <input type="text" name="day_name" required></label>
                <label>Phone <input type="tel" name="day_phone" required data-phone placeholder="0712345678"></label>
            </div>
            <div id="resident-fields" hidden>
                <label>Resident
                    <select name="guest_id" required>
                        <?php foreach ($residents as $r): ?>
                            <option value="<?= e($r['id']) ?>">Room <?= e($r['code']) ?> &ndash; <?= e($r['full_name']) ?></option>
                        <?php endforeach; ?>
                    </select>
                </label>
            </div>
            <table class="menu-table">
                <thead><tr><th>Dish</th><th class="num">Price</th><th>Qty</th></tr></thead>
                <tbody>
                <?php foreach ($menu as $m): ?>
                    <tr>
                        <td><?= e($m['code']) ?> &ndash; <?= e($m['name']) ?></td>
                        <td class="num"><?= money($m['price']) ?></td>
                        <td><input type="number" name="qty[<?= e($m['id']) ?>]" min="0" max="50" value="0" data-price="<?= e($m['price']) ?>"></td>
                    </tr>
                <?php endforeach; ?>
                </tbody>
                <tfoot><tr class="total"><td>Order total (before VAT)</td><td class="num" data-order-total>KES 0.00</td><td></td></tr></tfoot>
            </table>
            <button class="btn" type="submit">Send to kitchen</button>
        </form>
    </section>

    <section class="card">
        <!-- ===================== BUFFET ===================== -->
        <h2>Serve buffet <small class="muted">(Dining Hall, residents)</small></h2>
        <?php if (!$residents): ?>
            <p class="muted">No residents are checked in.</p>
        <?php else: ?>
            <form method="post" class="validate row" novalidate>
                <?= csrf_field() ?>
                <input type="hidden" name="action" value="buffet">
                <label>Resident
                    <select name="guest_id" required>
                        <?php foreach ($residents as $r): ?>
                            <option value="<?= e($r['id']) ?>"><?= e($r['code']) ?> &ndash; <?= e($r['full_name']) ?> (<?= e($r['meal_plan']) ?>)</option>
                        <?php endforeach; ?>
                    </select>
                </label>
                <label>Meal
                    <select name="meal_window"><option>Breakfast</option><option>Lunch</option><option>Dinner</option></select>
                </label>
                <button class="btn" type="submit">Serve</button>
            </form>
            <p class="hint">Meals outside the guest's plan cost <?= money(BUFFET_PRICE) ?>, charged to the room.</p>
        <?php endif; ?>

        <!-- ===================== TODAY'S SERVICE ===================== -->
        <h2>Served today</h2>
        <?php if (!$today): ?>
            <p class="muted">Nothing served yet today.</p>
        <?php else: ?>
            <table>
                <thead><tr><th>Time</th><th>Guest</th><th>Type</th><th class="num">Amount</th></tr></thead>
                <tbody>
                <?php foreach ($today as $o): ?>
                    <tr>
                        <td><?= e(date('H:i', strtotime($o['created_at']))) ?></td>
                        <td><?= e($o['full_name']) ?> <small class="muted"><?= e($o['guest_type']) ?></small></td>
                        <td><?= $o['kind'] === 'buffet' ? 'Buffet ' . e($o['meal_window']) : 'A la carte' ?></td>
                        <td class="num"><?= money($o['amount']) ?></td>
                    </tr>
                <?php endforeach; ?>
                </tbody>
            </table>
        <?php endif; ?>
    </section>
</div>
<?php require __DIR__ . '/includes/footer.php'; ?>
