<?php
/**
 * invoices.php - BILLS & RECEIPTS
 * ===============================
 * Without ?id=  : list of all invoices (filter open / paid).
 * With ?id=12   : one printable invoice with its line items, VAT and total,
 *                 plus a "Mark as paid" button.
 */
require_once __DIR__ . '/includes/bootstrap.php';
$user = require_login();

// =============================================================================
// SECTION 1: MARK AS PAID
// =============================================================================
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    verify_csrf();
    $invoiceId = (int) ($_POST['invoice_id'] ?? 0);
    // A room account can only be settled after check-out (more charges may come).
    $stillInHouse = Database::run("SELECT COUNT(*) FROM room_bookings WHERE invoice_id = ? AND status = 'active'", [$invoiceId])->fetchColumn();
    if ($stillInHouse) {
        flash('error', 'Check the guest out before settling the room account.');
    } else {
        Billing::markPaid($invoiceId);
        flash('success', 'Payment recorded.');
    }
    redirect('invoices.php?id=' . $invoiceId);
}

// =============================================================================
// SECTION 2: SINGLE INVOICE VIEW
// =============================================================================
$id = (int) ($_GET['id'] ?? 0);
if ($id) {
    $invoice = Database::run(
        'SELECT i.*, g.full_name, g.phone, g.guest_type, g.organisation
         FROM invoices i JOIN guests g ON g.id = i.guest_id WHERE i.id = ?',
        [$id]
    )->fetch();
    if (!$invoice) {
        flash('error', 'Invoice not found.');
        redirect('invoices.php');
    }
    $items = Database::run('SELECT * FROM invoice_items WHERE invoice_id = ? ORDER BY id', [$id])->fetchAll();
    $totals = Billing::totals($id);

    $pageTitle = 'Invoice INV-' . (1000 + $id);
    $activePage = 'invoices.php';
    require __DIR__ . '/includes/header.php';
    ?>
    <!-- ===================== PRINTABLE INVOICE ===================== -->
    <section class="card invoice">
        <div class="invoice-head">
            <div>
                <h2><?= e(APP_NAME) ?> &middot; <?= e($invoice['title']) ?></h2>
                <p><?= e($invoice['organisation'] ? $invoice['organisation'] . ' - ' : '') ?><?= e($invoice['full_name']) ?> &middot; <?= e($invoice['phone']) ?></p>
            </div>
            <div class="num">
                <strong>INV-<?= e(1000 + $id) ?></strong><br>
                <?= e(date('d M Y H:i', strtotime($invoice['created_at']))) ?><br>
                <span class="badge <?= $invoice['status'] === 'paid' ? 'success' : 'warning' ?>"><?= e(strtoupper($invoice['status'])) ?></span>
            </div>
        </div>
        <table>
            <thead><tr><th>Description</th><th class="num">Amount</th></tr></thead>
            <tbody>
            <?php foreach ($items as $it): ?>
                <tr><td><?= e($it['description']) ?></td><td class="num"><?= money($it['amount']) ?></td></tr>
            <?php endforeach; ?>
            </tbody>
            <tfoot>
                <tr><td>Subtotal</td><td class="num"><?= money($totals['subtotal']) ?></td></tr>
                <tr><td>VAT <?= VAT_RATE * 100 ?>%</td><td class="num"><?= money($totals['vat']) ?></td></tr>
                <tr class="total"><td>TOTAL</td><td class="num"><?= money($totals['total']) ?></td></tr>
            </tfoot>
        </table>
        <div class="no-print actions">
            <a class="btn btn-light" href="invoices.php">&larr; All invoices</a>
            <button class="btn btn-light" type="button" data-print>Print</button>
            <?php if ($invoice['status'] === 'open'): ?>
                <form method="post" data-confirm="Record full payment of <?= e(money($totals['total'])) ?>?">
                    <?= csrf_field() ?>
                    <input type="hidden" name="invoice_id" value="<?= e($id) ?>">
                    <button class="btn" type="submit">Mark as paid</button>
                </form>
            <?php endif; ?>
        </div>
    </section>
    <?php
    require __DIR__ . '/includes/footer.php';
    exit;
}

// =============================================================================
// SECTION 3: INVOICE LIST
// =============================================================================
$status = in_array($_GET['status'] ?? '', ['open', 'paid'], true) ? $_GET['status'] : null;
$invoices = Database::run(
    'SELECT i.id, i.title, i.status, i.created_at, g.full_name, COALESCE(SUM(ii.amount), 0) AS subtotal
     FROM invoices i JOIN guests g ON g.id = i.guest_id LEFT JOIN invoice_items ii ON ii.invoice_id = i.id
     WHERE (? IS NULL OR i.status = ?)
     GROUP BY i.id ORDER BY i.created_at DESC LIMIT 50',
    [$status, $status]
)->fetchAll();

$pageTitle = 'Invoices';
$activePage = 'invoices.php';
require __DIR__ . '/includes/header.php';
?>
<section class="card">
    <!-- ===================== FILTER + SEARCH ===================== -->
    <div class="filters">
        <a class="btn btn-small <?= $status === null ? '' : 'btn-light' ?>" href="invoices.php">All</a>
        <a class="btn btn-small <?= $status === 'open' ? '' : 'btn-light' ?>" href="?status=open">Open</a>
        <a class="btn btn-small <?= $status === 'paid' ? '' : 'btn-light' ?>" href="?status=paid">Paid</a>
        <input type="search" placeholder="Search by guest name..." data-table-filter="#invoice-table" aria-label="Search invoices">
    </div>
    <?php if (!$invoices): ?>
        <p class="muted">No invoices yet.</p>
    <?php else: ?>
        <table id="invoice-table">
            <thead><tr><th>No.</th><th>Guest</th><th>Type</th><th>Date</th><th class="num">Total incl. VAT</th><th>Status</th></tr></thead>
            <tbody>
            <?php foreach ($invoices as $inv): ?>
                <tr data-href="invoices.php?id=<?= e($inv['id']) ?>" class="clickable">
                    <td><a href="invoices.php?id=<?= e($inv['id']) ?>">INV-<?= e(1000 + $inv['id']) ?></a></td>
                    <td><?= e($inv['full_name']) ?></td>
                    <td><?= e($inv['title']) ?></td>
                    <td><?= e(date('d M H:i', strtotime($inv['created_at']))) ?></td>
                    <td class="num"><?= money($inv['subtotal'] * (1 + VAT_RATE)) ?></td>
                    <td><span class="badge <?= $inv['status'] === 'paid' ? 'success' : 'warning' ?>"><?= e(ucfirst($inv['status'])) ?></span></td>
                </tr>
            <?php endforeach; ?>
            </tbody>
        </table>
    <?php endif; ?>
</section>
<?php require __DIR__ . '/includes/footer.php'; ?>
