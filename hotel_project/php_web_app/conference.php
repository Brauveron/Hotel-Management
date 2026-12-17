<?php
/**
 * conference.php - CONFERENCE HALLS
 * =================================
 * Corporate groups hire a hall by the hour, with optional equipment and
 * catering (tea breaks + buffet lunch per attendee). The hall must be big
 * enough for the group and free.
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
        // ------------------------------------------------------------ NEW BOOKING
        if ($action === 'book') {
            $organisation = input_text('organisation', 'Organisation');
            $contact      = input_text('contact', 'Contact person');
            $phone        = input_phone('phone');
            $attendees    = input_int('attendees', 'Attendees');
            $hallId       = input_int('space_id', 'Hall');
            $hours        = input_int('hours', 'Hours');
            $equipment    = array_values(array_intersect((array) ($_POST['extras'] ?? []), array_keys(ConferenceRoom::EQUIPMENT_FEES)));
            $catering     = isset($_POST['catering']);

            $db->beginTransaction();
            $hall = Database::run("SELECT * FROM spaces WHERE id = ? AND type = 'conference' FOR UPDATE", [$hallId])->fetch();
            if (!$hall) {
                throw new InvalidArgumentException('Choose a conference hall.');
            }
            if ($attendees > $hall['capacity']) {
                throw new InvalidArgumentException("{$hall['name']} holds {$hall['capacity']} people; your group has $attendees.");
            }
            if ($hall['status'] !== 'available') {
                throw new InvalidArgumentException("{$hall['name']} is already booked.");
            }

            $hallCost  = Space::fromRow($hall)->calculateCost($hours, $equipment);   // ConferenceRoom pricing
            $guestId   = Billing::createGuest($contact, $phone, 'corporate', null, null, $organisation);
            $invoiceId = Billing::createInvoice($guestId, 'Conference Account');
            $extras    = $equipment ? ' + ' . implode(', ', $equipment) : '';
            Billing::addItem($invoiceId, "{$hall['name']} x $hours hr(s)$extras", $hallCost);
            if ($catering) {
                Billing::addItem($invoiceId, "Catering: $attendees pax x " . money(CATERING_PER_HEAD), $attendees * CATERING_PER_HEAD);
            }
            Database::run(
                'INSERT INTO conference_bookings (guest_id, space_id, invoice_id, attendees, hours, equipment, catering)
                 VALUES (?, ?, ?, ?, ?, ?, ?)',
                [$guestId, $hallId, $invoiceId, $attendees, $hours, implode(', ', $equipment), (int) $catering]
            );
            Database::run("UPDATE spaces SET status = 'occupied' WHERE id = ?", [$hallId]);
            $db->commit();
            flash('success', "{$hall['name']} booked for $organisation.");
            redirect('invoices.php?id=' . $invoiceId);

        // ------------------------------------------------------------ END EVENT
        } elseif ($action === 'end') {
            $bookingId = input_int('booking_id', 'Booking');
            $db->beginTransaction();
            $booking = Database::run("SELECT * FROM conference_bookings WHERE id = ? AND status = 'active' FOR UPDATE", [$bookingId])->fetch();
            if (!$booking) {
                throw new InvalidArgumentException('That event is not active.');
            }
            Database::run("UPDATE conference_bookings SET status = 'completed' WHERE id = ?", [$bookingId]);
            Database::run("UPDATE spaces SET status = 'available' WHERE id = ?", [$booking['space_id']]);
            $db->commit();
            flash('success', 'Event closed and hall released.');
        }
    } catch (InvalidArgumentException | RuntimeException $e) {
        if ($db->inTransaction()) {
            $db->rollBack();
        }
        flash('error', $e instanceof PDOException ? 'Database error - nothing was saved.' : $e->getMessage());
    }
    redirect('conference.php');
}

// =============================================================================
// SECTION 2: LOAD DATA FOR THE PAGE
// =============================================================================
$halls = Database::run("SELECT * FROM spaces WHERE type = 'conference' ORDER BY code")->fetchAll();
$events = Database::run(
    "SELECT cb.*, g.organisation, g.full_name, s.name AS hall
     FROM conference_bookings cb JOIN guests g ON g.id = cb.guest_id JOIN spaces s ON s.id = cb.space_id
     ORDER BY cb.status, cb.created_at DESC LIMIT 20"
)->fetchAll();

$pageTitle = 'Conference Halls';
$activePage = 'conference.php';
require __DIR__ . '/includes/header.php';
?>
<div class="grid-2">
    <!-- ===================== BOOKING FORM ===================== -->
    <section class="card">
        <h2>Book a hall for a group</h2>
        <form method="post" class="validate" novalidate data-quote="space" data-catering="<?= CATERING_PER_HEAD ?>">
            <?= csrf_field() ?>
            <input type="hidden" name="action" value="book">
            <label>Organisation <input type="text" name="organisation" required maxlength="120"></label>
            <div class="row">
                <label>Contact person <input type="text" name="contact" required></label>
                <label>Phone <input type="tel" name="phone" required data-phone placeholder="0712345678"></label>
            </div>
            <div class="row">
                <label>Hall
                    <select name="space_id" required data-quote-id>
                        <option value="">-- choose --</option>
                        <?php foreach ($halls as $h): ?>
                            <option value="<?= e($h['id']) ?>" data-capacity="<?= e($h['capacity']) ?>" <?= $h['status'] !== 'available' ? 'disabled' : '' ?>>
                                <?= e($h['name']) ?> (<?= e($h['capacity']) ?> pax, <?= money($h['base_rate']) ?>/hr)<?= $h['status'] !== 'available' ? ' - booked' : '' ?>
                            </option>
                        <?php endforeach; ?>
                    </select>
                </label>
                <label>Attendees <input type="number" name="attendees" min="1" required data-attendees></label>
                <label>Hours <input type="number" name="hours" min="1" max="24" value="4" required data-quote-units></label>
            </div>
            <fieldset class="checks">
                <legend>Equipment</legend>
                <?php foreach (ConferenceRoom::EQUIPMENT_FEES as $name => $fee): ?>
                    <label><input type="checkbox" name="extras[]" value="<?= e($name) ?>" data-quote-extra> <?= e(ucwords($name)) ?> (<?= money($fee) ?>)</label>
                <?php endforeach; ?>
                <label><input type="checkbox" name="catering" checked data-catering-box> Catering (<?= money(CATERING_PER_HEAD) ?> per person)</label>
            </fieldset>
            <p class="quote" aria-live="polite">Choose a hall to see the price.</p>
            <button class="btn" type="submit">Book hall</button>
        </form>
    </section>

    <!-- ===================== EVENTS LIST ===================== -->
    <section class="card">
        <h2>Events</h2>
        <?php if (!$events): ?>
            <p class="muted">No conference bookings yet.</p>
        <?php else: ?>
            <table>
                <thead><tr><th>Group</th><th>Hall</th><th>Pax</th><th>Hrs</th><th></th></tr></thead>
                <tbody>
                <?php foreach ($events as $ev): ?>
                    <tr>
                        <td><?= e($ev['organisation']) ?><br><small class="muted"><?= e($ev['full_name']) ?></small></td>
                        <td><?= e($ev['hall']) ?></td>
                        <td><?= e($ev['attendees']) ?></td>
                        <td><?= e($ev['hours']) ?></td>
                        <td><div class="actions">
                            <a class="btn btn-small btn-light" href="invoices.php?id=<?= e($ev['invoice_id']) ?>">Bill</a>
                            <?php if ($ev['status'] === 'active'): ?>
                                <form method="post" data-confirm="Close this event and free the hall?">
                                    <?= csrf_field() ?>
                                    <input type="hidden" name="action" value="end">
                                    <input type="hidden" name="booking_id" value="<?= e($ev['id']) ?>">
                                    <button class="btn btn-small btn-danger" type="submit">End event</button>
                                </form>
                            <?php else: ?>
                                <span class="badge">Completed</span>
                            <?php endif; ?>
                        </div></td>
                    </tr>
                <?php endforeach; ?>
                </tbody>
            </table>
        <?php endif; ?>
    </section>
</div>
<?php require __DIR__ . '/includes/footer.php'; ?>
