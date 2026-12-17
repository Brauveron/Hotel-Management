<?php
/**
 * api/quote.php - LIVE PRICE QUOTES (JSON)
 * ========================================
 * Called by JavaScript (fetch) while staff fill in a form, so the price
 * appears instantly without reloading the page. The price is calculated by
 * the SAME PHP classes that the real booking uses, so the quote can never
 * disagree with the bill.
 *
 *   api/quote.php?kind=space&id=4&units=3&extras[]=projector
 *   api/quote.php?kind=vehicle&id=2&km=50&days=1&passengers=5
 */
require_once __DIR__ . '/../includes/bootstrap.php';
header('Content-Type: application/json');

if (!Auth::user()) {
    http_response_code(401);
    exit(json_encode(['error' => 'Not logged in']));
}

try {
    $id = (int) ($_GET['id'] ?? 0);

    // -----------------------------------------------------------------------
    // ROOM / HALL QUOTE
    // -----------------------------------------------------------------------
    if (($_GET['kind'] ?? '') === 'space') {
        $row = Database::run('SELECT * FROM spaces WHERE id = ?', [$id])->fetch();
        if (!$row) {
            throw new InvalidArgumentException('Unknown room');
        }
        $units = max(1, (int) ($_GET['units'] ?? 1));
        $extras = array_map('strval', (array) ($_GET['extras'] ?? []));
        $price = Space::fromRow($row)->calculateCost($units, $extras);   // polymorphic call
    // -----------------------------------------------------------------------
    // VEHICLE TRIP QUOTE
    // -----------------------------------------------------------------------
    } elseif (($_GET['kind'] ?? '') === 'vehicle') {
        $row = Database::run('SELECT * FROM vehicles WHERE id = ?', [$id])->fetch();
        if (!$row) {
            throw new InvalidArgumentException('Unknown vehicle');
        }
        $price = Vehicle::fromRow($row)->calculateTripCost(
            max(0.1, (float) ($_GET['km'] ?? 1)),
            max(1, (int) ($_GET['days'] ?? 1)),
            max(1, (int) ($_GET['passengers'] ?? 1))
        );
    } else {
        throw new InvalidArgumentException('Unknown quote type');
    }

    echo json_encode(['price' => $price, 'formatted' => money($price), 'with_vat' => money($price * (1 + VAT_RATE))]);
} catch (InvalidArgumentException $e) {
    http_response_code(400);
    echo json_encode(['error' => $e->getMessage()]);
}
