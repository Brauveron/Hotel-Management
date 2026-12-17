<?php
/**
 * rooms.php - ROOMS & STAYS
 * =========================
 * - See every room and its status.
 * - CHECK IN a resident guest (creates guest + Room Account invoice + booking).
 * - CHECK OUT a guest (frees the room, opens the final bill).
 * - MANAGERS can change a room's nightly rate.
 */
require_once __DIR__ . '/includes/bootstrap.php';
$user = require_login();
$db = Database::get();

// =============================================================================
// SECTION 1: HANDLE FORM SUBMISSIONS
// =============================================================================
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    verify_csrf();
    $action = $_POST['action'] ?? '';
    try {
        // ---------------------------------------------------------------- CHECK IN
        if ($action === 'check_in') {
            $name     = input_text('full_name', 'Guest name');
            $phone    = input_phone('phone');
            $idNumber = input_text('id_number', 'ID / Passport number');
            $plan     = input_text('meal_plan', 'Meal plan');
            $spaceId  = input_int('space_id', 'Room');
            $nights   = input_int('nights', 'Nights');
            if (!in_array($plan, ['Room Only', 'Bed & Breakfast', 'Half Board', 'Full Board'], true)) {
                throw new InvalidArgumentException('Choose a valid meal plan.');
            }

            $db->beginTransaction();
            // Lock the room row so two receptionists cannot give away the same room.
            $room = Database::run('SELECT * FROM spaces WHERE id = ? FOR UPDATE', [$spaceId])->fetch();
            if (!$room || $room['type'] === 'conference') {
                throw new InvalidArgumentException('Choose a bedroom.');
            }
            if ($room['status'] !== 'available') {
                throw new InvalidArgumentException("Room {$room['code']} is already occupied.");
            }
            $cost = Space::fromRow($room)->calculateCost($nights);           // polymorphic pricing

            $guestId   = Billing::createGuest($name, $phone, 'resident', $idNumber, $plan);
            $invoiceId = Billing::createInvoice($guestId, 'Room Account');
            Billing::addItem($invoiceId, "{$room['name']} x $nights night(s) [$plan]", $cost);
            Database::run(
                'INSERT INTO room_bookings (guest_id, space_id, invoice_id, nights, room_cost) VALUES (?, ?, ?, ?, ?)',
                [$guestId, $spaceId, $invoiceId, $nights, $cost]
            );
            Database::run("UPDATE spaces SET status = 'occupied' WHERE id = ?", [$spaceId]);
            $db->commit();
            flash('success', "$name checked in to {$room['code']} for $nights night(s). Room charge " . money($cost) . '.');

        // ---------------------------------------------------------------- CHECK OUT
        } elseif ($action === 'check_out') {
            $bookingId = input_int('booking_id', 'Booking');
            $db->beginTransaction();
            $booking = Database::run(
                "SELECT * FROM room_bookings WHERE id = ? AND status = 'active' FOR UPDATE",
                [$bookingId]
            )->fetch();
            if (!$booking) {
                throw new InvalidArgumentException('That stay is not active.');
            }
            Database::run("UPDATE room_bookings SET status = 'completed', check_out_at = NOW() WHERE id = ?", [$bookingId]);
            Database::run("UPDATE spaces SET status = 'available' WHERE id = ?", [$booking['space_id']]);
            $db->commit();
            flash('success', 'Guest checked out. Please settle the final bill below.');
            redirect('invoices.php?id=' . $booking['invoice_id']);

        // ---------------------------------------------------------------- RATE (MANAGER)
        } elseif ($action === 'update_rate') {
            require_manager();
            $spaceId = input_int('space_id', 'Room');
            $rate = input_number('base_rate', 'Rate');
            Database::run('UPDATE spaces SET base_rate = ? WHERE id = ?', [$rate, $spaceId]);
            flash('success', 'Rate updated to ' . money($rate) . '.');
        }
    } catch (InvalidArgumentException $e) {
        if ($db->inTransaction()) {
            $db->rollBack();          // undo anything half-done
        }
        flash('error', $e->getMessage());
    }
    redirect('rooms.php');            // Post/Redirect/Get: refresh never re-submits
}

// =============================================================================
// SECTION 2: LOAD DATA FOR THE PAGE
// =============================================================================
$spaces = Database::run("SELECT * FROM spaces ORDER BY type = 'conference', code")->fetchAll();
$stays = Database::run(
    "SELECT rb.id, rb.nights, rb.check_in_at, rb.invoice_id, g.full_name, g.phone, g.meal_plan, s.code
     FROM room_bookings rb JOIN guests g ON g.id = rb.guest_id JOIN spaces s ON s.id = rb.space_id
     WHERE rb.status = 'active' ORDER BY s.code"
)->fetchAll();

$pageTitle = 'Rooms & Stays';
$activePage = 'rooms.php';
require __DIR__ . '/includes/header.php';
?>
<!-- ===================== ROOM STATUS BOARD ===================== -->
<section class="room-board">
    <?php foreach ($spaces as $s): $space = Space::fromRow($s); ?>
        <div class="room-tile <?= e($s['status']) ?>">
            <strong><?= e($s['code']) ?></strong>
            <span><?= e(ucfirst($s['type'])) ?> &middot; <?= e($s['capacity']) ?> pax</span>
            <span><?= money($s['base_rate']) ?>/<?= $space->unitLabel() ?></span>
            <em><?= e(ucfirst($s['status'])) ?></em>
        </div>
    <?php endforeach; ?>
</section>

<div class="grid-2">
    <!-- ===================== CHECK-IN FORM ===================== -->
    <section class="card">
        <h2>Check in a resident guest</h2>
        <form method="post" class="validate" novalidate data-quote="space">
            <?= csrf_field() ?>
            <input type="hidden" name="action" value="check_in">
            <label>Full name <input type="text" name="full_name" required maxlength="100"></label>
            <label>Phone <input type="tel" name="phone" required data-phone placeholder="0712345678"></label>
            <label>ID / Passport no. <input type="text" name="id_number" required maxlength="30"></label>
            <label>Meal plan
                <select name="meal_plan" required>
                    <option>Room Only</option><option selected>Bed &amp; Breakfast</option>
                    <option>Half Board</option><option>Full Board</option>
                </select>
            </label>
            <div class="row">
                <label>Room
                    <select name="space_id" required data-quote-id>
                        <option value="">-- choose --</option>
                        <?php foreach ($spaces as $s): if ($s['type'] !== 'conference' && $s['status'] === 'available'): ?>
                            <option value="<?= e($s['id']) ?>"><?= e($s['name']) ?> (<?= money($s['base_rate']) ?>)</option>
                        <?php endif; endforeach; ?>
                    </select>
                </label>
                <label>Nights <input type="number" name="nights" min="1" max="60" value="1" required data-quote-units></label>
            </div>
            <p class="quote" aria-live="polite">Choose a room to see the price.</p>
            <button class="btn" type="submit">Check in</button>
        </form>
    </section>

    <!-- ===================== CURRENT STAYS ===================== -->
    <section class="card">
        <h2>Current stays</h2>
        <?php if (!$stays): ?>
            <p class="muted">No guests are checked in.</p>
        <?php else: ?>
            <table>
                <thead><tr><th>Room</th><th>Guest</th><th>Plan</th><th>Nights</th><th></th></tr></thead>
                <tbody>
                <?php foreach ($stays as $st): ?>
                    <tr>
                        <td><?= e($st['code']) ?></td>
                        <td><?= e($st['full_name']) ?><br><small class="muted"><?= e($st['phone']) ?></small></td>
                        <td><?= e($st['meal_plan']) ?></td>
                        <td><?= e($st['nights']) ?></td>
                        <td><div class="actions">
                            <a class="btn btn-small btn-light" href="invoices.php?id=<?= e($st['invoice_id']) ?>">Bill</a>
                            <form method="post" data-confirm="Check out <?= e($st['full_name']) ?> from <?= e($st['code']) ?>?">
                                <?= csrf_field() ?>
                                <input type="hidden" name="action" value="check_out">
                                <input type="hidden" name="booking_id" value="<?= e($st['id']) ?>">
                                <button class="btn btn-small btn-danger" type="submit">Check out</button>
                            </form>
                        </div></td>
                    </tr>
                <?php endforeach; ?>
                </tbody>
            </table>
        <?php endif; ?>

        <?php if (Auth::isManager()): ?>
            <!-- ===================== RATE CHANGE (MANAGER ONLY) ===================== -->
            <h2>Change a rate <small class="badge manager">Manager</small></h2>
            <form method="post" class="validate row" novalidate>
                <?= csrf_field() ?>
                <input type="hidden" name="action" value="update_rate">
                <label>Room / hall
                    <select name="space_id" required>
                        <?php foreach ($spaces as $s): ?>
                            <option value="<?= e($s['id']) ?>"><?= e($s['code']) ?> &ndash; <?= money($s['base_rate']) ?></option>
                        <?php endforeach; ?>
                    </select>
                </label>
                <label>New rate (KES) <input type="number" name="base_rate" min="1" step="50" required></label>
                <button class="btn" type="submit">Update</button>
            </form>
        <?php endif; ?>
    </section>
</div>
<?php require __DIR__ . '/includes/footer.php'; ?>
