<?php
/**
 * transport.php - VEHICLES & EXCURSIONS
 * =====================================
 * Book a hotel car, safari van or bus for a guest trip (game drive, hike,
 * team-building resort, airport). Each vehicle type prices trips its own way
 * (see classes/Vehicle.php). Residents can charge trips to their room.
 * The utility pickup is for stock runs only and cannot be booked here.
 */
require_once __DIR__ . '/includes/bootstrap.php';
$user = require_login();
$db = Database::get();

const DESTINATIONS = ['Nairobi National Park', 'Ngong Hills Hike', 'Lake Naivasha',
                      'Team Building Resort', 'Airport Transfer', 'Town Drop-off'];

// =============================================================================
// SECTION 1: HANDLE FORM SUBMISSIONS
// =============================================================================
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    verify_csrf();
    $action = $_POST['action'] ?? '';
    try {
        // ------------------------------------------------------------ BOOK TRIP
        if ($action === 'book') {
            $vehicleId   = input_int('vehicle_id', 'Vehicle');
            $destination = input_text('destination', 'Destination');
            $passengers  = input_int('passengers', 'Passengers');
            $km          = input_number('distance_km', 'Distance');
            $days        = input_int('days', 'Days');
            if (!in_array($destination, DESTINATIONS, true)) {
                throw new InvalidArgumentException('Choose a destination from the list.');
            }

            $db->beginTransaction();
            $row = Database::run('SELECT * FROM vehicles WHERE id = ? FOR UPDATE', [$vehicleId])->fetch();
            if (!$row) {
                throw new InvalidArgumentException('Unknown vehicle.');
            }
            $vehicle = Vehicle::fromRow($row);
            if (!$vehicle->carriesGuests()) {
                throw new InvalidArgumentException("{$row['plate']} is the utility pickup and cannot carry guests.");
            }
            if ($row['status'] !== 'available') {
                throw new InvalidArgumentException("{$row['plate']} is already out on a trip.");
            }
            if ($passengers > $row['capacity']) {
                throw new InvalidArgumentException("{$row['model']} seats {$row['capacity']}, not $passengers.");
            }

            if (($_POST['customer'] ?? '') === 'resident') {
                $guestId = input_int('guest_id', 'Resident');
            } else {
                $guestId = Billing::createGuest(input_text('day_name', 'Guest name'), input_phone('day_phone'), 'day');
            }
            $cost = $vehicle->calculateTripCost($km, $days, $passengers);   // polymorphic pricing
            $invoiceId = Billing::invoiceForCharge($guestId);
            Billing::addItem($invoiceId, "Transport: {$row['model']} {$row['plate']} to $destination ($passengers pax, $days day(s))", $cost);
            Database::run(
                'INSERT INTO trips (guest_id, vehicle_id, invoice_id, destination, passengers, distance_km, days, cost)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                [$guestId, $vehicleId, $invoiceId, $destination, $passengers, $km, $days, $cost]
            );
            Database::run("UPDATE vehicles SET status = 'on_trip' WHERE id = ?", [$vehicleId]);
            $db->commit();
            flash('success', "Trip booked: " . money($cost) . " + VAT.");

        // ------------------------------------------------------------ VEHICLE RETURNED
        } elseif ($action === 'return') {
            $tripId = input_int('trip_id', 'Trip');
            $db->beginTransaction();
            $trip = Database::run("SELECT * FROM trips WHERE id = ? AND status = 'active' FOR UPDATE", [$tripId])->fetch();
            if (!$trip) {
                throw new InvalidArgumentException('That trip is not active.');
            }
            Database::run("UPDATE trips SET status = 'completed' WHERE id = ?", [$tripId]);
            Database::run("UPDATE vehicles SET status = 'available' WHERE id = ?", [$trip['vehicle_id']]);
            $db->commit();
            flash('success', 'Vehicle is back at base.');
        }
    } catch (InvalidArgumentException | RuntimeException $e) {
        if ($db->inTransaction()) {
            $db->rollBack();
        }
        flash('error', $e instanceof PDOException ? 'Database error - nothing was saved.' : $e->getMessage());
    }
    redirect('transport.php');
}

// =============================================================================
// SECTION 2: LOAD DATA FOR THE PAGE
// =============================================================================
$fleet = Database::run('SELECT * FROM vehicles ORDER BY capacity')->fetchAll();
$residents = Database::run(
    "SELECT g.id, g.full_name, s.code FROM room_bookings rb
     JOIN guests g ON g.id = rb.guest_id JOIN spaces s ON s.id = rb.space_id
     WHERE rb.status = 'active' ORDER BY s.code"
)->fetchAll();
$trips = Database::run(
    "SELECT t.*, v.plate, v.model, g.full_name FROM trips t
     JOIN vehicles v ON v.id = t.vehicle_id JOIN guests g ON g.id = t.guest_id
     ORDER BY t.status, t.created_at DESC LIMIT 20"
)->fetchAll();

$pageTitle = 'Transport & Excursions';
$activePage = 'transport.php';
require __DIR__ . '/includes/header.php';
?>
<!-- ===================== FLEET STATUS ===================== -->
<section class="room-board">
    <?php foreach ($fleet as $v): ?>
        <div class="room-tile <?= $v['status'] === 'available' ? 'available' : 'occupied' ?>">
            <strong><?= e($v['plate']) ?></strong>
            <span><?= e($v['model']) ?></span>
            <span><?= e($v['capacity']) ?> seats &middot; <?= money($v['rate_per_km']) ?>/km</span>
            <em><?= $v['type'] === 'utility' ? 'Stock runs only' : e(ucwords(str_replace('_', ' ', $v['status']))) ?></em>
        </div>
    <?php endforeach; ?>
</section>

<div class="grid-2">
    <!-- ===================== TRIP BOOKING FORM ===================== -->
    <section class="card">
        <h2>Book a trip</h2>
        <form method="post" class="validate" novalidate data-quote="vehicle">
            <?= csrf_field() ?>
            <input type="hidden" name="action" value="book">
            <fieldset class="toggle">
                <label><input type="radio" name="customer" value="day" checked data-show="#t-day"> Day guest (pay now)</label>
                <label><input type="radio" name="customer" value="resident" data-show="#t-resident" <?= $residents ? '' : 'disabled' ?>> Resident (charge to room)</label>
            </fieldset>
            <div id="t-day" class="row">
                <label>Name <input type="text" name="day_name" required></label>
                <label>Phone <input type="tel" name="day_phone" required data-phone placeholder="0712345678"></label>
            </div>
            <div id="t-resident" hidden>
                <label>Resident
                    <select name="guest_id" required>
                        <?php foreach ($residents as $r): ?>
                            <option value="<?= e($r['id']) ?>">Room <?= e($r['code']) ?> &ndash; <?= e($r['full_name']) ?></option>
                        <?php endforeach; ?>
                    </select>
                </label>
            </div>
            <div class="row">
                <label>Vehicle
                    <select name="vehicle_id" required data-quote-id>
                        <option value="">-- choose --</option>
                        <?php foreach ($fleet as $v): if ($v['type'] !== 'utility'): ?>
                            <option value="<?= e($v['id']) ?>" data-capacity="<?= e($v['capacity']) ?>" <?= $v['status'] !== 'available' ? 'disabled' : '' ?>>
                                <?= e($v['model']) ?> <?= e($v['plate']) ?> (<?= e($v['capacity']) ?> seats)<?= $v['status'] !== 'available' ? ' - on trip' : '' ?>
                            </option>
                        <?php endif; endforeach; ?>
                    </select>
                </label>
                <label>Destination
                    <select name="destination" required>
                        <?php foreach (DESTINATIONS as $d): ?><option><?= e($d) ?></option><?php endforeach; ?>
                    </select>
                </label>
            </div>
            <div class="row">
                <label>Passengers <input type="number" name="passengers" min="1" value="1" required data-quote-passengers></label>
                <label>Distance one way (km) <input type="number" name="distance_km" min="1" step="0.5" value="20" required data-quote-km></label>
                <label>Days <input type="number" name="days" min="1" max="14" value="1" required data-quote-days></label>
            </div>
            <p class="quote" aria-live="polite">Choose a vehicle to see the price.</p>
            <button class="btn" type="submit">Book trip</button>
        </form>
    </section>

    <!-- ===================== TRIPS LIST ===================== -->
    <section class="card">
        <h2>Trips</h2>
        <?php if (!$trips): ?>
            <p class="muted">No trips booked yet.</p>
        <?php else: ?>
            <table>
                <thead><tr><th>Vehicle</th><th>Guest / destination</th><th class="num">Cost</th><th></th></tr></thead>
                <tbody>
                <?php foreach ($trips as $t): ?>
                    <tr>
                        <td><?= e($t['plate']) ?></td>
                        <td><?= e($t['full_name']) ?><br><small class="muted"><?= e($t['destination']) ?>, <?= e($t['passengers']) ?> pax</small></td>
                        <td class="num"><?= money($t['cost']) ?></td>
                        <td>
                            <?php if ($t['status'] === 'active'): ?>
                                <form method="post" data-confirm="Mark <?= e($t['plate']) ?> as returned?">
                                    <?= csrf_field() ?>
                                    <input type="hidden" name="action" value="return">
                                    <input type="hidden" name="trip_id" value="<?= e($t['id']) ?>">
                                    <button class="btn btn-small" type="submit">Returned</button>
                                </form>
                            <?php else: ?>
                                <span class="badge">Done</span>
                            <?php endif; ?>
                        </td>
                    </tr>
                <?php endforeach; ?>
                </tbody>
            </table>
        <?php endif; ?>
    </section>
</div>
<?php require __DIR__ . '/includes/footer.php'; ?>
