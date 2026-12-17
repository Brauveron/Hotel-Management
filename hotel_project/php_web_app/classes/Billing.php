<?php
/**
 * classes/Billing.php
 * ===================
 * Everything to do with invoices: create one, add charges, total it, and
 * decide WHERE a charge goes:
 *   - a checked-in resident  -> their open Room Account ("charge to room")
 *   - anyone else            -> a new Walk-in Receipt, paid immediately
 */
class Billing
{
    // =========================================================================
    // SECTION 1: CREATE + ADD
    // =========================================================================
    public static function createInvoice(int $guestId, string $title): int
    {
        Database::run('INSERT INTO invoices (guest_id, title) VALUES (?, ?)', [$guestId, $title]);
        return (int) Database::get()->lastInsertId();
    }

    public static function addItem(int $invoiceId, string $description, float $amount): void
    {
        if ($amount <= 0) {
            return;   // free items (e.g. buffet included in meal plan) are not listed
        }
        Database::run(
            'INSERT INTO invoice_items (invoice_id, description, amount) VALUES (?, ?, ?)',
            [$invoiceId, $description, $amount]
        );
    }

    // =========================================================================
    // SECTION 2: WHERE DOES A CHARGE GO?
    // =========================================================================
    /** The open room-account invoice of a checked-in resident, or null. */
    public static function roomInvoiceFor(int $guestId): ?int
    {
        $id = Database::run(
            "SELECT invoice_id FROM room_bookings WHERE guest_id = ? AND status = 'active'",
            [$guestId]
        )->fetchColumn();
        return $id === false ? null : (int) $id;
    }

    /** Charge to room if possible, otherwise open a walk-in receipt. Returns the invoice id. */
    public static function invoiceForCharge(int $guestId): int
    {
        return self::roomInvoiceFor($guestId) ?? self::createInvoice($guestId, 'Walk-in Receipt');
    }

    // =========================================================================
    // SECTION 3: TOTALS
    // =========================================================================
    public static function totals(int $invoiceId): array
    {
        $subtotal = (float) Database::run(
            'SELECT COALESCE(SUM(amount), 0) FROM invoice_items WHERE invoice_id = ?',
            [$invoiceId]
        )->fetchColumn();
        $vat = round($subtotal * VAT_RATE, 2);
        return ['subtotal' => $subtotal, 'vat' => $vat, 'total' => $subtotal + $vat];
    }

    public static function markPaid(int $invoiceId): void
    {
        Database::run("UPDATE invoices SET status = 'paid', paid_at = NOW() WHERE id = ?", [$invoiceId]);
    }

    /** Insert a guest and return the new id (shared by several pages). */
    public static function createGuest(string $name, string $phone, string $type,
                                       ?string $idNumber = null, ?string $mealPlan = null,
                                       ?string $organisation = null): int
    {
        Database::run(
            'INSERT INTO guests (full_name, phone, guest_type, id_number, meal_plan, organisation)
             VALUES (?, ?, ?, ?, ?, ?)',
            [$name, $phone, $type, $idNumber, $mealPlan, $organisation]
        );
        return (int) Database::get()->lastInsertId();
    }
}
