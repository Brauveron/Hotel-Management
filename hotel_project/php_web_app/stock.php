<?php
/**
 * stock.php - KITCHEN STOCK & REPLENISHMENT
 * =========================================
 * Everyone can see stock levels (low items are highlighted).
 * MANAGERS can re-order, choosing HOW the goods arrive:
 *   - Supplier delivery : the supplier brings it and charges a delivery fee
 *                         (normal, planned orders - most stock).
 *   - Hotel pickup      : our utility pickup fetches it from the market
 *                         (urgent top-ups). The pickup is "out" until the
 *                         goods are received.
 * Receiving an order adds the quantities to stock.
 */
require_once __DIR__ . '/includes/bootstrap.php';
$user = require_login();
$db = Database::get();

// =============================================================================
// SECTION 1: HANDLE FORM SUBMISSIONS (manager only)
// =============================================================================
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    verify_csrf();
    $user = require_manager();
    $action = $_POST['action'] ?? '';
    try {
        // ------------------------------------------------------------ NEW ORDER
        if ($action === 'order') {
            $supplierId = input_int('supplier_id', 'Supplier');
            $method = ($_POST['method'] ?? '') === 'pickup' ? 'pickup' : 'supplier';
            $items = [];
            foreach ((array) ($_POST['qty'] ?? []) as $stockId => $qty) {
                $qty = (float) $qty;
                if ($qty < 0) {
                    throw new InvalidArgumentException('Quantities cannot be negative.');
                }
                if ($qty > 0) {
                    $items[(int) $stockId] = $qty;
                }
            }
            if (!$items) {
                throw new InvalidArgumentException('Enter a quantity for at least one item.');
            }

            $db->beginTransaction();
            $supplier = Database::run('SELECT * FROM suppliers WHERE id = ?', [$supplierId])->fetch();
            if (!$supplier) {
                throw new InvalidArgumentException('Unknown supplier.');
            }
            // Cost of the goods themselves.
            $goods = 0;
            foreach ($items as $stockId => $qty) {
                $goods += $qty * Database::run('SELECT unit_cost FROM stock_items WHERE id = ?', [$stockId])->fetchColumn();
            }
            // Plus the cost of getting them here - depends on the method.
            $vehicleId = null;
            $km = null;
            if ($method === 'pickup') {
                $km = input_number('distance_km', 'Distance to market');
                $pickup = Database::run("SELECT * FROM vehicles WHERE type = 'utility' FOR UPDATE")->fetch();
                if ($pickup['status'] !== 'available') {
                    throw new InvalidArgumentException('The pickup is already out. Receive its current order first.');
                }
                $vehicleId = $pickup['id'];
                $transport = Vehicle::fromRow($pickup)->calculateTripCost($km);
                Database::run("UPDATE vehicles SET status = 'on_trip' WHERE id = ?", [$vehicleId]);
            } else {
                $transport = (float) $supplier['delivery_fee'];
            }

            Database::run(
                'INSERT INTO restock_orders (supplier_id, method, vehicle_id, distance_km, total_cost, created_by) VALUES (?, ?, ?, ?, ?, ?)',
                [$supplierId, $method, $vehicleId, $km, $goods + $transport, $user['id']]
            );
            $orderId = (int) $db->lastInsertId();
            foreach ($items as $stockId => $qty) {
                Database::run('INSERT INTO restock_items (order_id, stock_item_id, qty) VALUES (?, ?, ?)', [$orderId, $stockId, $qty]);
            }
            $db->commit();
            flash('success', "Order PO-$orderId placed: " . money($goods + $transport) . '.');

        // ------------------------------------------------------------ RECEIVE ORDER
        } elseif ($action === 'receive') {
            $orderId = input_int('order_id', 'Order');
            $db->beginTransaction();
            $order = Database::run("SELECT * FROM restock_orders WHERE id = ? AND status = 'pending' FOR UPDATE", [$orderId])->fetch();
            if (!$order) {
                throw new InvalidArgumentException('That order is not pending.');
            }
            Database::run(
                'UPDATE stock_items s JOIN restock_items r ON r.stock_item_id = s.id
                 SET s.quantity = s.quantity + r.qty WHERE r.order_id = ?',
                [$orderId]
            );
            Database::run("UPDATE restock_orders SET status = 'delivered' WHERE id = ?", [$orderId]);
            if ($order['vehicle_id']) {
                Database::run("UPDATE vehicles SET status = 'available' WHERE id = ?", [$order['vehicle_id']]);
            }
            $db->commit();
            flash('success', "PO-$orderId received into stock.");
        }
    } catch (InvalidArgumentException | RuntimeException $e) {
        if ($db->inTransaction()) {
            $db->rollBack();
        }
        flash('error', $e instanceof PDOException ? 'Database error - nothing was saved.' : $e->getMessage());
    }
    redirect('stock.php');
}

// =============================================================================
// SECTION 2: LOAD DATA FOR THE PAGE
// =============================================================================
$stock = Database::run('SELECT * FROM stock_items ORDER BY name')->fetchAll();
$suppliers = Database::run('SELECT * FROM suppliers ORDER BY code')->fetchAll();
$orders = Database::run(
    "SELECT o.*, s.name AS supplier,
            (SELECT GROUP_CONCAT(CONCAT(si.name, ' ', 0 + ri.qty, si.unit) SEPARATOR ', ')
             FROM restock_items ri JOIN stock_items si ON si.id = ri.stock_item_id WHERE ri.order_id = o.id) AS items
     FROM restock_orders o JOIN suppliers s ON s.id = o.supplier_id
     ORDER BY o.status DESC, o.created_at DESC LIMIT 20"
)->fetchAll();

$pageTitle = 'Kitchen Stock';
$activePage = 'stock.php';
require __DIR__ . '/includes/header.php';
?>
<div class="grid-2">
    <!-- ===================== STOCK LEVELS ===================== -->
    <section class="card">
        <h2>Stock levels</h2>
        <form method="post" class="validate" novalidate id="restock-form">
            <?= csrf_field() ?>
            <input type="hidden" name="action" value="order">
            <table>
                <thead><tr><th>Item</th><th class="num">In stock</th><th class="num">Re-order at</th><?php if (Auth::isManager()): ?><th>Order qty</th><?php endif; ?></tr></thead>
                <tbody>
                <?php foreach ($stock as $s): $low = $s['quantity'] <= $s['reorder_level']; ?>
                    <tr class="<?= $low ? 'low' : '' ?>">
                        <td><?= e($s['name']) ?> <?= $low ? '<span class="badge warning">LOW</span>' : '' ?></td>
                        <td class="num"><?= e(0 + $s['quantity']) ?> <?= e($s['unit']) ?></td>
                        <td class="num"><?= e(0 + $s['reorder_level']) ?></td>
                        <?php if (Auth::isManager()): ?>
                            <td><input type="number" name="qty[<?= e($s['id']) ?>]" min="0" step="0.5" value="<?= $low ? e(2 * $s['reorder_level']) : 0 ?>"></td>
                        <?php endif; ?>
                    </tr>
                <?php endforeach; ?>
                </tbody>
            </table>

            <?php if (Auth::isManager()): ?>
                <!-- ===================== RE-ORDER (MANAGER ONLY) ===================== -->
                <h2>Re-order <small class="badge manager">Manager</small></h2>
                <fieldset class="toggle">
                    <label><input type="radio" name="method" value="supplier" checked data-show="#m-supplier"> Supplier delivers</label>
                    <label><input type="radio" name="method" value="pickup" data-show="#m-pickup"> Send hotel pickup</label>
                </fieldset>
                <div class="row">
                    <label>Supplier
                        <select name="supplier_id" required>
                            <?php foreach ($suppliers as $sp): ?>
                                <option value="<?= e($sp['id']) ?>"><?= e($sp['name']) ?> (delivery <?= money($sp['delivery_fee']) ?>)</option>
                            <?php endforeach; ?>
                        </select>
                    </label>
                    <div id="m-supplier"><p class="hint">The supplier's delivery fee is added to the order.</p></div>
                    <div id="m-pickup" hidden>
                        <label>Distance to market (km) <input type="number" name="distance_km" min="1" step="0.5" value="8" required></label>
                    </div>
                </div>
                <button class="btn" type="submit">Place order</button>
            <?php endif; ?>
        </form>
    </section>

    <!-- ===================== ORDERS ===================== -->
    <section class="card">
        <h2>Stock orders</h2>
        <?php if (!$orders): ?>
            <p class="muted">No stock orders yet.</p>
        <?php else: ?>
            <table>
                <thead><tr><th>Order</th><th>Items</th><th class="num">Cost</th><th></th></tr></thead>
                <tbody>
                <?php foreach ($orders as $o): ?>
                    <tr>
                        <td>PO-<?= e($o['id']) ?><br><small class="muted"><?= $o['method'] === 'pickup' ? 'Hotel pickup' : 'Supplier delivery' ?> &middot; <?= e($o['supplier']) ?></small></td>
                        <td><?= e($o['items']) ?></td>
                        <td class="num"><?= money($o['total_cost']) ?></td>
                        <td>
                            <?php if ($o['status'] === 'pending' && Auth::isManager()): ?>
                                <form method="post">
                                    <?= csrf_field() ?>
                                    <input type="hidden" name="action" value="receive">
                                    <input type="hidden" name="order_id" value="<?= e($o['id']) ?>">
                                    <button class="btn btn-small" type="submit">Receive</button>
                                </form>
                            <?php else: ?>
                                <span class="badge"><?= e(ucfirst($o['status'])) ?></span>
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
